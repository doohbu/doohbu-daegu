// 건물 자료 읽기. 형식은 docs/site-format.md 에 있다. 예전 daegu-1km.json (점이 [동, 북]) 도 그대로 읽는다.
import { cleanRing, outward } from './geometry.js';

export const FORMAT='light-site';
const KINDS={measured:'실측',register:'대장',tagged:'지도 값',rule:'규칙값',estimated:'추정',demo:'가상',unknown:'출처 모름'};
const OLD_SOURCES={
  'osm:height':{kind:'tagged',method:'OSM height 태그 (잰 방법은 모름)'},
  'estimated:levels':{kind:'estimated',method:'OSM 층수 × 3.1 m'},
  'estimated:default':{kind:'estimated',method:'층수 · 높이 자료가 없어 넣은 기본값'},
  demo:{kind:'demo',method:'가상 건물'}
};
export function heightLabel(source){
  const s=source||{kind:'unknown'};
  return (KINDS[s.kind]||KINDS.unknown)+(s.method?` — ${s.method}`:'');
}
const num=(v,name)=>{if(typeof v!=='number'||!Number.isFinite(v))throw new Error(`${name} 값이 숫자가 아닙니다.`);return v;};

function wallsFrom(outline,id,base,height){
  const out=[];
  outline.forEach((a,i)=>{
    const b=outline[(i+1)%outline.length],length=Math.hypot(b[0]-a[0],b[1]-a[1]);
    if(length<.01)return;
    out.push({id:`${id}-w${String(i).padStart(2,'0')}`,a,b,normal:outward(a,b),y0:base,y1:base+height,length,source:'outline'});
  });
  return out;
}
function finish(b){
  const xs=b.outline.map(p=>p[0]),zs=b.outline.map(p=>p[1]);
  b.bounds=[Math.min(...xs),Math.min(...zs),Math.max(...xs),Math.max(...zs)];
  b.points=b.outline.map(p=>[p[0],-p[1]]);     // [동, 북] — 예전 이름 그대로 둔다
  return b;
}
function readOld(d){
  const buildings=[];
  for(const b of d.buildings||[]){
    if(!Array.isArray(b.points))continue;
    const outline=cleanRing(b.points.map(p=>Array.isArray(p)?[p[0],-p[1]]:p));if(outline.length<3)continue;
    const known=Number(b.height)>0,height=Math.max(2,Math.min(300,known?Number(b.height):12));
    buildings.push(finish({id:b.id,name:b.name||'',use:b.tags?.building||'',outline,base_y:0,height,roof_height:height,
      height_source:known?OLD_SOURCES[b.height_source]||{kind:'unknown',method:b.height_source||''}:{kind:'estimated',method:'높이 값이 없어 넣은 기본값'},
      floors:null,floor_lines:null,mesh:null,walls:wallsFrom(outline,b.id,0,height)}));
  }
  const real=d.meta?.is_real_osm===true;
  return {id:real?'daegu-1km':'demo',name:real?'대구역 중심 1km × 1km':'가상 건물 데모',real,internal:false,source:d.meta?.source||'unknown',
    attribution:d.meta?.attribution||'',ground_y:-.15,scenery:[],around:[],roads:d.roads||[],buildings,
    terrain_note:'지형은 평면',label:real?'OSM 실제 건물':'가상 건물',old:true};
}
/** 땅 자료. 모양이 맞지 않으면 없는 것으로 보고 평평한 바닥을 쓴다. */
function readGround(g){
  const layer=l=>l&&[l.zoom,l.x,l.y,l.nx,l.ny,...(l.box||[])].every(Number.isFinite)&&l.box.length===4&&l.nx>0&&l.ny>0&&l.nx<=32&&l.ny<=32&&typeof l.path==='string';
  return g&&g.nx>1&&g.nz>1&&g.step>0&&g.y?.length===g.nx*g.nz&&g.y.every(Number.isFinite)&&[g.core,g.wide].every(b=>b?.length===4&&b.every(Number.isFinite))&&layer(g.near)&&layer(g.far)?g:null;
}
/** 단지 둘레의 3D. 모르는 것은 뺀다 */
const readAround=a=>Array.isArray(a)?a.filter(e=>typeof e?.path==='string'&&['street','blocks'].includes(e.kind)):[];
function readNew(d){
  if(d.version!==1)throw new Error(`건물 자료 version ${d.version} 은 읽을 수 없습니다 (읽는 version: 1).`);
  if(!d.id)throw new Error('건물 자료에 id 가 없습니다.');
  const seen=new Set();
  const buildings=(d.buildings||[]).map((b,i)=>{
    const id=b.id;if(id===undefined||id===null||id==='')throw new Error(`건물 ${i} 에 id 가 없습니다.`);
    if(seen.has(String(id)))throw new Error(`건물 id ${id} 가 겹칩니다.`);seen.add(String(id));
    const outline=cleanRing(b.outline||[]);if(outline.length<3)throw new Error(`건물 ${id} 의 윤곽 점이 모자랍니다.`);
    const base_y=num(b.base_y,`건물 ${id} base_y`),height=num(b.height,`건물 ${id} height`);
    if(height<=0)throw new Error(`건물 ${id} 의 높이가 0 이하입니다.`);
    let walls;
    if(b.walls?.length){
      const ids=new Set();
      walls=b.walls.map(w=>{
        const [a,c]=[w.a,w.b];[...a,...c,...w.normal,w.y0,w.y1].forEach(v=>num(v,`벽 ${w.id}`));
        if(!w.id||ids.has(w.id))throw new Error(`건물 ${id} 의 벽 id 가 없거나 겹칩니다: ${w.id}`);ids.add(w.id);
        const length=Math.hypot(c[0]-a[0],c[1]-a[1]),n=outward(a,c);
        if(length<.01||w.y1<=w.y0)throw new Error(`벽 ${w.id} 의 크기가 0 입니다.`);
        if(n[0]*w.normal[0]+n[1]*w.normal[1]<.999)throw new Error(`벽 ${w.id} 의 법선이 끝점 순서와 맞지 않습니다.`);
        return {...w,normal:n,length};
      });
    }else walls=wallsFrom(outline,id,base_y,height);
    return finish({...b,name:b.name||'',use:b.use||'',outline,base_y,height,roof_height:b.roof_height??height,
      height_source:b.height_source||{kind:'unknown'},floors:b.floors??null,floor_lines:b.floor_lines||null,mesh:b.mesh||null,walls});
  });
  const demo=d.kind==='demo';
  return {id:d.id,name:d.name||d.id,real:!demo,internal:d.internal===true,source:d.source||'unknown',attribution:d.attribution||'',
    origin:d.origin||null,ground_y:d.ground_y??Math.min(0,...buildings.map(b=>b.base_y))-.15,scenery:d.scenery||[],around:readAround(d.around),ground:readGround(d.ground),roads:d.roads||[],buildings,
    kind:d.kind||'',notes:Array.isArray(d.notes)?d.notes.map(String):[],terrain_note:d.terrain_note||'',label:demo?'가상 건물':'건물',old:false};
}
export function readSite(d){
  const site=d?.format===FORMAT?readNew(d):readOld(d||{});
  if(!site.buildings.length)throw new Error('건물 데이터가 없습니다.');
  return site;
}
/** 배너에 쓰는 높이 출처 요약. 예: '높이 202채 모두 추정' */
/** 동 수. 한 동을 몸체와 계단탑처럼 나눠 적은 자료는 source_ids.dong 이 같으면 한 동으로 센다. */
const dongs=site=>[...new Map(site.buildings.map(b=>[b.source_ids?.dong??b.id,b])).values()];
export const countDongs=site=>dongs(site).length;
export function heightSummary(site){
  const n={},all=dongs(site);
  for(const b of all){const k=KINDS[b.height_source?.kind]||KINDS.unknown;n[k]=(n[k]||0)+1;}
  const keys=Object.keys(n);
  return keys.length===1?all.length===1?`높이는 ${keys[0]}`:`높이는 ${all.length}채 모두 ${keys[0]}`:'높이: '+keys.map(k=>`${k} ${n[k]}채`).join(' · ');
}
