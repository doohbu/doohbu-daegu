// 밤 장면: 단 조명이 벽을 비추는 빛과 켜진 창. 보이는 재질에 덧붙인다 (그림자와 되비침은 없는 근사).
// 조명은 건물마다 가까운 것만 모아 작은 그림 (한 줄 = 조명 하나) 으로 넘긴다. 그래서 조명 수에 제한을 거의 두지 않는다.
import * as THREE from 'three';
import { nearestWall } from './geometry.js';

export const MOST=128;                       // 건물 하나를 비추는 조명 수
const REACH={line:10,indirect:14,flood:60};  // 빛을 계산하는 거리 (m)
const night={value:1};
export const setNightLight=on=>{night.value=on?1:0;};

const HEAD=`
varying vec3 vAt; varying vec2 vWall;
uniform float uNight; uniform sampler2D uFix; uniform int uFixN; uniform vec4 uFloor;
float rnd(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}
vec3 fixtures(vec3 P,vec3 N){
  vec3 sum=vec3(0.);
  for(int i=0;i<uFixN;i++){
    vec4 A=texelFetch(uFix,ivec2(0,i),0),B=texelFetch(uFix,ivec2(1,i),0),M=texelFetch(uFix,ivec2(2,i),0),D=texelFetch(uFix,ivec2(3,i),0);
    vec3 color=texelFetch(uFix,ivec2(4,i),0).rgb,ab=B.xyz-A.xyz;float e=0.;
    if(A.w>1.5){                                        // 투광기: 한 점에서 원뿔로
      vec3 l=P-A.xyz;float r=length(l);l/=max(r,.01);
      e=smoothstep(D.w,mix(D.w,1.,.45),dot(l,D.xyz))*max(-dot(l,N),0.)/(1.+r*r/150.)*(1.-smoothstep(45.,60.,r));
    }else{
      vec3 c=A.xyz+ab*clamp(dot(P-A.xyz,ab)/max(dot(ab,ab),1e-4),0.,1.),d=P-c;
      if(A.w<.5){                                       // 라인조명: 관에서 사방으로
        float r=length(d),k=-dot(d,N)/max(r,.01);
        // 관 바로 옆은 화면이 하얗게 날아가지 않게 눌러 색을 남긴다
        e=k>0.?(k*.4+.2)/((r+.45)*(1.+.25*r))*(1.-smoothstep(6.,10.,r)):0.;
      }else{                                            // 간접조명: 고른 쪽으로 벽을 훑는다
        float t=dot(d,D.xyz),off=dot(d,M.xyz),side=length(d-D.xyz*t-M.xyz*off);
        e=smoothstep(-.35,.1,t)*pow(max(1.-t/D.w,0.),1.9)*exp(-side*side*3./(.4+max(t,0.)))*max(dot(N,M.xyz),0.)*exp(-abs(off)*.7);
      }
    }
    sum+=color*B.w*e;
  }
  return sum;
}
vec3 windows(vec3 base){
  float L=abs(vWall.y);if(uNight<.5||L<2.)return vec3(0.);
  float n=max(1.,floor(L/3.4+.5));vec2 q=vec2(vWall.x/L*n,(vAt.y-uFloor.x)/uFloor.y),id=floor(q),f=fract(q);
  if(id.x<0.||id.x>=n||id.y<0.||id.y>=uFloor.z)return vec3(0.);
  vec3 key=vec3(id,uFloor.w+floor(L*7.+.5));
  if(rnd(key)>(id.y<1.?.08:.3))return vec3(0.);
  vec2 w=max(fwidth(q),vec2(.004));
  float pane=smoothstep(.14,.14+w.x,f.x)*(1.-smoothstep(.86-w.x,.86,f.x))*smoothstep(.26,.26+w.y,f.y)*(1.-smoothstep(.86-w.y,.86,f.y));
#ifdef USE_MAP
  // 사진이 있으면 그 칸에서 둘레보다 어두운 곳 (유리) 만 밝힌다. 나뭇잎은 뺀다
  const vec3 Y=vec3(.2126,.7152,.0722);vec3 soft=textureLod(map,vMapUv,3.).rgb;float a=dot(textureLod(map,vMapUv,5.5).rgb,Y),b=dot(soft,Y);
  pane*=smoothstep(.06,.26,(a-b)/max(a,.02))*(1.-smoothstep(.01,.05,soft.g-max(soft.r,soft.b)))*(.6+.4*smoothstep(.2,1.2,dot(base,Y)/max(b,.01)));
#else
  if(vWall.y<0.)return vec3(0.);                       // 짧은 옆벽에는 창이 없다고 본다
  pane*=1.-.55*(1.-smoothstep(.0,.03,abs(f.x-.5)));
#endif
  vec3 tone=mix(vec3(1.,.55,.2),vec3(.72,.86,1.),step(.78,rnd(key+7.)));
  return tone*pane*(.16+.34*rnd(key+3.));
}
`;
/** 재질의 사본에 밤 계산을 붙인다. own = 건물마다 하나인 값 */
function dressMaterial(source,own){
  const m=source.clone();
  m.onBeforeCompile=s=>{
    Object.assign(s.uniforms,{uNight:night,uFix:own.uFix,uFixN:own.uFixN,uFloor:own.uFloor});
    s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec2 aWall;varying vec3 vAt;varying vec2 vWall;')
      .replace('#include <project_vertex>','#include <project_vertex>\nvAt=(modelMatrix*vec4(transformed,1.)).xyz;vWall=aWall;');
    s.fragmentShader=s.fragmentShader.replace('#include <map_pars_fragment>','#include <map_pars_fragment>'+HEAD)
      .replace('#include <emissivemap_fragment>','#include <emissivemap_fragment>\ntotalEmissiveRadiance+=windows(diffuseColor.rgb);')
      .replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
        if(uFixN>0){vec3 face=normalize(cross(dFdx(vAt),dFdy(vAt)));if(dot(face,cameraPosition-vAt)<0.)face=-face;
          reflectedLight.directDiffuse+=fixtures(vAt,face)*BRDF_Lambert(diffuseColor.rgb);}`);
  };
  m.customProgramCacheKey=()=>'hana-night';
  return m;
}
/** 꼭짓점마다 (벽 왼쪽 끝에서 잰 거리, 벽 길이). 벽이 아니면 0, 창이 없을 짧은 옆벽은 길이를 음수로 적는다.
 * 벽은 삼각형마다 하나로 정한다. 꼭짓점마다 고르면 거의 나란한 두 벽이 만나는 모서리에서 서로 다른 벽을 골라 창이 사라진다. */
function wallCoords(mesh,record){
  const longest=Math.max(...record.walls.map(w=>w.length)),nm=new THREE.Matrix3().getNormalMatrix(mesh.matrixWorld),p=new THREE.Vector3(),c=new THREE.Vector3(),n=new THREE.Vector3(),v=new THREE.Vector3();
  const pick=g=>{
    const pos=g.attributes.position,nor=g.attributes.normal,ix=g.index,own=new Array(pos.count),count=ix?ix.count:pos.count;let clash=false;
    for(let t=0;t+2<count;t+=3){
      const k=[0,1,2].map(j=>ix?ix.getX(t+j):t+j);c.set(0,0,0);n.set(0,0,0);
      for(const i of k){c.add(v.fromBufferAttribute(pos,i));n.add(v.fromBufferAttribute(nor,i));}
      c.divideScalar(3).applyMatrix4(mesh.matrixWorld);n.applyMatrix3(nm).normalize();
      const at=[c.x,c.y,c.z],w=Math.abs(n.y)>.5?null:nearestWall(record,at,[n.x,0,n.z])||nearestWall(record,at,[-n.x,0,-n.z]);
      for(const i of k){if(own[i]!==undefined&&own[i]!==w)clash=true;own[i]=w;}
    }
    return [own,clash];
  };
  let g=mesh.geometry,[own,clash]=pick(g);
  if(clash&&g.index){g=mesh.geometry=g.toNonIndexed();[own]=pick(g);}      // 두 벽이 꼭짓점을 나눠 쓰면 떼어 놓는다
  const pos=g.attributes.position,out=new Float32Array(pos.count*2);
  for(let i=0;i<pos.count;i++){
    const w=own[i];if(!w)continue;
    p.fromBufferAttribute(pos,i).applyMatrix4(mesh.matrixWorld);
    out[i*2]=((p.x-w.a[0])*(w.b[0]-w.a[0])+(p.z-w.a[1])*(w.b[1]-w.a[1]))/w.length;
    out[i*2+1]=w.length<=14&&w.length<longest*.35?-w.length:w.length;
  }
  g.setAttribute('aWall',new THREE.BufferAttribute(out,2));
}
/** 건물 (또는 땅 · 둘레) 하나에 밤 계산을 붙인다 */
export function dress(object,record=null){
  const data=new Float32Array(5*4*MOST),picture=new THREE.DataTexture(data,5,MOST,THREE.RGBAFormat,THREE.FloatType),made=new Map();
  const floors=record?record.floors||Math.max(1,Math.round(record.height/3)):0,tall=record?(record.roof_height<record.height?record.roof_height:record.height-Math.min(.5,record.height*.05)):1;
  let seed=0;for(const c of String(record?.id??''))seed=(seed*31+c.charCodeAt(0))%997;
  const own={uFix:{value:picture},uFixN:{value:0},uFloor:{value:new THREE.Vector4(record?.base_y??0,tall/Math.max(1,floors),floors,seed)}};
  object.updateMatrixWorld(true);
  object.traverse(o=>{
    if(!o.isMesh)return;
    if(record)wallCoords(o,record);
    if(!made.has(o.material))made.set(o.material,dressMaterial(o.material,own));
    o.material=made.get(o.material);
  });
  object.userData.night={own,record,free:()=>picture.dispose()};
}
/** lamps = [{kind, a, b, normal, dir, reach, cos, power, color, buildingId}] 를 가까운 건물에 나눠 준다 */
export function shine(objects,lamps){
  for(const o of objects){
    const n=o.userData.night;if(!n)continue;
    const r=n.record,b=r?.bounds,near=lamps.map(l=>{
      const gap=b?Math.hypot(Math.max(b[0]-Math.max(l.a[0],l.b[0]),Math.min(l.a[0],l.b[0])-b[2],0),Math.max(b[1]-Math.max(l.a[2],l.b[2]),Math.min(l.a[2],l.b[2])-b[3],0)):Math.max(0,Math.min(l.a[1],l.b[1])-(n.floorY||0));
      return [r&&String(l.buildingId)===String(r.id)?-1:gap,l];
    }).filter(([d,l])=>d<REACH[l.kind]).sort((x,y)=>x[0]-y[0]).slice(0,MOST);
    if(!near.length&&!n.own.uFixN.value)continue;
    const t=n.own.uFix.value,d=t.image.data;
    near.forEach(([,l],i)=>d.set([...l.a,{line:0,indirect:1,flood:2}[l.kind],...l.b,l.power,...l.normal,0,...(l.dir||[0,1,0]),l.kind==='flood'?l.cos:l.reach||1,l.color.r,l.color.g,l.color.b,0],i*20));
    n.own.uFixN.value=near.length;t.needsUpdate=true;
  }
}
