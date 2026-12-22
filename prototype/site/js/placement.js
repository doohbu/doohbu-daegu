// HANA LIGHT SIMULATOR V2 - pure spatial placement math (meters; Three.js Y is up).
// No imports so these helpers can also be verified with Node independently.
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const mul=(v,k)=>[v[0]*k,v[1]*k,v[2]*k];
const mag=v=>Math.hypot(...v);
export function unit(v, fallback=[0,0,1]){
  const n=mag(v);return n>1e-6?mul(v,1/n):fallback.slice();
}
/** axis = 지붕에서 맞출 변의 방향 [x,0,z]. 없으면 동서 방향으로 본다. */
export function snapStripEnd(start,end,normal,snap=true,axis=null){
  const n=unit(normal);
  const d=sub(end,start);
  if(Math.abs(n[1])>0.75){
    // 평지붕: 지붕 면에 머물고, 가까운 변과 나란한 쪽 · 직각인 쪽 가운데 더 길게 누른 쪽에 맞춘다.
    const e=unit(axis?[axis[0],0,axis[2]]:[1,0,0],[1,0,0]),f=[-e[2],0,e[0]];
    const along=dot(d,e),across=dot(d,f);
    const result= snap
      ? add(start,Math.abs(along)>=Math.abs(across)?mul(e,along):mul(f,across))
      : [end[0],start[1],end[2]];
    return result;
  }
  // A wall: tangent is horizontal and lies in the clicked facade plane.
  const tangent=unit([-n[2],0,n[0]],[1,0,0]);
  const along=dot(d,tangent);
  const rise=d[1];
  if(snap){
    return Math.abs(rise)>=Math.abs(along)
      ? add(start,[0,rise,0])
      : add(start,mul(tangent,along));
  }
  return add(start,add(mul(tangent,along),[0,rise,0]));
}
export function washDirection(start,end,aim,normal){
  const n=unit(normal);
  const mid=mul(add(start,end),.5);
  let v=sub(aim,mid);
  v=sub(v,mul(n,dot(v,n))); // strip-to-target vector, projected onto facade plane
  if(mag(v)<.1){
    v=Math.abs(n[1])>.75?[1,0,0]:[0,1,0];
  }
  return unit(v);
}
/** front = 투광기 정면 (수평), pan = 정면에서 오른쪽으로 돌린 각도 (밖을 보고 섰을 때), elevation = 상향각 */
export function floodDirection(front,pan,elevationDegrees){
  const f=unit([front[0],0,front[2]],[0,0,1]),r=[-f[2],0,f[0]];
  const p=(Number(pan)||0)*Math.PI/180;
  const h=add(mul(f,Math.cos(p)),mul(r,Math.sin(p)));
  const angle=Math.max(-25,Math.min(88,Number(elevationDegrees)||0))*Math.PI/180;
  return [h[0]*Math.cos(angle),Math.sin(angle),h[2]*Math.cos(angle)];
}
/** 예전 저장 파일 (version 2) 의 둘째 점 → pan. 너무 가까우면 정면으로 본다. */
export function panToward(front,source,aim){
  const f=unit([front[0],0,front[2]],[0,0,1]),h=[aim[0]-source[0],0,aim[2]-source[2]];
  if(mag(h)<.5)return 0;
  return Math.atan2(dot(h,[-f[2],0,f[0]]),dot(h,f))*180/Math.PI;
}
export function surfacePoint(point,normal,offsetMeters){
  return add(point,mul(unit(normal),Math.max(0.02,Math.min(1,offsetMeters))));
}
export function distance(a,b){return mag(sub(a,b));}
