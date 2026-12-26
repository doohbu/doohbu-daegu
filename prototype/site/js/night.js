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
#ifdef PANES
uniform sampler2D uPane;
#endif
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
#ifdef PANES
  // 벽 사진에서 찾아 둔 창 네모 (칸 안의 왼쪽 · 오른쪽 · 아래 · 위). 없는 칸은 켜지 않는다
  vec4 R=texelFetch(uPane,ivec2(id),0);if(R.y<=R.x)return vec3(0.);
  float pane=smoothstep(R.x,R.x+w.x,f.x)*(1.-smoothstep(R.y-w.x,R.y,f.x))*smoothstep(R.z,R.z+w.y,f.y)*(1.-smoothstep(R.w-w.y,R.w,f.y));
  if((R.y-R.x)*L/n>1.3)pane*=1.-.5*(1.-smoothstep(.0,.015,abs(f.x-(R.x+R.y)*.5)));
  pane*=.72+.28*smoothstep(.3,1.3,dot(base,vec3(.2126,.7152,.0722))/max(dot(textureLod(map,vMapUv,3.).rgb,vec3(.2126,.7152,.0722)),.01));
#else
  float pane=smoothstep(.14,.14+w.x,f.x)*(1.-smoothstep(.86-w.x,.86,f.x))*smoothstep(.26,.26+w.y,f.y)*(1.-smoothstep(.86-w.y,.86,f.y));
#ifdef USE_MAP
  // 사진이 있으면 그 칸에서 둘레보다 어두운 곳 (유리) 만 밝힌다. 나뭇잎은 뺀다
  const vec3 Y=vec3(.2126,.7152,.0722);vec3 soft=textureLod(map,vMapUv,3.).rgb;float a=dot(textureLod(map,vMapUv,5.5).rgb,Y),b=dot(soft,Y);
  pane*=smoothstep(.06,.26,(a-b)/max(a,.02))*(1.-smoothstep(.01,.05,soft.g-max(soft.r,soft.b)))*(.6+.4*smoothstep(.2,1.2,dot(base,Y)/max(b,.01)));
#else
  if(vWall.y<0.)return vec3(0.);                       // 짧은 옆벽에는 창이 없다고 본다
  pane*=1.-.55*(1.-smoothstep(.0,.03,abs(f.x-.5)));
#endif
#endif
  vec3 tone=mix(vec3(1.,.55,.2),vec3(.72,.86,1.),step(.78,rnd(key+7.)));
  return tone*pane*(.16+.34*rnd(key+3.));
}
`;
/** 재질의 사본에 밤 계산을 붙인다. own = 건물마다 하나인 값 */
function dressMaterial(source,own,panes=null){
  const m=source.clone();if(panes)m.defines={...m.defines,PANES:''};
  m.onBeforeCompile=s=>{
    Object.assign(s.uniforms,{uNight:night,uFix:own.uFix,uFixN:own.uFixN,uFloor:own.uFloor});if(panes)s.uniforms.uPane={value:panes};
    s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec2 aWall;varying vec3 vAt;varying vec2 vWall;')
      .replace('#include <project_vertex>','#include <project_vertex>\nvAt=(modelMatrix*vec4(transformed,1.)).xyz;vWall=aWall;');
    s.fragmentShader=s.fragmentShader.replace('#include <map_pars_fragment>','#include <map_pars_fragment>'+HEAD)
      .replace('#include <emissivemap_fragment>','#include <emissivemap_fragment>\ntotalEmissiveRadiance+=windows(diffuseColor.rgb);')
      .replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
        if(uFixN>0){vec3 face=normalize(cross(dFdx(vAt),dFdy(vAt)));if(dot(face,cameraPosition-vAt)<0.)face=-face;
          reflectedLight.directDiffuse+=fixtures(vAt,face)*BRDF_Lambert(diffuseColor.rgb);}`);
  };
  m.customProgramCacheKey=()=>panes?'hana-night-panes':'hana-night';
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
const CELL=3.4,ROWS=12,COLS=12,BEAT=.4;               // 창을 찾는 칸: 너비 약 3.4 m × 한 층, 한 칸을 12 × 12 로 나눠 본다
let sheet=null;
/** 벽 하나를 통째로 덮는 사진에서 켤 수 있는 창 네모를 찾는다. 벽 사진이 아니면 (되풀이되는 무늬 · 여러 벽) null.
 * 층마다 같은 자리에 되풀이되고, 위아래로 벽이 보이는 어두운 네모만 창으로 본다. 나무 · 그늘 · 창 없는 옆벽은 여기서 빠진다. */
function findPanes(mesh,floors,step,floorY){
  const map=mesh.material.map,im=map?.image,g=mesh.geometry,wall=g.attributes.aWall,uv=g.attributes.uv,pos=g.attributes.position;
  if(!im||!uv||!wall||!floors||map.repeat.x!==1||map.repeat.y!==1)return null;
  const L=Math.abs(wall.getY(0));if(L<2)return null;
  const v=new THREE.Vector3(),fit=[[0,0,0,0,0],[0,0,0,0,0]];
  for(let i=0;i<pos.count;i++){
    const s=uv.getX(i),t=uv.getY(i);
    if(Math.abs(Math.abs(wall.getY(i))-L)>.01||s<-.02||s>1.02||t<-.02||t>1.02)return null;
    const y=v.fromBufferAttribute(pos,i).applyMatrix4(mesh.matrixWorld).y;
    [[wall.getX(i),s],[y,t]].forEach(([a,b],k)=>{const f=fit[k];f[0]++;f[1]+=a;f[2]+=b;f[3]+=a*a;f[4]+=a*b;});
  }
  const line=f=>{const d=f[0]*f[3]-f[1]*f[1];if(d<1e-6)return null;const k=(f[0]*f[4]-f[1]*f[2])/d;return [(f[2]-k*f[1])/f[0],k];},U=line(fit[0]),V=line(fit[1]);
  if(!U||!V||Math.abs(U[1]*L)<.5)return null;
  const n=Math.max(1,Math.floor(L/CELL+.5)),W=n*COLS,H=floors*ROWS,cw=Math.min(im.width,Math.ceil(W/Math.abs(U[1]*L))),ch=Math.min(im.height,Math.ceil(H/Math.abs(V[1]*step*floors)));
  sheet??=document.createElement('canvas').getContext('2d',{willReadFrequently:true});
  sheet.canvas.width=cw;sheet.canvas.height=ch;sheet.imageSmoothingQuality='high';sheet.drawImage(im,0,0,cw,ch);
  const D=sheet.getImageData(0,0,cw,ch).data,Y=new Float32Array(W*H).fill(-1);          // -1 = 볼 수 없는 자리 (잎 · 사진 없음)
  for(let j=0;j<H;j++)for(let i=0;i<W;i++){
    const x=Math.floor((U[0]+U[1]*(i+.5)/W*L)*cw),y=Math.floor((V[0]+V[1]*(floorY+(j+.5)/ROWS*step))*ch);if(x<0||y<0||x>=cw||y>=ch)continue;
    const k=(y*cw+x)*4,r=D[k],e=D[k+1],b=D[k+2];if(e-Math.max(r,b)>10||(Math.abs(r-165)<3&&Math.abs(e-165)<3&&Math.abs(b-165)<3))continue;
    Y[j*W+i]=.2126*r+.7152*e+.0722*b;
  }
  // 어두운 자리: 둘레 세 칸 × 세 층에서 밝은 쪽 (벽) 보다 뚜렷이 어둡다
  const dark=new Int8Array(W*H).fill(-1);
  for(let f=0;f<floors;f++)for(let c=0;c<n;c++){
    const near=[];for(let j=Math.max(0,f-1)*ROWS;j<Math.min(floors,f+2)*ROWS;j+=2)for(let i=Math.max(0,c-1)*COLS;i<Math.min(n,c+2)*COLS;i+=2)if(Y[j*W+i]>=0)near.push(Y[j*W+i]);
    if(near.length<20)continue;near.sort((a,b)=>a-b);const wallY=near[Math.floor(near.length*.8)];
    for(let j=f*ROWS;j<(f+1)*ROWS;j++)for(let i=c*COLS;i<(c+1)*COLS;i++)if(Y[j*W+i]>=0)dark[j*W+i]=Y[j*W+i]<wallY*.74?1:0;
  }
  // 층마다 되풀이되는 가로 무늬가 있는가: 칸마다 줄 밝기를 위아래 네 층에서 한 층쯤 밀어 맞춰 본다 (사진의 층 높이는 조금 다를 수 있다)
  const row=new Float32Array(n*H).fill(NaN);
  for(let c=0;c<n;c++){
    const raw=[];for(let j=0;j<H;j++){let t=0,k=0;for(let i=c*COLS;i<(c+1)*COLS;i++)if(Y[j*W+i]>=0){t+=Y[j*W+i];k++;}raw.push(k>=COLS*.6?t/k:NaN);}
    for(let j=0;j<H;j++){let t=0,k=0;for(let q=Math.max(0,j-ROWS/2);q<=Math.min(H-1,j+ROWS/2);q++)if(raw[q]===raw[q]){t+=raw[q];k++;}if(k>=ROWS*.6)row[c*H+j]=(raw[j]-t/k)/Math.max(t/k,8);}
  }
  // 짧은 벽은 창 없는 옆벽이 많고 패널 이음매가 옅게 되풀이되므로 더 뚜렷해야 창으로 본다
  const short=L<20,faint=short?.06:.022;
  const beat=(f,c)=>{let best=0;const y0=Math.max(0,(f-4)*ROWS),y1=Math.min(H,(f+5)*ROWS);
    for(let lag=ROWS-3;lag<=ROWS+3;lag++){let ab=0,aa=0,bb=0,k=0;for(let j=y0;j+lag<y1;j++){const p=row[c*H+j],q=row[c*H+j+lag];if(p!==p||q!==q)continue;ab+=p*q;aa+=p*p;bb+=q*q;k++;}
      if(k>=ROWS*2&&Math.sqrt(aa/k)>faint)best=Math.max(best,ab/Math.sqrt(aa*bb+1e-9));}
    return best;};
  const largest=(on,w0,h0)=>{                           // 칸 안에서 가장 큰 어두운 네모. 한 층을 다 채우면 창이 아니라 그늘이다
    let best=0,box=null;
    for(let y0=0;y0<ROWS;y0++){const ok=new Array(COLS).fill(true);
      for(let y1=y0;y1<ROWS;y1++){let run=0;
        for(let i=0;i<=COLS;i++){if(i<COLS)ok[i]&&=on(y1,i);if(i<COLS&&ok[i]){run++;continue;}
          const size=run*(y1-y0+1);if(size>best){best=size;box=[i-run,i,y0,y1+1];}run=0;}}}
    return box&&(box[1]-box[0])/COLS*L/n>=w0&&(box[3]-box[2])/ROWS*step>=h0&&box[3]-box[2]<=ROWS-2?box:null;};
  const out=new Float32Array(n*floors*4);let found=0;
  for(let f=0;f<floors;f++)for(let c=0;c<n;c++){
    let seen=0;for(let j=f*ROWS;j<(f+1)*ROWS;j++)for(let i=c*COLS;i<(c+1)*COLS;i++)seen+=Y[j*W+i]>=0;
    if(seen<ROWS*COLS*.6||beat(f,c)<BEAT)continue;
    const at=(k,j,i)=>dark[(k*ROWS+j)*W+c*COLS+i];
    const box=largest((j,i)=>{let on=0,all=0;for(let k=Math.max(0,f-2);k<=Math.min(floors-1,f+2);k++){const d=at(k,j,i);if(d>=0){on+=d;all++;}}return all>=2&&on/all>=.6;},.8,.7)
      ||largest((j,i)=>at(f,j,i)===1,.8,.7)||[COLS*.2,COLS*.8,ROWS*.3,ROWS*.8];      // 자리를 못 찾으면 칸 가운데
    out.set([Math.max(.04,box[0]/COLS),Math.min(.96,box[1]/COLS),box[2]/ROWS,box[3]/ROWS],(f*n+c)*4);found++;
  }
  if(found<n*floors*(short?.24:.06))out.fill(0);                    // 드문드문 나온 네모는 얼룩이다
  const t=new THREE.DataTexture(out,n,floors,THREE.RGBAFormat,THREE.FloatType);t.needsUpdate=true;t.userData={found,of:n*floors};return t;
}
/** 건물 (또는 땅 · 둘레) 하나에 밤 계산을 붙인다 */
export function dress(object,record=null){
  const data=new Float32Array(5*4*MOST),picture=new THREE.DataTexture(data,5,MOST,THREE.RGBAFormat,THREE.FloatType),made=new Map();
  const floors=record?record.floors||Math.max(1,Math.round(record.height/3)):0,tall=record?(record.roof_height<record.height?record.roof_height:record.height-Math.min(.5,record.height*.05)):1;
  let seed=0;for(const c of String(record?.id??''))seed=(seed*31+c.charCodeAt(0))%997;
  const own={uFix:{value:picture},uFixN:{value:0},uFloor:{value:new THREE.Vector4(record?.base_y??0,tall/Math.max(1,floors),floors,seed)}};
  const free=[picture];object.updateMatrixWorld(true);
  object.traverse(o=>{
    if(!o.isMesh)return;
    if(record)wallCoords(o,record);
    const panes=record&&findPanes(o,floors,tall/Math.max(1,floors),record.base_y??0);
    if(panes){free.push(panes);o.material=dressMaterial(o.material,own,panes);return;}
    if(!made.has(o.material))made.set(o.material,dressMaterial(o.material,own));
    o.material=made.get(o.material);
  });
  object.userData.night={own,record,free:()=>free.forEach(t=>t.dispose())};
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
