// 단지 둘레 (docs/site-format.md 의 around): 거리 사진의 깊이를 합친 면 (street) 과 그 밖의 건물 (blocks). 보이기만 하고 조명을 달 수 없다.
import * as THREE from 'three';
import { loadGLB } from './glb.js';
import { dress } from './night.js';

const MARGIN=18;                             // 시선이 단지에서 이만큼 비켜 가도 가린 것으로 본다 (m)

/** 높은 곳에서 볼 때 단지를 가리는 건물은 시선 아래로 낮춘다. 길에서 볼 때는 그대로 둔다. */
function lower(material,box,base){
  const before=material.onBeforeCompile,view={value:new THREE.Vector4(...box)},floor={value:base};
  material.onBeforeCompile=(s,r)=>{
    before(s,r);Object.assign(s.uniforms,{uKeep:view,uBase:floor});
    s.vertexShader=s.vertexShader.replace('#include <common>',`#include <common>
attribute vec2 aSpot;varying vec3 vTile;uniform vec4 uKeep;uniform float uBase;
float sight(vec2 at){
  vec2 d=at-cameraPosition.xz;d+=vec2(lessThan(abs(d),vec2(1e-3)))*1e-3;
  vec2 p=(uKeep.xy-${MARGIN.toFixed(1)}-cameraPosition.xz)/d,q=(uKeep.zw+${MARGIN.toFixed(1)}-cameraPosition.xz)/d,lo=min(p,q),hi=max(p,q);
  float t=max(lo.x,lo.y);if(t>=min(hi.x,hi.y)||t<1.)return 1e4;          // 단지가 이 건물 뒤에 있지 않다
  return mix(cameraPosition.y,uBase,1./t)-3.;
}`).replace('#include <begin_vertex>',`#include <begin_vertex>
vTile=vec3(uv,abs(normal.y)>.5?-1.:fract(aSpot.x*.137+aSpot.y*.071));
float high=smoothstep(uBase+22.,uBase+45.,cameraPosition.y);
if(high>0.)transformed.y=mix(transformed.y,min(transformed.y,max(sight(aSpot),uBase+2.)),high);`);
    // 밤에는 창 몇 칸을 켠다
    s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 vTile;')
      .replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
if(uNight>.5&&vTile.z>=0.){vec2 id=floor(vTile.xy),f=fract(vTile.xy);float k=rnd(vec3(id,vTile.z*911.));
  if(k<.2)totalEmissiveRadiance+=mix(vec3(1.,.6,.28),vec3(.75,.87,1.),step(.15,k))*step(.27,f.x)*step(f.x,.73)*step(.3,f.y)*step(f.y,.7)*.3;}`);
  };
  material.customProgramCacheKey=()=>'hana-around';
}
/** → 화면에 넣을 묶음들. 못 읽은 것은 빼고 돌려준다. box = 단지의 둘레 [x0, z0, x1, z1], most = 그림 한 변의 최대 화소 */
export async function loadAround(list,base,box,floor,most){
  const got=await Promise.all(list.map(async a=>{
    try{
      const g=await loadGLB(new URL(a.path,base).href,most);g.name=a.kind==='blocks'?'AROUND_BLOCKS':'AROUND_STREET';dress(g);g.userData.night.floorY=floor+12;
      if(a.kind==='blocks'){const seen=new Set();g.traverse(o=>{if(o.isMesh&&!seen.has(o.material)){seen.add(o.material);lower(o.material,box,floor);}});}
      return g;
    }catch(err){console.warn(err);return null;}
  }));
  return got.filter(Boolean);
}
/** 밤에는 땅과 같은 만큼 밝혀 길과 가로수가 묻히지 않게 한다 */
export function paintAround(groups,isNight){
  for(const g of groups){
    const k=g.name==='AROUND_STREET'?(isNight?2.6:.72):isNight?1.7:1;
    g.traverse(o=>{if(!o.isMesh)return;const m=o.material;m.userData.plain??=m.color.clone();m.color.copy(m.userData.plain).multiplyScalar(k);});
  }
}
