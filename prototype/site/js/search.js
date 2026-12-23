/**
 * 단지 목록 읽기와 이름 찾기. 찾기는 받은 목록 안에서만 한다 — 입력한 글자를 밖으로 보내지 않는다.
 *
 * 목록 (catalog.json): {format:'light-catalog', version:1, complexes:[{id, name, aliases?, address, dongs, site, note?, internal?}]}
 * - dongs = 이 자료를 열면 보이는 동 수, site = 목록 파일에서 본 건물 자료의 경로
 */
const CHO='ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';
/** 띄어쓰기 · 기호 · 흔한 꼬리말을 없앤 비교용 글자 */
export const plain=s=>String(s??'').toLowerCase().normalize('NFC').replace(/아파트|단지/g,'').replace(/[^0-9a-z가-힣ㄱ-ㅎ]/g,'');
const initials=s=>[...s].map(c=>{const k=c.charCodeAt(0)-0xac00;return k>=0&&k<11172?CHO[Math.floor(k/588)]:c;}).join('');

function readCatalog(data,url){
  if(data?.format!=='light-catalog'||data.version!==1||!Array.isArray(data.complexes))throw new Error('단지 목록의 형식이 다릅니다.');
  return data.complexes.map(c=>{
    if(!c.id||!c.name||!c.site)throw new Error('단지 목록에 이름이나 자료 경로가 빠진 단지가 있습니다.');
    const site=new URL(c.site,url);
    if(site.origin!==location.origin)throw new Error('건물 자료는 같은 서버에 있는 파일만 열 수 있습니다.');
    return {...c,address:c.address||'',dongs:Number.isInteger(c.dongs)?c.dongs:null,site:site.href};
  });
}
/** 목록 여럿을 합친다. 없는 목록 (404) 은 건너뛴다. 먼저 적은 목록의 단지가 앞에 온다. */
export async function loadCatalogs(paths){
  const all=[];
  for(const path of paths){
    const url=new URL(path,location.href),r=await fetch(url,{cache:'no-store'});
    if(r.status===404)continue;
    if(!r.ok)throw new Error(`단지 목록을 읽지 못했습니다 (HTTP ${r.status}).`);
    for(const c of readCatalog(await r.json(),url))if(!all.some(e=>e.id===c.id))all.push(c);
  }
  return all;
}
/** 이름 목록 (index.json, 아직 모델이 없는 단지까지). 준비된 단지와 같은 번호 (kapt) 는 그 단지의 다른 이름으로 합친다. */
export async function loadIndex(path,ready){
  const r=await fetch(new URL(path,location.href),{cache:'no-cache'});
  if(r.status===404)return [];
  if(!r.ok)throw new Error(`전국 단지 목록을 읽지 못했습니다 (HTTP ${r.status}).`);
  const data=await r.json();
  if(data?.format!=='light-index'||data.version!==1||!Array.isArray(data.rows))throw new Error('전국 단지 목록의 형식이 다릅니다.');
  const known=new Map(ready.filter(c=>c.kapt).map(c=>[c.kapt,c])),out=[];
  for(const [id,name,address,dongs] of data.rows){
    const c=known.get(id);
    if(c){c.aliases=[...(c.aliases||[]),name];delete c.keys;}else out.push({id,name,address,dongs:dongs??null,site:null});
  }
  return out;
}
const bare=w=>w.length>2?w.replace(/동$/,''):w;                       // '월성동' 과 '월성' 을 같게 본다
const REGION=/(특별자치시|특별자치도|특별시|광역시)$/;
function keysOf(c){
  if(c.keys)return c.keys;
  const names=[c.name,...(c.aliases||[])].map(plain),place=c.address.split(/\s+/).map(w=>plain(w.replace(REGION,''))).filter(Boolean);
  const words=[...new Set([c.name,...(c.aliases||[])].flatMap(n=>n.split(/[^0-9A-Za-z가-힣]+/)).map(w=>bare(plain(w))).filter(w=>w.length>1))];
  return c.keys={names,place,words,text:names.join('|')+'|'+place.join('|')};
}
/** 붙여 쓴 검색어를 단지의 낱말로 남김없이 덮을 수 있는가 (낱말 순서가 달라도 된다). 이름의 낱말이 하나는 있어야 한다. */
function covered(whole,k){
  let rest=whole,named=false;
  for(const w of [...k.words,...k.place.flatMap(p=>[p,bare(p)])].sort((a,b)=>b.length-a.length)){
    const i=rest.indexOf(w);if(i<0)continue;
    rest=rest.slice(0,i)+'|'+rest.slice(i+w.length);named||=k.words.includes(w);
  }
  if(named&&/^(동|\|)*$/.test(rest))return true;
  // 이름 자체가 붙어 있는 단지: 검색어를 둘로 갈라 둘 다 있으면 순서만 바뀐 것으로 본다
  for(let i=2;i<=whole.length-2;i++){const a=whole.slice(0,i),b=whole.slice(i);if(k.names.some(n=>n.includes(a)&&n.includes(b)))return true;}
  return false;
}
/** 이름에 가깝게 맞을수록, 같으면 열 수 있는 단지가 앞에 온다. 낱말은 이름 · 다른 이름 · 주소 어디에 있어도 되고 순서는 보지 않는다. */
export function findComplexes(list,query){
  const words=String(query).split(/\s+/).map(w=>plain(w.replace(REGION,''))).filter(Boolean),whole=words.join('');
  if(!whole)return [];
  const cho=/^[ㄱ-ㅎ]{2,}$/.test(whole),out=[];
  list.forEach((c,order)=>{
    const k=keysOf(c),inName=w=>k.names.some(n=>n.includes(w)||n.includes(bare(w)));
    let score;
    if(cho)score=k.names.some(n=>initials(n).includes(whole))?3:9;
    else if(k.names[0]===whole)score=0;
    else if(k.names.includes(whole))score=1;
    else if(k.names.some(n=>n.startsWith(whole)))score=2;
    else if(k.names.some(n=>n.includes(whole)))score=3;
    else if(words.every(w=>k.text.includes(w)||k.text.includes(bare(w)))){
      const hit=words.filter(inName);score=!hit.length?6:k.names.some(n=>hit.includes(n))?1.5:4;   // 동네만 맞으면 맨 뒤
      if(words.some(w=>!k.text.includes(w)))score+=3;            // '가온동' 이 '가온구' 에 맞은 것처럼 '동' 을 떼야 맞는 낱말
    }else if(covered(whole,k))score=4.5;
    else return;
    if(score<9)out.push({c,score,order,extra:Math.min(...k.names.map(n=>Math.abs(n.length-whole.length)))});
  });
  return out.sort((a,b)=>a.score-b.score||!a.c.site-!b.c.site||a.extra-b.extra||a.order-b.order).map(e=>e.c);
}
