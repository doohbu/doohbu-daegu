// 땅: 높이 격자 위에 항공 사진을 입힌다 (자료는 docs/site-format.md 의 ground). 가까운 땅은 촘촘하게, 먼 땅은 성기게 그린다.
import * as THREE from 'three';
import { inPolygon } from './geometry.js';
import { findLeans, leanMask, patch } from './lean.js';

const FLAT=6,EASE=20;             // 동 둘레를 바닥 높이로 고르는 폭과, 원래 땅으로 이어 가는 거리 (m)

/** 조각 사진을 한 장으로 잇는다 */
async function stitch(layer,base){
  const c=document.createElement('canvas');c.width=layer.nx*256;c.height=layer.ny*256;const g=c.getContext('2d',{willReadFrequently:true}),jobs=[];
  for(let j=0;j<layer.ny;j++)for(let i=0;i<layer.nx;i++)jobs.push(async()=>{
    const r=await fetch(new URL(`${layer.path}${layer.zoom}-${layer.x+i}-${layer.y+j}.jpg`,base));if(!r.ok)throw new Error(`땅 사진 HTTP ${r.status}`);
    const b=await createImageBitmap(await r.blob());g.drawImage(b,i*256,j*256,256,256);b.close();
  });
  await Promise.all(Array.from({length:8},async()=>{for(let k;(k=jobs.pop());)await k();}));
  return {canvas:c,g};
}
function texture(canvas){
  const t=new THREE.CanvasTexture(canvas);t.colorSpace=THREE.SRGBColorSpace;t.flipY=false;t.anisotropy=8;return t;
}
function wallGap(b,x,z){
  if(inPolygon(b.outline,x,z))return 0;let d=Infinity;
  for(const w of b.walls){const vx=w.b[0]-w.a[0],vz=w.b[1]-w.a[1],t=Math.max(0,Math.min(1,((x-w.a[0])*vx+(z-w.a[1])*vz)/(w.length*w.length)));d=Math.min(d,Math.hypot(x-w.a[0]-t*vx,z-w.a[1]-t*vz));}
  return d;
}
/** 땅 높이 (x, z) → y. 동 둘레는 동 바닥에 맞춰 고른다 */
export function landHeight(ground,buildings){
  const {wide,step,nx,nz,y}=ground;
  const raw=(x,z)=>{
    const u=Math.max(0,Math.min(nx-1,(x-wide[0])/step)),v=Math.max(0,Math.min(nz-1,(z-wide[1])/step)),i=Math.min(nx-2,u|0),j=Math.min(nz-2,v|0),a=u-i,b=v-j,k=j*nx+i;
    return (y[k]*(1-a)+y[k+1]*a)*(1-b)+(y[k+nx]*(1-a)+y[k+nx+1]*a)*b;
  };
  return (x,z)=>{
    let sum=0,weight=0,most=0;
    for(const b of buildings){
      const o=b.bounds;if(x<o[0]-EASE||x>o[2]+EASE||z<o[1]-EASE||z>o[3]+EASE)continue;
      const d=wallGap(b,x,z);if(d>=EASE)continue;
      const t=1-Math.max(0,d-FLAT)/(EASE-FLAT),k=t*t*(3-2*t),w=k/(d*d+.05);sum+=b.base_y*w;weight+=w;most=Math.max(most,k);
    }
    const h=raw(x,z);return weight?h+(sum/weight-.04-h)*most:h;
  };
}
function sheet(xs,zs,height,box,material,skip=null){
  const pos=[],uv=[],index=[];
  for(const z of zs)for(const x of xs){pos.push(x,height(x,z),z);uv.push((x-box[0])/(box[2]-box[0]),(z-box[1])/(box[3]-box[1]));}
  for(let j=0;j+1<zs.length;j++)for(let i=0;i+1<xs.length;i++){
    if(skip&&skip((xs[i]+xs[i+1])/2,(zs[j]+zs[j+1])/2))continue;
    const a=j*xs.length+i,b=a+1,c=a+xs.length,d=c+1;index.push(a,c,b,b,c,d);
  }
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(index);g.computeVertexNormals();
  return new THREE.Mesh(g,material);
}
const line=(a,b,n)=>Array.from({length:n+1},(_,i)=>a+(b-a)*i/n);
/** → {meshes, height(x,z), top (가까운 땅의 가장 높은 곳), tone (먼 땅의 평균 색)} */
export async function loadLand(ground,base,buildings){
  const [near,far]=await Promise.all([stitch(ground.near,base),stitch(ground.far,base)]),{core,wide,step}=ground;
  // 단지 동이 누워 찍힌 자국을 지운다
  const w=near.canvas.width,h=near.canvas.height,b=ground.near.box,size=(b[2]-b[0])/w,picture=near.g.getImageData(0,0,w,h);
  const marks=buildings.map(e=>({outline:e.outline.map(p=>[(p[0]-b[0])/size,(p[1]-b[1])/size]),height:e.height}));
  patch(picture.data,w,h,leanMask(w,h,marks,findLeans(picture.data,w,h,marks,size),size));near.g.putImageData(picture,0,0);
  // 먼 땅은 가장자리로 갈수록 옅어져 바닥 평면과 이어진다
  const f=ground.far.box,F=far.canvas,at=(x,z)=>[(x-f[0])/(f[2]-f[0])*F.width,(z-f[1])/(f[3]-f[1])*F.height],[x0,y0]=at(wide[0],wide[1]),[x1,y1]=at(wide[2],wide[3]),fade=130/(f[2]-f[0])*F.width;
  const one=document.createElement('canvas');one.width=one.height=64;const o=one.getContext('2d');o.drawImage(F,0,0,64,64);const s=o.getImageData(0,0,64,64).data,[r,gr,bl]=[0,1,2].map(k=>{let t=0;for(let i=k;i<s.length;i+=4)t+=s[i];return t/4096;});
  far.g.globalCompositeOperation='destination-out';
  for(const [ax,ay,bx,by] of [[x0,0,x0+fade,0],[x1,0,x1-fade,0],[0,y0,0,y0+fade],[0,y1,0,y1-fade]]){const q=far.g.createLinearGradient(ax,ay,bx,by);q.addColorStop(0,'#000f');q.addColorStop(1,'#0000');far.g.fillStyle=q;far.g.fillRect(0,0,F.width,F.height);}
  const height=landHeight(ground,buildings),cell=Math.max(3,Math.sqrt((core[2]-core[0])*(core[3]-core[1])/45000)),cells=k=>Math.round((core[k+2]-core[k])/cell);
  const make=(canvas,more)=>new THREE.MeshStandardMaterial({map:texture(canvas),roughness:1,metalness:0,...more});
  const inner=sheet(line(core[0],core[2],cells(0)),line(core[1],core[3],cells(1)),height,b,make(near.canvas));
  const outer=sheet(line(wide[0],wide[2],ground.nx-1),line(wide[1],wide[3],ground.nz-1),height,f,make(F,{transparent:true}),(x,z)=>x>core[0]&&x<core[2]&&z>core[1]&&z<core[3]);
  inner.name='LAND_NEAR';outer.name='LAND_FAR';let top=-Infinity;const p=inner.geometry.attributes.position;for(let i=0;i<p.count;i++)top=Math.max(top,p.getY(i));
  return {meshes:[inner,outer],height,top,tone:new THREE.Color().setRGB(r/255,gr/255,bl/255,THREE.SRGBColorSpace),box:wide,step};
}
