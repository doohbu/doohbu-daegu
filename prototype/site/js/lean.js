// 항공 사진에 누워 찍힌 건물 자국 지우기. three.js 를 쓰지 않아 따로 시험할 수 있다.
// 높은 건물의 지붕은 사진에서 바닥 윤곽 옆으로 밀려 찍힌다. 윤곽을 조금씩 옮겨 보며 지붕 가장자리와 가장 잘 맞는 자리를 찾고,
// 바닥에서 지붕까지 쓸고 간 자리를 둘레의 색으로 메운다.
const LEAN=.5;                    // 높이 1 m 에 밀릴 수 있는 가장 큰 거리 (m)

/** 다각형 안을 1 로 칠한다. p = [[x,y]…] (화소) */
function fill(mask,w,h,p){
  const ys=p.map(q=>q[1]),y0=Math.max(0,Math.ceil(Math.min(...ys)-.5)),y1=Math.min(h-1,Math.floor(Math.max(...ys)-.5));
  for(let y=y0;y<=y1;y++){
    const c=[],t=y+.5;
    for(let i=0,j=p.length-1;i<p.length;j=i++){const [ax,ay]=p[j],[bx,by]=p[i];if(ay>t!==by>t)c.push(ax+(t-ay)/(by-ay)*(bx-ax));}
    c.sort((a,b)=>a-b);
    for(let i=0;i+1<c.length;i+=2)for(let x=Math.max(0,Math.ceil(c[i]-.5));x<=Math.min(w-1,Math.floor(c[i+1]-.5));x++)mask[y*w+x]=1;
  }
}
/** 건물마다 지붕이 밀린 양 [dx, dy] (화소). buildings = [{outline:[[x,y]…] (화소), height (m)}], size = 화소 하나의 크기 (m) */
export function findLeans(rgba,w,h,buildings,size){
  const step=Math.max(1,Math.round(.5/size)),W=Math.floor(w/step),H=Math.floor(h/step),mpp=size*step,g=new Float32Array(W*H);
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){let s=0;for(let a=0;a<step;a++)for(let b=0;b<step;b++){const i=((y*step+a)*w+x*step+b)*4;s+=rgba[i]*.3+rgba[i+1]*.59+rgba[i+2]*.11;}g[y*W+x]=s/step/step;}
  const jobs=buildings.map(b=>{
    const p=b.outline.map(q=>[q[0]/step,q[1]/step]),pts=[];
    p.forEach((a,i)=>{const c=p[(i+1)%p.length],L=Math.hypot(c[0]-a[0],c[1]-a[1]);if(L<3)return;const nx=(c[1]-a[1])/L,ny=-(c[0]-a[0])/L;
      for(let t=1;t<L;t+=2)pts.push([a[0]+(c[0]-a[0])*t/L,a[1]+(c[1]-a[1])*t/L,nx,ny]);});
    const R=Math.min(Math.ceil(b.height*LEAN/mpp),120),grid=[],hop=R>40?2:1;
    // 윤곽을 (dx,dy) 만큼 옮겼을 때 선을 가로지르는 밝기 차이의 평균
    const score=(dx,dy)=>{let s=0;for(const [x,y,nx,ny] of pts){const xi=Math.round(x+dx+nx*1.5),yi=Math.round(y+dy+ny*1.5),xo=Math.round(x+dx-nx*1.5),yo=Math.round(y+dy-ny*1.5);
      if(xi<0||yi<0||xo<0||yo<0||xi>=W||yi>=H||xo>=W||yo>=H)continue;s+=Math.min(45,Math.abs(g[yi*W+xi]-g[yo*W+xo]));}return s/Math.max(1,pts.length);};
    if(pts.length>8)for(let dy=-R;dy<=R;dy+=hop)for(let dx=-R;dx<=R;dx+=hop)if(dx*dx+dy*dy<=R*R)grid.push([dx,dy,score(dx,dy)]);
    const all=grid.map(e=>e[2]).sort((a,b)=>a-b),mid=all[all.length>>1]||0,top=(all.at(-1)||0)-mid||1;
    grid.forEach(e=>{e[2]=(e[2]-mid)/top;});
    const c=[p.reduce((s,q)=>s+q[0],0)/p.length*mpp,p.reduce((s,q)=>s+q[1],0)/p.length*mpp];
    return {c,k:mpp/b.height,grid,best:grid.reduce((m,e)=>e[2]>m[2]?e:m,[0,0,-9])};
  });
  // 이웃한 건물은 높이에 견줘 비슷하게 밀린다. 이웃과 크게 다른 답은 이웃 쪽에서 다시 고른다
  for(let n=0;n<4;n++){
    const now=jobs.map(j=>[j.best[0]*j.k,j.best[1]*j.k]);
    jobs.forEach((j,i)=>{
      // 둘레의 답 가운데 서로 비슷한 것이 가장 많이 모인 쪽 (가까울수록 무겁게)
      const near=jobs.map((o,q)=>[q===i||!o.grid.length?0:Math.exp(-Math.hypot(o.c[0]-j.c[0],o.c[1]-j.c[1])/90),now[q]]).filter(e=>e[0]>.03);if(near.length<2||!j.grid.length)return;
      const m=near.map(([,a])=>[a,near.reduce((s,[w,b])=>s+w*Math.exp(-(((a[0]-b[0])**2+(a[1]-b[1])**2)/.005)),0)]).sort((a,b)=>b[1]-a[1])[0][0];
      j.best=j.grid.reduce((t,e)=>{const s=e[2]-Math.min(1,Math.hypot(e[0]*j.k-m[0],e[1]*j.k-m[1])/.4)*.9;return s>t[3]?[e[0],e[1],e[2],s]:t;},[0,0,0,-9]);
    });
  }
  return jobs.map(j=>[j.best[0]*step,j.best[1]*step]);
}
/** 누운 자국의 자리 (1 = 메울 화소) */
export function leanMask(w,h,buildings,leans,size){
  const mask=new Uint8Array(w*h),pad=3/size;
  buildings.forEach((b,i)=>{
    const L=Math.hypot(...leans[i]),d=leans[i].map(v=>v*(1+pad/Math.max(L,1))),cx=b.outline.reduce((s,q)=>s+q[0],0)/b.outline.length,cy=b.outline.reduce((s,q)=>s+q[1],0)/b.outline.length;
    const p=b.outline.map(([x,y])=>{const r=Math.hypot(x-cx,y-cy)||1;return [x+(x-cx)/r*pad,y+(y-cy)/r*pad];}),q=p.map(([x,y])=>[x+d[0],y+d[1]]);
    fill(mask,w,h,p);fill(mask,w,h,q);p.forEach((a,k)=>{const n=(k+1)%p.length;fill(mask,w,h,[a,p[n],q[n],q[k]]);});
  });
  return mask;
}
/** 메울 자리를 둘레 색으로 채운다: 반씩 줄여 가며 평균을 모으고, 다시 키우며 빈 곳만 받는다. 사진처럼 보이게 약한 결을 얹는다. */
export function patch(rgba,w,h,mask){
  const levels=[{w,h,c:new Float32Array(w*h*3),a:new Float32Array(w*h)}];
  for(let i=0;i<w*h;i++)if(!mask[i]){levels[0].a[i]=1;for(let k=0;k<3;k++)levels[0].c[i*3+k]=rgba[i*4+k];}
  while(Math.min(levels.at(-1).w,levels.at(-1).h)>4){
    const s=levels.at(-1),W=Math.ceil(s.w/2),H=Math.ceil(s.h/2),t={w:W,h:H,c:new Float32Array(W*H*3),a:new Float32Array(W*H)};
    for(let y=0;y<s.h;y++)for(let x=0;x<s.w;x++){const i=y*s.w+x,j=(y>>1)*W+(x>>1),a=s.a[i];if(!a)continue;t.a[j]+=a;for(let k=0;k<3;k++)t.c[j*3+k]+=s.c[i*3+k]*a;}
    for(let j=0;j<W*H;j++)if(t.a[j]){for(let k=0;k<3;k++)t.c[j*3+k]/=t.a[j];t.a[j]=Math.min(1,t.a[j]/4);}
    levels.push(t);
  }
  for(let n=levels.length-2;n>=0;n--){
    const s=levels[n],t=levels[n+1];
    for(let y=0;y<s.h;y++)for(let x=0;x<s.w;x++){
      const i=y*s.w+x,a=s.a[i];if(a>=1)continue;
      const u=Math.max(0,Math.min(t.w-1,x/2-.25)),v=Math.max(0,Math.min(t.h-1,y/2-.25)),x0=u|0,y0=v|0,x1=Math.min(t.w-1,x0+1),y1=Math.min(t.h-1,y0+1),fx=u-x0,fy=v-y0;
      for(let k=0;k<3;k++){const q=(t.c[(y0*t.w+x0)*3+k]*(1-fx)+t.c[(y0*t.w+x1)*3+k]*fx)*(1-fy)+(t.c[(y1*t.w+x0)*3+k]*(1-fx)+t.c[(y1*t.w+x1)*3+k]*fx)*fy;s.c[i*3+k]=s.c[i*3+k]*a+q*(1-a);}
      s.a[i]=1;
    }
  }
  let r=7;
  for(let i=0;i<w*h;i++)if(mask[i]){r=(r*16807)%2147483647;const n=1+((r&255)/255-.5)*.16;for(let k=0;k<3;k++)rgba[i*4+k]=Math.max(0,Math.min(255,levels[0].c[i*3+k]*n));}
}
