import * as THREE from 'three';
import {GLTFLoader} from './vendor/GLTFLoader.js';
import {OrbitControls} from './vendor/OrbitControls.js';
const $$=(s,r=document)=>[...r.querySelectorAll(s)],el=(t,p={},...c)=>{const e=Object.assign(document.createElement(t),p);e.append(...c);return e};
// mb: 처음 받는 용량. 6MB 아래는 화면에 들어오면 바로 열고, 큰 것은 눌러서 연다.
const SF=[-.24,0,.97],EF=[.965,0,.26];
const HF=[-.453,0,.891];
const V={
 sbox:{mb:1.7,kind:'geo',f:'d/spotbox.glb',front:HF,inside:[['제자리에서',0]],up:.5},
 sview:{mb:1.1,kind:'geo',f:'d/spotviews.glb',front:HF,up:.35,z:.9},
 sdepth:{mb:6.4,kind:'geo',alt:[['DA3','d/spotmesh.glb'],['Depth Pro 2','d/spotmesh-dp2.glb']],show:'depth',front:HF,inside:[['제자리에서',0]],up:.8,z:.5},
 smesh:{mb:6.4,kind:'geo',alt:[['DA3','d/spotmesh.glb'],['Depth Pro 2','d/spotmesh-dp2.glb']],show:'rgb',front:HF,inside:[['제자리에서',0],['1m 옆에서',1],['3m 옆에서',3]],up:.8,z:.5},
 pano:{mb:3.9,kind:'geo',f:'d/pano.glb',front:SF,up:.62,z:.72},
 align:{mb:3.6,kind:'pts',alt:[['맞춘 뒤','wall_after'],['맞추기 전','wall_before']],up:2.2,size:.2,z:.8,front:SF},
 relief:{mb:.1,kind:'geo',alt:[['요철 5배로','d/relief5.glb'],['실제 비율','d/relief1.glb']],front:[-.8,0,.6],up:.45},
 status:{mb:.1,kind:'geo',f:'d/status.glb',front:SF,back:1},
 lines:{mb:.2,kind:'geo',f:'d/lines.glb',front:SF},
 p203:{mb:.1,kind:'geo',f:'d/plain203.glb',edge:1,front:SF,back:1,up:.35},p205:{mb:.1,kind:'geo',f:'d/plain205.glb',edge:1,front:EF,back:1,up:.35},p208:{mb:.1,kind:'geo',f:'d/plain208.glb',edge:1,front:SF,back:1,up:.35},
 b203:{mb:1.3,kind:'bld',alt:[['새 판','m/203alls.glb'],['앞 시험판','m/203ref.glb'],['선명하게 18MB','m/203all.glb']]},
 b205:{mb:.7,kind:'bld',alt:[['새 판','m/205alls.glb'],['앞면만','m/205s.glb'],['선명하게 9MB','m/205all.glb']]},
 b208:{mb:1.2,kind:'bld',alt:[['새 판','m/208alls.glb'],['앞면만','m/208s.glb'],['선명하게 16MB','m/208all.glb']]},
 ground:{mb:3.8,kind:'ground',up:.62,z:.68},cheongnim:{mb:73,kind:'cheongnim',up:.7,z:.72},photo:{mb:12,kind:'photo',up:.7,z:.66},
 mvs:{mb:4.7,kind:'pts',f:'mvs',up:.75,size:.9,z:.66},spot1:{mb:5.4,kind:'pts',f:'spot1',up:.55,size:.09,z:.6},spot19:{mb:7.2,kind:'pts',alt:[['사진 색','spot19'],['자리마다 다른 색 5MB','spot19c']],up:.7,size:.12,z:.6},
 trellis:{mb:37,kind:'raw',up:.2,z:.78}};
const R=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance'}),cv=R.domElement;R.setPixelRatio(Math.min(devicePixelRatio,2));
cv.tabIndex=0;cv.setAttribute('role','img');cv.setAttribute('aria-label','돌려 볼 수 있는 3D 모델');
const cam=new THREE.PerspectiveCamera(40,1,.1,6000),ctl=new OrbitControls(cam,cv);ctl.enableDamping=true;ctl.autoRotateSpeed=1.2;
const dark=matchMedia('(prefers-color-scheme:dark)'),bg=new THREE.Color(),setBg=()=>{bg.set(dark.matches?0x202324:0xe9ebe6);draw=true};
const scene=new THREE.Scene();scene.background=bg;scene.add(new THREE.HemisphereLight(0xffffff,0x9a9a92,2.2));const sun=new THREE.DirectionalLight(0xffffff,1.6);sun.position.set(-1,2,1.4);scene.add(sun);
let draw=true,cur=null,big=null;setBg();dark.onchange=setBg;ctl.addEventListener('change',()=>draw=true);
const gl=new GLTFLoader(),glb=(u,p)=>new Promise((ok,no)=>gl.load(u,g=>ok(g.scene),p,no));
const texs=o=>{const s=new Set();o.traverse(m=>{if(m.material)for(const x of [m.material].flat())for(const t of Object.values(x))if(t?.isTexture)s.add(t)});return s};
// 깊이만 / 사진 + 깊이: 같은 면에 재질만 바꿔 끼운다. 색은 카메라(원점)까지의 거리(로그)로 정한다
const depthMat=()=>new THREE.ShaderMaterial({side:THREE.DoubleSide,vertexShader:'varying float r;void main(){r=length((modelMatrix*vec4(position,1.)).xyz);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:'varying float r;void main(){float s=clamp(log(r/2.)/log(20.),0.,1.);vec3 a=vec3(.176,.333,.647),b=vec3(.882,.863,.765),c=vec3(.784,.294,.157);gl_FragColor=vec4(s<.5?mix(a,b,s*2.):mix(b,c,s*2.-1.),1.);}'});
function skin(v){if(!v.obj||!v.c.show)return;v.obj.traverse(m=>{if(!m.isMesh)return;m.userData.rgb??=m.material;m.userData.depth??=depthMat();m.material=m.userData[v.skin]});draw=true}
function setSkin(v,k){v.skin=k;v.skins.forEach(([x,b])=>b.setAttribute('aria-pressed',x===k));v.legend.hidden=k!=='depth';skin(v)}
function drop(o){if(!o)return;o.traverse(m=>{if(m.userData.rgb){m.userData.depth.dispose();m.material=m.userData.rgb}});scene.remove(o);texs(o).forEach(t=>{t.dispose();t.source.data?.close?.()});o.traverse(m=>{m.geometry?.dispose();if(m.material)[m.material].flat().forEach(x=>x.dispose())})}
// 사진에는 햇빛이 이미 들어 있어 그대로 보이고, 사진 없는 면만 빛을 받는다.
function photo(o){o.traverse(m=>{const a=m.material;if(m.isMesh&&m.geometry.attributes.color){m.material=new THREE.MeshBasicMaterial({vertexColors:true,side:THREE.DoubleSide});a.dispose();return}if(!m.isMesh||!a.map)return;a.map.anisotropy=8;m.material=new THREE.MeshBasicMaterial({map:a.map,alphaTest:a.alphaTest,transparent:a.transparent,side:a.side,color:a.color});a.dispose()});return o}
function facing(o){const v=new THREE.Vector3(),n=new THREE.Vector3(),e1=new THREE.Vector3(),e2=new THREE.Vector3(),a=new THREE.Vector3();o.updateMatrixWorld(true);
 o.traverse(m=>{if(!m.isMesh||!m.material.map||/_[NEW]\d/.test(m.name))return;const p=m.geometry.attributes.position,ix=m.geometry.index,c=ix?ix.count:p.count,g=i=>ix?ix.getX(i):i;
  for(let i=0;i+2<c;i+=3){a.fromBufferAttribute(p,g(i));e1.fromBufferAttribute(p,g(i+1)).sub(a);e2.fromBufferAttribute(p,g(i+2)).sub(a);n.crossVectors(e1,e2);const L=n.length();v.add(n.transformDirection(m.matrixWorld).multiplyScalar(L))}});
 v.y=0;return v.lengthSq()>1e-6?v.normalize():new THREE.Vector3(.4,0,.92).normalize()}
const json=async u=>{const r=await fetch(u);if(!r.ok)throw Error(u);return r.json()};
async function bytes(u,p){const r=await fetch(u);if(!r.ok)throw Error(u);const N=+r.headers.get('content-length'),b=new Uint8Array(N),rd=r.body.getReader();let k=0;for(;;){const {done,value}=await rd.read();if(done)break;b.set(value,k);k+=value.length;p({loaded:k,total:N})}return b.buffer}
const zup=o=>{o.rotation.x=-Math.PI/2;return o};
const LOAD={
 geo:async(c,p,i)=>{const o=photo(await glb(c.alt?c.alt[i][1]:c.f,p));o.userData.front=new THREE.Vector3(...c.front).normalize();
  if(c.edge){const E=[];o.traverse(m=>m.isMesh&&E.push(m));E.forEach(m=>m.add(new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry,20),new THREE.LineBasicMaterial({color:0x5b625c}))))}return o},
 bld:async(c,p,i)=>{const o=photo(await glb(c.alt[i][1],p));o.userData.front=facing(o);return o},
 raw:async(c,p)=>{const o=await glb('d/trellis.glb',p);return photo(o)},
 photo:async(c,p)=>{const g=new THREE.Group();const [a,b]=await Promise.all([glb('d/mass.glb'),glb('d/massground.glb',p)]);g.add(zup(photo(a)),zup(photo(b)));g.userData.focus=a;return g},
 pts:async(c,p,i)=>{const f=c.alt?c.alt[i][1]:c.f,[m,b]=await Promise.all([json(`d/${f}.json`),bytes(`d/${f}.bin`,p)]),g=new THREE.BufferGeometry();
  // uint16 자리는 0–1 로 풀고 물체의 축척으로 되돌린다
  g.setAttribute('position',new THREE.BufferAttribute(new Uint16Array(b,0,m.n*3),3,true));g.setAttribute('color',new THREE.BufferAttribute(new Uint8Array(b,m.n*6,m.n*3),3,true));
  g.boundingBox=new THREE.Box3(new THREE.Vector3(0,0,0),new THREE.Vector3(1,1,1));g.boundingSphere=new THREE.Sphere(new THREE.Vector3(.5,.5,.5),.9);
  const o=new THREE.Points(g,new THREE.PointsMaterial({size:c.size,vertexColors:true}));o.material.onBeforeCompile=s=>{s.vertexShader=s.vertexShader.replace('#include <color_vertex>','#include <color_vertex>\n vColor=pow(vColor,vec3(2.2));')};
  o.scale.fromArray(m.s.map(x=>x*65535));o.position.fromArray(m.lo);const w=zup(new THREE.Group());w.add(o);if(c.front)w.userData.front=new THREE.Vector3(...c.front).normalize();return w},
 ground:async(c,p)=>{const [m,t,...b]=await Promise.all([json('d/ground.json'),new THREE.TextureLoader().loadAsync('d/ground.webp'),...['203all','205all','208all'].map(i=>glb(`m/${i}s.glb`))]);
  t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=8;const nx=m.x.length,ny=m.y.length,P=[],U=[],I=[];
  for(let r=0;r<ny;r++)for(let k=0;k<nx;k++){P.push(m.x[k],Math.min(m.h[r*nx+k],66)-63.45,-m.y[r]);U.push((m.x[k]-m.x0)/m.w,1-(m.y1-m.y[r])/m.l);if(r&&k){const a=(r-1)*nx+k-1;I.push(a,a+nx,a+1,a+1,a+nx,a+nx+1)}}
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(U,2));g.setIndex(I);
  const o=new THREE.Group(),f=new THREE.Group();b.forEach(x=>f.add(photo(x)));o.add(f,new THREE.Mesh(g,new THREE.MeshBasicMaterial({map:t,alphaTest:.5,side:THREE.DoubleSide})));o.userData.front=new THREE.Vector3(.15,0,1).normalize();return o},
 cheongnim:async(c,p)=>{const list=await json('cheongnim/list.json'),g=new THREE.Group(),f=new THREE.Group(),seen=new Map();g.add(f);g.userData.focus=f;let n=0;
  for(const b of [...list,null]){const o=await glb(`cheongnim/buildings/${b?b.id:'scenery'}.glb`);if(b){const k=b.h/b.mh;o.scale.y=k;o.position.y=b.y-b.my*k}
   o.traverse(m=>{if(!m.isMesh)return;for(const x of [m.material].flat())for(const k in x){const t=x[k];if(!t?.isTexture||!t.name)continue;const id=t.name+k+t.wrapS+t.wrapT,s=seen.get(id);if(!s)seen.set(id,t);else if(s!==t){x[k]=s;t.dispose();if(t.source!==s.source)t.source.data?.close?.()}}});
   (b?f:g).add(o);p({loaded:++n,total:list.length+1})}return g}};
let touched=false,nudge=null;
function mark(v,k){v.views.forEach(([x,b])=>b.setAttribute('aria-pressed',x===k))}
function seen(){if(!touched){touched=true;views.forEach(v=>v.coach.hidden=true)}}
function used(){if(cur&&!cur.ins)mark(cur,null);nudge=null;seen()}
ctl.addEventListener('start',used);
function sway(){if(touched||matchMedia('(prefers-reduced-motion:reduce)').matches)return;nudge={t0:performance.now(),o:cam.position.clone().sub(ctl.target)}}
const UP=new THREE.Vector3(0,1,0);
function mode(v,on){v.ins=on;cam.fov=on?72:40;ctl.rotateSpeed=on?-.45:1;ctl.enableZoom=ctl.enablePan=!on}
function view(v,kind=v.c.inside?0:undefined){const ins=typeof kind==='number';mode(v,ins);mark(v,kind??'out');nudge=null;if(ins){const f=new THREE.Vector3(...v.c.front).normalize(),p=new THREE.Vector3(-f.z,0,f.x).multiplyScalar(kind);
  cam.near=.05;cam.far=400;cam.position.copy(p);ctl.target.copy(p).addScaledVector(f,.05);ctl.minDistance=.05;ctl.maxDistance=.05;ctl.maxPolarAngle=Math.PI;cam.updateProjectionMatrix();ctl.update();draw=true;return}
 const o=v.obj;o.updateMatrixWorld(true);const b=new THREE.Box3().setFromObject(o.userData.focus||o),c=b.getCenter(new THREE.Vector3()),F=o.userData.front||new THREE.Vector3(.4,0,.92).normalize();
 const d=F.clone().addScaledVector(new THREE.Vector3(-F.z,0,F.x),-.25);d.y=v.c.up??.18;if(kind==='back')d.multiplyScalar(-1).setY(v.c.up??.18);if(kind==='top')d.copy(F).multiplyScalar(.2).setY(1);d.normalize();
 cam.position.copy(c).add(d);cam.lookAt(c);cam.updateMatrixWorld();const q=cam.quaternion.clone().invert(),h=Math.tan(cam.fov*Math.PI/360),w=h*cam.aspect;let D=0;
 for(let i=0;i<8;i++){const p=new THREE.Vector3(i&1?b.max.x:b.min.x,i&2?b.max.y:b.min.y,i&4?b.max.z:b.min.z).sub(c).applyQuaternion(q);D=Math.max(D,p.z+Math.max(Math.abs(p.x)/w,Math.abs(p.y)/h))}
 D*=cam.aspect<1?Math.max(v.c.z||1.04,.88):v.c.z||1.04;cam.position.copy(c).addScaledVector(d,D);cam.near=D/400;cam.far=D*12;cam.updateProjectionMatrix();ctl.target.copy(c);ctl.minDistance=D*.04;ctl.maxDistance=D*3;ctl.maxPolarAngle=Math.PI*.55;ctl.update();draw=true}
const size=()=>{if(!cur)return;const w=cur.stage.clientWidth,h=cur.stage.clientHeight;if(!w||!h)return;R.setSize(w,h);cam.aspect=w/h;cam.updateProjectionMatrix();draw=true};
new ResizeObserver(()=>size()).observe(document.body);
// 화면 하나(WebGL 하나)를 지금 보는 자리로 옮겨 쓴다. 휴대폰에서 3D 화면을 여러 개 띄우면 메모리가 모자라기 때문이다.
function leave(){const v=cur;if(!v)return;cur=null;if(v.obj){if(cv.parentNode===v.stage&&v.live){R.render(scene,cam);v.img.src=cv.toDataURL('image/jpeg',.85)}v.cam=[cam.position.clone(),ctl.target.clone()];scene.remove(v.obj)}cv.remove();v.coach.hidden=true;nudge=null;ctl.autoRotate=false;v.spin.setAttribute('aria-pressed','false');v.live=false}
const kept=[];
function show(v){if(cur!==v)leave();cur=v;scene.add(v.obj);v.stage.insertBefore(cv,v.msg);size();cv.style.touchAction=big===v?'none':'pan-y';v.live=true;v.go.hidden=true;v.seg.hidden=v.tools.hidden=false;v.coach.hidden=touched;
 if(v.cam){mode(v,v.ins);if(v.ins)ctl.maxPolarAngle=Math.PI;[cam.position,ctl.target].forEach((x,i)=>x.copy(v.cam[i]));const D=cam.position.distanceTo(ctl.target);cam.near=Math.max(.05,D/400);cam.far=Math.max(400,D*12);cam.updateProjectionMatrix();ctl.minDistance=0;ctl.maxDistance=Infinity;ctl.update()}else view(v);sway();
 const i=kept.indexOf(v);if(i>=0)kept.splice(i,1);kept.push(v);while(kept.length>2){const x=kept.shift();drop(x.obj);x.obj=null}}
async function open(v,i=v.i){if(v.busy)return;if(v.obj&&i===v.i){if(cur!==v)show(v);return}
 v.busy=true;v.go.hidden=true;v.msg.textContent='불러오는 중';try{const o=await LOAD[v.c.kind](v.c,e=>{if(e.total)v.msg.textContent=`불러오는 중 ${Math.min(100,Math.round(e.loaded/e.total*100))}%`},i);
  if(v.obj){const k=cur===v&&v.live;if(k)v.cam=[cam.position.clone(),ctl.target.clone()];drop(v.obj)}v.obj=o;v.i=i;skin(v);v.alts.forEach((b,k)=>b.setAttribute('aria-pressed',k===i));v.msg.textContent='';v.box.dataset.ready=i;
  if(!v.box.closest('section').hidden&&(want===v||cur===v||!cur||big===v))show(v);else kept.push(v)}
 catch(e){console.error(e);v.msg.textContent='불러오지 못했습니다. 연결을 확인하고 다시 눌러 주세요.';v.go.hidden=false}v.busy=false}
let want=null;
function pick(){if(big)return;const mid=innerHeight/2;let best=null,bd=1e9;for(const v of views){if(v.box.closest('section').hidden)continue;const r=v.stage.getBoundingClientRect();if(r.bottom<60||r.top>innerHeight-40)continue;const d=Math.abs((r.top+r.bottom)/2-mid);if(d<bd){bd=d;best=v}}
 want=best;if(!best)return;if(best.obj){if(cur!==best)show(best)}else if(best.c.mb<8&&!best.busy)open(best)}
let tm;const later=()=>{clearTimeout(tm);tm=setTimeout(pick,140)};addEventListener('scroll',later,{passive:true});addEventListener('resize',later);
function expand(v,on){v.box.classList.toggle('big',on);document.body.classList.toggle('big',on);big=on?v:null;v.exp.textContent=on?'닫기':'크게 보기';document.body.style.setProperty('--sb',on?'env(safe-area-inset-bottom)':'0px');cv.style.touchAction=on?'none':'pan-y';if(v.obj){size();if(!v.ins)view(v,'out');v.cam=null}if(!on)v.box.scrollIntoView({block:'center'})}
addEventListener('keydown',e=>{if(e.key==='Escape'&&big)big.exp.click()});
const views=$$('.v').map(box=>{const c=V[box.dataset.v],v={box,c,i:0},B=(t,f,cl='')=>{const b=el('button',{type:'button',textContent:t,className:cl});b.onclick=f;return b},act=f=>()=>{if(!v.obj)return open(v);if(cur!==v)show(v);f()};
 v.img=el('img',{src:`img/p-${box.dataset.v}.webp`,alt:'',onerror(){this.style.visibility='hidden'},onload(){this.style.visibility=''}});v.msg=el('div',{className:'msg'});v.msg.setAttribute('role','status');v.go=B(`3D 열기 (${c.mb<1?'1MB 이하':Math.round(c.mb)+'MB'})`,()=>{want=v;open(v)},'go');v.stage=el('div',{className:'stage'},v.img,v.msg,v.go);
 v.stage.addEventListener('wheel',e=>{if(big!==v&&!e.ctrlKey)e.stopPropagation()},{capture:true,passive:true});
 v.spin=B('자동 회전',act(()=>{used();ctl.autoRotate=!ctl.autoRotate;v.spin.setAttribute('aria-pressed',ctl.autoRotate)}));v.spin.setAttribute('aria-pressed','false');v.exp=B('크게 보기',()=>{if(!v.obj)open(v);else if(cur!==v)show(v);expand(v,big!==v)},'exp');
 v.alts=(c.alt||[]).map(([t],i)=>{const b=B(t,()=>{seen();open(v,i)});b.setAttribute('aria-pressed',i===0);return b});
 v.views=[...(c.inside||[]).map(([t,x])=>[x,t]),['out',c.inside?'밖에서':'앞에서'],...(c.kind==='bld'||c.back?[['back','뒤에서']]:[]),...(c.inside?[]:[['top','위에서']])].map(([k,t])=>{const b=B(t,act(()=>{if(k!==0&&!touched)used();view(v,k)}));b.setAttribute('aria-pressed','false');return [k,b]});
 v.seg=el('div',{className:'seg',hidden:true},...v.views.map(x=>x[1]));v.seg.setAttribute('role','group');v.seg.setAttribute('aria-label','보는 자리');
 v.tools=el('div',{className:'tools',hidden:true},...(c.inside?[]:[v.spin]),v.exp);
 const coarse=matchMedia('(pointer:coarse)').matches;v.coach=el('div',{className:'coach',hidden:true},el('b',{textContent:coarse?'옆으로 밀어 돌려 보세요':'마우스로 끌어 돌려 보세요'}),el('span',{textContent:c.inside?'제자리에서 고개를 돌리듯 움직입니다':coarse?'두 손가락으로 확대합니다':'‘크게 보기’에서는 휠로 확대합니다'}));
 v.stage.append(v.coach,v.seg,v.tools);v.bar=el('div',{className:'bar'},...(v.alts.length?[el('span',{className:'lab',textContent:'모델'}),...v.alts]:[]));
 if(c.show){v.skin=c.show;v.skins=[['depth','깊이만'],['rgb','사진 + 깊이']].map(([k,t])=>[k,B(t,act(()=>{seen();setSkin(v,k)}))]);v.legend=el('div',{className:'legend'},'2m',el('i'),'40m');v.stage.append(v.legend);
  v.bar=el('div',{className:'bar pick'},el('div',{className:'grp'},el('span',{className:'lab',textContent:'모델'}),...v.alts),el('div',{className:'grp'},el('span',{className:'lab',textContent:'보기'}),...v.skins.map(x=>x[1])));setSkin(v,v.skin)}v.bar.hidden=!v.alts.length;
 box.append(v.stage,v.bar);return v});
$$('.f').forEach(box=>{const d=box.dataset,src=d.src||`http://${location.hostname}:${d.port}/`,st=el('div',{className:'stage'}),go=el('button',{type:'button',className:'go',textContent:`3D 열기 (${d.mb}MB)`}),ex=el('button',{type:'button',className:'exp',textContent:'크게 보기',hidden:true}),cl=el('button',{type:'button',textContent:'끄기',hidden:true});
 if(d.poster||d.port)st.append(el('img',{src:d.poster||`img/p-${d.port}.webp`,alt:'',onerror(){this.remove()}}));st.append(go);let fr;
 const zoom=on=>{box.classList.toggle('big',on);document.body.classList.toggle('big',on);ex.textContent=on?'닫기':'크게 보기';big=on?{exp:ex}:null},off=()=>{if(!fr)return;zoom(false);fr.remove();fr=null;go.hidden=false;ex.hidden=cl.hidden=true};
 go.onclick=()=>{leave();$$('.f').forEach(x=>x!==box&&x.off());fr=el('iframe',{src,title:d.title});st.append(fr);go.hidden=true;ex.hidden=cl.hidden=false;if(matchMedia('(pointer:coarse)').matches)zoom(true)};ex.onclick=()=>zoom(!box.classList.contains('big'));cl.onclick=off;box.off=off;
 box.append(st,el('div',{className:'bar'},cl,ex),el('p',{className:'hint'},el('a',{href:src,target:'_blank',rel:'noopener',textContent:'새 화면에서 열기'})))});
$$('footer a[data-port]').forEach(a=>a.href=`http://${location.hostname}:${a.dataset.port}/`);
const secs=$$('main>section'),tabs=document.getElementById('tabs'),OLD={203:'b203',205:'b205',208:'b208',site:'b203',ground:'ground',cheongnim:'cheongnim',photo:'photo',points:'mvs',spot:'smesh',gen:'trellis'};
// 단계 끝마다 다음 단계로 가는 단추
const ways=[...document.querySelectorAll('#ways button')];ways.forEach(b=>b.onclick=()=>tab(secs.find(s=>s.dataset.way===b.dataset.way).dataset.tab));
secs.forEach((s,i)=>{const n=secs[i+1];const p=secs[i-1],same=x=>x&&x.dataset.way===s.dataset.way,nm=x=>x.dataset.name.replace(/^\d+ /,''),go=(x,t,c)=>el('button',{type:'button',className:c,onclick:()=>tab(x.dataset.tab)},el('small',{textContent:t}),nm(x)),nav=el('div',{className:'step-nav'});
 if(same(p))nav.append(go(p,'이전 단계','prev'));if(same(n))nav.append(go(n,'다음 단계','next'));else if(n)nav.append(el('button',{type:'button',className:'next',onclick:()=>tab(n.dataset.tab)},el('small',{textContent:'다른 방법'}),'건물 복원 보기'));s.append(nav)});
function tab(id,push=true){const s=secs.find(x=>x.dataset.tab===id)||secs[0];leave();for(let i=kept.length;i--;)if(kept[i].c.mb>10){drop(kept[i].obj);kept[i].obj=null;kept[i].go.hidden=false;kept.splice(i,1)}$$('.f').forEach(x=>x.off());secs.forEach((x,i)=>{x.hidden=x!==s;tabs.children[i].setAttribute('aria-selected',x===s);tabs.children[i].tabIndex=x===s?0:-1;tabs.children[i].hidden=x.dataset.way!==s.dataset.way});ways.forEach(b=>b.setAttribute('aria-pressed',b.dataset.way===s.dataset.way));
 tabs.style.setProperty('--n',secs.filter(x=>x.dataset.way===s.dataset.way).length);if(push){history.pushState(null,'','#'+s.dataset.tab);if(scrollY>document.querySelector('header').offsetHeight)scrollTo(0,document.querySelector('header').offsetHeight)}later()}
secs.forEach(s=>{s.id='t-'+s.dataset.tab;s.setAttribute('role','tabpanel');const [,num,nm]=s.dataset.name.match(/^(\d+) (.*)$/),b=el('button',{type:'button'},el('i',{textContent:num}),el('span',{textContent:nm}));b.setAttribute('role','tab');b.setAttribute('aria-controls',s.id);b.onclick=()=>tab(s.dataset.tab);tabs.append(b)});
tabs.onkeydown=e=>{const k={ArrowRight:1,ArrowLeft:-1}[e.key];if(!k)return;const w=secs.filter(s=>s.dataset.way===secs.find(s=>!s.hidden).dataset.way),i=(w.findIndex(s=>!s.hidden)+k+w.length)%w.length;tab(w[i].dataset.tab);tabs.children[secs.indexOf(w[i])].focus()};
function route(){const h=location.hash.slice(1),o=OLD[h];tab(o?$$(`[data-v=${o}]`)[0].closest('section').dataset.tab:h==='before'?'site':h,false);if(o)requestAnimationFrame(()=>$$(`[data-v=${o}]`)[0].scrollIntoView({block:'center'}))}
addEventListener('popstate',route);route();
cv.addEventListener('webglcontextlost',e=>{e.preventDefault();if(cur)cur.msg.textContent='메모리가 모자라 3D가 멈췄습니다. 새로고침해 주세요.'});
R.setAnimationLoop(()=>{if(!cur?.live)return;
 if(nudge){const k=(performance.now()-nudge.t0)/1800;if(k>=1){cam.position.copy(ctl.target).add(nudge.o);nudge=null}else cam.position.copy(ctl.target).add(nudge.o.clone().applyAxisAngle(UP,.2*Math.sin(k*Math.PI*2)*(1-k)));draw=true}
ctl.update();if(draw||ctl.autoRotate){draw=false;R.render(scene,cam)}});
