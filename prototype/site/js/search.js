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
/** 낱말이 모두 이름 · 다른 이름 · 주소 어딘가에 있어야 후보다. 이름에 가깝게 맞을수록 앞에 온다. */
export function findComplexes(list,query){
  const words=String(query).split(/\s+/).map(plain).filter(Boolean),whole=plain(query);
  if(!whole)return [];
  const out=[];
  list.forEach((c,order)=>{
    const names=[c.name,...(c.aliases||[])].map(plain),place=plain(c.address),text=names.join('|')+'|'+place;
    const all=text+'|'+names.map(n=>place+n).join('|'),cho=/^[ㄱ-ㅎ]+$/.test(whole)&&names.some(n=>initials(n).includes(whole));
    if(!cho&&!all.includes(whole)&&!words.every(w=>text.includes(w)))return;
    const score=names[0]===whole?0:names.includes(whole)?1:names.some(n=>n.startsWith(whole))?2:names.some(n=>n.includes(whole))?3:words.some(w=>names.some(n=>n.includes(w)))?4:5;
    out.push({c,score,order});
  });
  return out.sort((a,b)=>a.score-b.score||a.order-b.order).map(e=>e.c);
}
