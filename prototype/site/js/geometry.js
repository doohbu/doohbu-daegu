// 건물 기하 (단위 m). three.js 를 쓰지 않아 따로 시험할 수 있다.
// 세계 좌표는 x 동 · y 위 · z 남. 평면 점은 [x, z] 로 쓴다.
// 건물 = {id, outline:[[x,z]…], base_y, height, roof_height, walls:[{id,a,b,normal,y0,y1,length}]}
const hyp=Math.hypot;
export const TOLERANCE=.05;      // 이보다 짧게 겹치는 것은 반올림으로 본다

/** 닫는 점을 떼고, 밖에서 볼 때 변이 왼쪽 → 오른쪽으로 가게 맞춘 고리 */
export function cleanRing(points){
  const p=points.filter(q=>Array.isArray(q)&&q.length>=2&&Number.isFinite(q[0])&&Number.isFinite(q[1])).map(q=>[q[0],q[1]]);
  if(p.length>3&&hyp(p[0][0]-p.at(-1)[0],p[0][1]-p.at(-1)[1])<.01)p.pop();
  let s=0;
  for(let i=0;i<p.length;i++){const a=p[i],b=p[(i+1)%p.length];s+=a[0]*b[1]-b[0]*a[1];}
  return s>0?p.reverse():p;      // z 가 남쪽이라 넓이가 음수일 때가 위에서 본 반시계다
}
/** 변 a→b 의 바깥 법선 [nx, nz] (cleanRing 의 방향 기준) */
export function outward(a,b){const l=hyp(b[0]-a[0],b[1]-a[1])||1;return [-(b[1]-a[1])/l,(b[0]-a[0])/l];}

export function inPolygon(ring,x,z){
  let c=false;
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const [xi,zi]=ring[i],[xj,zj]=ring[j];
    if((zi>z)!==(zj>z)&&x<xi+(z-zi)*(xj-xi)/(zj-zi))c=!c;
  }
  return c;
}
/** 선분 p→q 가 고리 안에 있는 구간들 (매개변수 0–1) */
function insideSpans(ring,p,q){
  const dx=q[0]-p[0],dz=q[1]-p[1],cuts=[0,1];
  for(let i=0;i<ring.length;i++){
    const a=ring[i],b=ring[(i+1)%ring.length],ex=b[0]-a[0],ez=b[1]-a[1];
    const d=dx*ez-dz*ex;if(Math.abs(d)<1e-12)continue;
    const t=((a[0]-p[0])*ez-(a[1]-p[1])*ex)/d,s=((a[0]-p[0])*dz-(a[1]-p[1])*dx)/d;
    if(t>0&&t<1&&s>=-1e-9&&s<=1+1e-9)cuts.push(t);
  }
  cuts.sort((m,n)=>m-n);
  const out=[];
  for(let i=1;i<cuts.length;i++){
    const t=(cuts[i-1]+cuts[i])/2;
    if(cuts[i]-cuts[i-1]>1e-9&&inPolygon(ring,p[0]+dx*t,p[1]+dz*t))out.push([cuts[i-1],cuts[i]]);
  }
  return out;
}
/** 한 축의 값이 [lo, hi) 안에 드는 구간 (v0→v1 로 곧게 변할 때) */
function rangeSpan(v0,v1,lo,hi){
  if(Math.abs(v1-v0)<1e-9)return v0>=lo&&v0<hi?[0,1]:null;
  const s=(lo-v0)/(v1-v0),e=(hi-v0)/(v1-v0),a=Math.max(0,Math.min(s,e)),b=Math.min(1,Math.max(s,e));
  return b>a?[a,b]:null;
}
function unionLength(spans){
  spans.sort((a,b)=>a[0]-b[0]);
  let sum=0,end=-1;
  for(const [a,b] of spans){if(b<=end)continue;sum+=b-Math.max(a,end);end=b;}
  return sum;
}
/** 세계 좌표 선분이 건물 속을 지나는 길이. roofOf = 지붕에 놓는 건물 (난간 높이 대신 지붕 면까지를 속으로 본다) */
export function penetration(buildings,a,b,roofOf=null){
  const L=hyp(b[0]-a[0],b[1]-a[1],b[2]-a[2]),spans=[];let worst=null,most=0;
  const x0=Math.min(a[0],b[0]),x1=Math.max(a[0],b[0]),z0=Math.min(a[2],b[2]),z1=Math.max(a[2],b[2]);
  for(const c of buildings){
    const o=c.bounds;if(x1<o[0]||x0>o[2]||z1<o[1]||z0>o[3])continue;
    const v=rangeSpan(a[1],b[1],c.base_y,c.base_y+(c===roofOf?c.roof_height:c.height));if(!v)continue;
    const mine=insideSpans(c.outline,[a[0],a[2]],[b[0],b[2]]).map(s=>[Math.max(s[0],v[0]),Math.min(s[1],v[1])]).filter(s=>s[1]>s[0]);
    const k=mine.reduce((m,s)=>m+s[1]-s[0],0);
    if(k>most){most=k;worst=c;}
    spans.push(...mine);
  }
  return {length:unionLength(spans)*L,total:L,building:worst};
}
export function pointInside(buildings,p,roofOf=null){
  return buildings.find(c=>p[0]>=c.bounds[0]&&p[0]<=c.bounds[2]&&p[2]>=c.bounds[1]&&p[2]<=c.bounds[3]
    &&p[1]>=c.base_y&&p[1]<c.base_y+(c===roofOf?c.roof_height:c.height)&&inPolygon(c.outline,p[0],p[2]))||null;
}
/** 벽 선 가운데 뒤에 같은 평면의 벽이 없는 길이 */
export function unsupportedOnWall(building,a,b,normal){
  const L=hyp(b[0]-a[0],b[1]-a[1],b[2]-a[2]),spans=[],pad=.02;
  for(const w of building.walls){
    if(w.normal[0]*normal[0]+w.normal[1]*normal[2]<.94)continue;
    if(Math.abs((w.a[0]-a[0])*normal[0]+(w.a[1]-a[2])*normal[2])>.4&&Math.abs((w.b[0]-a[0])*normal[0]+(w.b[1]-a[2])*normal[2])>.4)continue;
    const tx=(w.b[0]-w.a[0])/w.length,tz=(w.b[1]-w.a[1])/w.length,u=p=>(p[0]-w.a[0])*tx+(p[2]-w.a[1])*tz;
    const s=rangeSpan(u(a),u(b),-pad,w.length+pad),v=rangeSpan(a[1],b[1],w.y0-pad,w.y1+pad);
    if(s&&v&&Math.min(s[1],v[1])>Math.max(s[0],v[0]))spans.push([Math.max(s[0],v[0]),Math.min(s[1],v[1])]);
  }
  return Math.max(0,1-unionLength(spans))*L;
}
/** 지붕 선 가운데 자기 건물 윤곽 밖으로 나간 길이 */
export function outsideRoof(building,a,b){
  const L=hyp(b[0]-a[0],b[2]-a[2]);
  return Math.max(0,1-unionLength(insideSpans(building.outline,[a[0],a[2]],[b[0],b[2]])))*L;
}
/** 평면에서 가장 가까운 벽. normal ([x,y,z]) 을 주면 같은 쪽을 보는 벽만 본다. */
export function nearestWall(building,p,normal=null){
  let best=null,dist=Infinity;
  for(const w of building.walls){
    if(normal&&w.normal[0]*normal[0]+w.normal[1]*normal[2]<.9)continue;
    const vx=w.b[0]-w.a[0],vz=w.b[1]-w.a[1];
    const t=Math.max(0,Math.min(1,((p[0]-w.a[0])*vx+(p[2]-w.a[1])*vz)/(w.length*w.length)));
    const d=hyp(p[0]-w.a[0]-t*vx,p[2]-w.a[1]-t*vz);
    if(d<dist-1e-9){dist=d;best=w;}
  }
  return best;
}

// ---- 벽 위 좌표 ------------------------------------------------------------------------------------
// u = 벽의 왼쪽 끝 (밖에서 볼 때) 에서 잰 거리, v = 벽 아래에서 잰 높이. 지붕은 d = 그 변에서 안쪽으로 잰 거리.
const round=(v,k=4)=>Number(v.toFixed(k));
export function anchorOf(building,p,normal){
  const roof=normal&&Math.abs(normal[1])>.75,w=nearestWall(building,p,roof?null:normal)||nearestWall(building,p);
  if(!w)return null;
  const tx=(w.b[0]-w.a[0])/w.length,tz=(w.b[1]-w.a[1])/w.length,dx=p[0]-w.a[0],dz=p[2]-w.a[1];
  const n=dx*w.normal[0]+dz*w.normal[1];
  const base={building_id:building.id,wall_id:w.id,on:roof?'roof':'wall',u:round(dx*tx+dz*tz),wall_length:round(w.length)};
  return roof?{...base,d:round(-n)}:{...base,v:round(p[1]-w.y0),n:round(n),wall_height:round(w.y1-w.y0)};
}
/** 벽 위 좌표 → 세계 좌표. 벽의 크기가 저장할 때와 다르면 비율로 옮긴다. */
export function anchorToWorld(building,anchor){
  const w=building.walls.find(e=>e.id===anchor.wall_id);if(!w)return null;
  const fit=(v,was,now)=>was>0&&Math.abs(was-now)>.002?v*now/was:v;
  const u=fit(anchor.u,anchor.wall_length,w.length),tx=(w.b[0]-w.a[0])/w.length,tz=(w.b[1]-w.a[1])/w.length;
  const n=anchor.on==='roof'?-anchor.d:(anchor.n||0);
  const y=anchor.on==='roof'?building.base_y+building.roof_height:w.y0+fit(anchor.v,anchor.wall_height,w.y1-w.y0);
  return [w.a[0]+tx*u+w.normal[0]*n,y,w.a[1]+tz*u+w.normal[1]*n];
}
