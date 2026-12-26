import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { snapStripEnd, washDirection, floodDirection, panToward, surfacePoint, distance } from './placement.js';
import { TOLERANCE, penetration, pointInside, unsupportedOnWall, outsideRoof, nearestWall, anchorOf, anchorToWorld } from './geometry.js';
import { readSite, heightLabel, heightSummary, countDongs } from './site.js';
import { loadGLB } from './glb.js';
import { loadLand } from './land.js';
import { loadAround, paintAround } from './around.js';
import { dress, shine, setNightLight } from './night.js';
import { loadCatalogs, loadIndex, findComplexes } from './search.js';

const $ = (id) => document.getElementById(id);
const canvasHost = $('viewport');
// 화면에 보이는 근사 색이다. 실제 등기구 색과 다를 수 있다.
const TONES = { '3000K':'#ffb46b', '6500K':'#fff9fd' };
const TONE_NAMES = { '3000K':'전구색 3000K', '6500K':'하얀색 6500K', rgb:'다른 색' };
const KIND_NAMES = { line:'라인조명', indirect:'간접조명', flood:'투광기' };
const scene = new THREE.Scene();
/** 위에서 아래로 번지는 하늘 */
function sky(...colors){
  const c=document.createElement('canvas');c.width=2;c.height=256;const g=c.getContext('2d'),f=g.createLinearGradient(0,0,0,256);
  colors.forEach((k,i)=>f.addColorStop(i/(colors.length-1),k));g.fillStyle=f;g.fillRect(0,0,2,256);
  const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t;
}
const SKY={night:sky('#030812','#0a1730','#22314d','#22314d'),day:sky('#8fc3ea','#c9e3f3','#dcebf4')};
scene.fog = new THREE.FogExp2(0x07121d, 0.00065);
const camera = new THREE.PerspectiveCamera(55, 1, 0.25, 12000);
camera.position.set(360, 390, 530);
const renderer = new THREE.WebGLRenderer({ antialias:true, alpha:false, powerPreference:'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.5;
canvasHost.appendChild(renderer.domElement);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.075;
controls.maxPolarAngle = Math.PI / 2.02;
controls.minDistance = 6;
controls.maxDistance = 2500;
controls.target.set(0, 24, 0);
controls.update();
const ambient = new THREE.HemisphereLight(0xa4cfff, 0x203444, 2.0);
scene.add(ambient);
const sun = new THREE.DirectionalLight(0xffedd3, 2.0);
sun.position.set(-250, 450, 180);
scene.add(sun);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(3000,3000), new THREE.MeshStandardMaterial({color:0x203c34,roughness:1}));
ground.rotation.x=-Math.PI/2;
ground.position.y=-0.15;
scene.add(ground);
// 클릭을 판정하는 면 (윤곽의 벽 + 지붕) 과 보이는 모델을 나눈다. buildingMesh 는 판정용이고 화면에 그리지 않는다.
let buildingMesh=null;
let pickFaces=[];            // 삼각형 번호 → {record, wall} (지붕은 wall = null)
let buildingRecords=[];
let site=null;
let home={position:[360,390,530],target:[0,24,0]};
let installed=[];
let selectedId=null;
let pending=[];
let mode='line';
let night=true;
let dataLoaded=false;
let counter=0;
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
const markerGroup = new THREE.Group();
const lightGroup = new THREE.Group();
const modelGroup = new THREE.Group();
const sceneryGroup = new THREE.Group();
const landGroup = new THREE.Group();
let land=null;               // 항공 사진을 입힌 땅 (없으면 ground 평면만 쓴다)
const aroundGroup = new THREE.Group();        // 단지 둘레의 3D. 누르는 곳을 가리지 않게 pick 에는 넣지 않는다
scene.add(markerGroup,lightGroup,modelGroup,sceneryGroup,landGroup,aroundGroup);
const tempV=new THREE.Vector3();
const labels = document.createElement('div');
labels.style.cssText='position:absolute;inset:0;pointer-events:none;overflow:hidden;';
canvasHost.appendChild(labels);

/** 화면 위의 안내. kind: '' 할 일 · 'bad' 안 되는 까닭 · 'done' 방금 된 일 */
function setStatus(message,kind=''){$('status').textContent=message;$('coach').className='coach '+kind;}
const FAR=330;                            // 이보다 먼 건물을 누르면 점을 찍지 않고 먼저 다가간다 (m)
const STEP_COUNT={line:2,indirect:3,flood:1};
/** 단계 동그라미: 지난 것은 초록, 지금은 파랑 */
function drawSteps(){
  const n=STEP_COUNT[mode],list=$('steps');list.hidden=n<2||selectedId!=null;
  list.replaceChildren(...Array.from({length:n},(_,i)=>{const li=document.createElement('li');li.textContent=String(i+1);li.className=i<pending.length?'past':i===pending.length?'now':'';return li;}));
  $('btnCancel').hidden=!pending.length;$('btnUndo').disabled=!pending.length&&!installed.length;
}
function banner(message,kind=''){$('datasetBanner').textContent=message;$('datasetBanner').className='dataset-banner '+kind;}
let toneMode='3000K';                    // 다음에 설치할 조명의 색 방식
function currentColor(){return toneMode==='rgb'?$('color').value:TONES[toneMode];}
function currentIntensity(){return Number($('intensity').value);}
function currentAngle(){return Number($('angle').value);}
function currentElevation(){return Number($('elevation').value);}
function currentOffset(){return Number($('surfaceOffset').value)/100;}
function currentSnap(){return $('snapAxis').checked;}
function worldNormal(n){return new THREE.Vector3(...n).normalize();}
function offsetPoint(point, normal, meters){return v3(surfacePoint(array3(point),array3(normal),meters));}
const recordOf=id=>buildingRecords.find(b=>String(b.id)===String(id))||null;
function inferNormal(record,at){
  // V1 JSON 에는 면의 방향이 없다. 가장 가까운 벽 (꼭대기면 지붕) 으로 본다.
  if(!record)return [0,0,1];
  if(at[1]>record.base_y+record.roof_height-.3)return [0,1,0];
  const w=nearestWall(record,at);return w?[w.normal[0],0,w.normal[1]]:[0,0,1];
}
function entryNormal(entry){return worldNormal(entry.normal);}
/** 투광기의 정면: 벽이면 벽의 바깥쪽, 지붕이면 가장 가까운 변의 바깥쪽 */
function frontOf(record,point,normal){
  if(Math.abs(normal[1])<=.75)return [normal[0],0,normal[2]];
  const w=record&&nearestWall(record,point);return w?[w.normal[0],0,w.normal[1]]:[0,0,1];
}
function v3(p){return new THREE.Vector3(p[0],p[1],p[2]);}
const normal3=v=>[v.x,v.y,v.z].map(n=>Number(n.toFixed(6)));
function array3(v){return [Number(v.x.toFixed(3)),Number(v.y.toFixed(3)),Number(v.z.toFixed(3))];}
function disposeObject(node){node.traverse(obj=>{if(obj.geometry)obj.geometry.dispose();if(obj.material){if(Array.isArray(obj.material))obj.material.forEach(m=>m.dispose());else obj.material.dispose();}});}
function resetGroup(group){while(group.children.length){const obj=group.children[0];group.remove(obj);disposeObject(obj);}}
function colorForBuilding(tags,id){const color = new THREE.Color(); const t=(tags.building || '').toLowerCase();
  if(t==='apartments'||t==='residential')color.set('#a0aebb');
  else if(t==='commercial'||t==='office')color.set('#91b0bb');
  else if(t==='industrial'||t==='warehouse')color.set('#9a9eaa');
  else color.set('#b5bdba');
  const variation=((id*2654435761>>>0)%17-8)/100;
  return color.multiplyScalar(1+variation);
}
/** 벽 (왼쪽 아래부터 두 삼각형) 과 지붕 뚜껑. faces 에 삼각형마다 어느 면인지 적는다. */
function buildingFaces(records,faces=null){
  const pos=[],norm=[],col=[];
  const push=(p,n,c)=>{pos.push(...p);norm.push(...n);col.push(c.r,c.g,c.b);};
  records.forEach((b,index)=>{
    const wall=colorForBuilding({building:b.use},Number(b.id)||index),roof=wall.clone().multiplyScalar(.68);
    for(const w of b.walls){
      const n=[w.normal[0],0,w.normal[1]],q=[[w.a[0],w.y0,w.a[1]],[w.b[0],w.y0,w.b[1]],[w.b[0],w.y1,w.b[1]],[w.a[0],w.y1,w.a[1]]];
      for(const i of [0,1,2,0,2,3])push(q[i],n,wall);
      faces?.push({record:b,wall:w},{record:b,wall:w});
    }
    const y=b.base_y+b.roof_height;
    for(const t of THREE.ShapeUtils.triangulateShape(b.outline.map(p=>new THREE.Vector2(p[0],-p[1])),[])){
      for(const i of t)push([b.outline[i][0],y,b.outline[i][1]],[0,1,0],roof);
      faces?.push({record:b,wall:null});
    }
  });
  const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
  g.setAttribute('normal',new THREE.Float32BufferAttribute(norm,3));
  g.setAttribute('color',new THREE.Float32BufferAttribute(col,3));
  g.computeBoundingSphere();
  return g;
}
const boxMaterial=new THREE.MeshStandardMaterial({vertexColors:true,roughness:.86,metalness:.03,side:THREE.DoubleSide});
function boxModel(records){
  for(const b of records){const m=new THREE.Mesh(buildingFaces([b]),boxMaterial);m.userData.buildingId=b.id;dress(m,b);modelGroup.add(m);}
}
function makeBuildings(data){
  buildingRecords=data.buildings;pickFaces=[];
  buildingMesh=new THREE.Mesh(buildingFaces(buildingRecords,pickFaces),new THREE.MeshBasicMaterial({side:THREE.DoubleSide}));
  buildingMesh.name='OSM_BUILDINGS';buildingMesh.visible=false;
  scene.add(buildingMesh);
  boxModel(buildingRecords.filter(b=>!b.mesh));
}
/** 보이는 모델 (GLB). 못 읽은 건물은 벽 면을 그대로 그린다. 돌려주는 값은 못 읽은 파일 목록이다. */
async function loadModels(data,base,progress){
  const failed=[],jobs=data.buildings.filter(b=>b.mesh).map(b=>({record:b,path:b.mesh.path})).concat(data.scenery.map(m=>({path:m.path})));
  let done=0;
  for(const job of jobs){
    progress(++done,jobs.length);
    try{
      const g=await loadGLB(new URL(job.path,base).href),b=job.record;
      if(b){                                   // 모델을 만든 높이와 자료의 높이가 다르면 세로로만 맞춘다
        const k=b.height/(b.mesh.height||b.height);
        g.scale.y=k;g.position.y=b.base_y-(b.mesh.base_y??b.base_y)*k;g.userData.buildingId=b.id;
      }
      dress(g,b||null);(b?modelGroup:sceneryGroup).add(g);
    }catch(err){console.warn(err);failed.push(job.path);if(job.record)boxModel([job.record]);}
  }
  modelGroup.updateMatrixWorld(true);sceneryGroup.updateMatrixWorld(true);relight();
  return failed;
}
function makeRoads(data){
  let points=[];
  const widthOf={motorway:16,trunk:14,primary:11,secondary:9,tertiary:8,residential:5,service:3,footway:1.6,path:1.2,pedestrian:3};
  for(const road of data.roads||[]){const arr=road.points||[];let w=widthOf[road.type]||4;
    for(let i=1;i<arr.length;i++){
      const a=arr[i-1],b=arr[i];if(!a||!b)continue;
      const dx=b[0]-a[0],dz=-(b[1]-a[1]),len=Math.hypot(dx,dz);if(len<.05)continue;
      const ox=dz/len*w/2,oz=-dx/len*w/2;
      const az=-a[1],bz=-b[1],y=-.07;
      points.push(a[0]+ox,y,az+oz,a[0]-ox,y,az-oz,b[0]+ox,y,bz+oz,
                  b[0]+ox,y,bz+oz,a[0]-ox,y,az-oz,b[0]-ox,y,bz-oz);
    }
  }
  if(!points.length)return;
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(points,3));g.computeVertexNormals();
  const obj=new THREE.Mesh(g,new THREE.MeshBasicMaterial({color:0x4c6266,side:THREE.DoubleSide}));
  obj.name='OSM_ROADS';scene.add(obj);
}
function pick(evt, allowSky=false){
  const rect=renderer.domElement.getBoundingClientRect();
  pointer.x=((evt.clientX-rect.left)/rect.width)*2-1;
  pointer.y=-((evt.clientY-rect.top)/rect.height)*2+1;
  raycaster.setFromCamera(pointer,camera);
  const hits=raycaster.intersectObjects(buildingMesh?[buildingMesh,ground,sceneryGroup,landGroup]:[ground],true);
  if(!hits.length){
    if(!allowSky||!pending.length)return null;
    // An empty-sky click becomes a free 3D direction point at the source's depth.
    const forward=camera.getWorldDirection(new THREE.Vector3());
    const aimPlane=new THREE.Plane().setFromNormalAndCoplanarPoint(forward,pending[0].point);
    const target=new THREE.Vector3();
    if(!raycaster.ray.intersectPlane(aimPlane,target))raycaster.ray.at(40,target);
    return {point:target,normal:new THREE.Vector3(0,1,0),buildingId:null,isBuilding:false,isSky:true};
  }
  const h=hits[0],face=h.object===buildingMesh?pickFaces[h.faceIndex]:null;
  if(!face)return {point:h.point.clone(),normal:new THREE.Vector3(0,1,0),buildingId:null,isBuilding:false,isSky:false};
  const w=face.wall,normal=w?new THREE.Vector3(w.normal[0],0,w.normal[1]):new THREE.Vector3(0,1,0);
  // 옥상 난간 너머로 벽의 안쪽을 누른 경우
  if(normal.dot(raycaster.ray.direction)>0)return {point:h.point.clone(),normal,buildingId:face.record.id,isBuilding:false,isInner:true,isSky:false};
  return {point:h.point.clone(),normal,buildingId:face.record.id,isBuilding:true,isSky:false};
}
function makeCylinder(a,b,r,color,opacity=1){const d=new THREE.Vector3().subVectors(b,a),len=d.length();
  if(len<0.001)return null;
  // 톤매핑을 거치면 밝은 색이 모두 흰색이 된다. 관은 고른 색 그대로 그린다.
  const geometry=new THREE.CylinderGeometry(r,r,len,8,1,false);
  const material=opacity>=1?new THREE.MeshBasicMaterial({color,toneMapped:false}):new THREE.MeshBasicMaterial({color,toneMapped:false,transparent:true,opacity,depthWrite:false,blending:THREE.AdditiveBlending});
  const mesh=new THREE.Mesh(geometry,material);
  mesh.position.copy(a).add(b).multiplyScalar(.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),d.normalize());
  return mesh;
}
function newMarker(point,normal=new THREE.Vector3(0,1,0)){const m=new THREE.Mesh(new THREE.SphereGeometry(Math.min(.42,.006*camera.position.distanceTo(point)),12,8),new THREE.MeshBasicMaterial({color:0xffdd80,depthTest:false}));m.position.copy(point).addScaledVector(normal,.25);markerGroup.add(m);}
function addBeam(parent,source,target,color,angle){
  const d=source.distanceTo(target);
  // 빛줄기를 보이는 원뿔 (실제 광학 시뮬레이션 아님). 벽에 닿는 빛은 night.js 가 셈한다
  const coneRadius=Math.tan(THREE.MathUtils.degToRad(angle/2))*d;
  const beam=new THREE.Mesh(new THREE.ConeGeometry(coneRadius,d,20,1,true),new THREE.ShaderMaterial({
    uniforms:{uColor:{value:color.clone().convertLinearToSRGB()}},transparent:true,blending:THREE.AdditiveBlending,depthWrite:false,side:THREE.DoubleSide,
    vertexShader:'varying float vFar;varying vec3 vN,vE;void main(){vFar=1.-uv.y;vec4 p=modelViewMatrix*vec4(position,1.);vN=normalMatrix*normal;vE=-p.xyz;gl_Position=projectionMatrix*p;}',
    fragmentShader:'varying float vFar;varying vec3 vN,vE;uniform vec3 uColor;void main(){float edge=pow(abs(dot(normalize(vN),normalize(vE))),1.5);gl_FragColor=vec4(uColor,.22*edge*pow(1.-vFar,2.2));}'}));
  beam.position.copy(source).add(target).multiplyScalar(.5);
  beam.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),source.clone().sub(target).normalize());
  parent.add(beam);
}
function createVisual(entry){
  const parent=new THREE.Group();parent.userData.entryId=entry.id;
  const c=new THREE.Color(entry.color||TONES['3000K']);
  const p=entry.points.map(v3);
  const n=entryNormal(entry);
  const gap=THREE.MathUtils.clamp(entry.offset??.18,.08,.5);
  let labelAt;
  if(entry.type==='line'||entry.type==='indirect'){
    const a=offsetPoint(p[0],n,gap),b=offsetPoint(p[1],n,gap);
    // Fixture radius is in real-world meters (V1 had a 0.5 m radius).
    const r=entry.type==='line'?.045:.075;
    const tube=makeCylinder(a,b,r,c);if(tube)parent.add(tube);
    const halo=makeCylinder(a,b,r*2.7,c,.18);if(halo){halo.material.side=THREE.BackSide;parent.add(halo);}   // 뒤쪽 면만 그려 관의 색을 덮지 않는다
    labelAt=a.clone().add(b).multiplyScalar(.5);
  }else if(entry.type==='flood'){
    const src=offsetPoint(p[0],n,gap+.16);
    const elevation=Number.isFinite(entry.elevation)?entry.elevation:40;
    const dir=v3(floodDirection(entry.front,entry.pan,elevation));
    const dst=src.clone().addScaledVector(dir,34);
    const fixture=new THREE.Mesh(new THREE.SphereGeometry(.28,12,10),new THREE.MeshBasicMaterial({color:c,toneMapped:false}));
    fixture.position.copy(src);parent.add(fixture);
    addBeam(parent,src,dst,c,entry.angle||45);
    labelAt=src;
  }
  lightGroup.add(parent);
  const label=document.createElement('div');
  label.className='length-label';
  label.textContent=(entry.type==='flood'?'투광기':'')+(entry.length!=null?entry.length.toFixed(2)+' m':'');
  labels.appendChild(label);
  return {group:parent,label,at:labelAt};
}
function disposeEntry(e){if(!e.visual)return;lightGroup.remove(e.visual.group);disposeObject(e.visual.group);e.visual.label.remove();e.visual=null;}
/** 단 조명이 벽과 땅에 내는 빛 */
function lampOf(e){
  const n=array3(entryNormal(e)),gap=THREE.MathUtils.clamp(e.offset??.18,.08,.5),color=new THREE.Color(e.color),base={kind:e.type,normal:n,color,buildingId:e.buildingId};
  if(e.type==='flood'){
    const a=surfacePoint(e.points[0],n,gap+.16);
    return {...base,a,b:a,dir:floodDirection(e.front,e.pan,e.elevation),cos:Math.cos(THREE.MathUtils.degToRad((e.angle||45)/2)),power:e.intensity*1.6};
  }
  const [a,b]=e.points.slice(0,2).map(p=>surfacePoint(p,n,gap));
  if(e.type==='line')return {...base,a,b,power:e.intensity*.38};
  return {...base,a,b,dir:washDirection(a,b,e.points[2],n),reach:THREE.MathUtils.clamp(5+e.intensity*.85,6,13),power:e.intensity*.5};
}
function relight(){shine([...modelGroup.children,...sceneryGroup.children,...landGroup.children,...aroundGroup.children,ground],installed.map(lampOf));}
function rebuildEntries(){
  for(const e of installed)disposeEntry(e);
  for(const e of installed){e.visual=createVisual(e);e.warning=checkEntry(e).warning||'';}
  relight();refreshList();
}
function refreshList(){
  const sum={line:[0,0],indirect:[0,0],flood:[0,0]};
  const list=$('installList');list.replaceChildren();
  for(const e of installed){
    sum[e.type][0]++;sum[e.type][1]+=e.length||0;
    const btn=document.createElement('button');btn.type='button';btn.className='entry'+(selectedId===e.id?' selected':'');
    const dot=document.createElement('i');dot.className='tone';dot.style.background=e.color;
    const text=document.createElement('span');
    text.textContent=`${KIND_NAMES[e.type]} ${e.id}`;
    const size=document.createElement('em');size.textContent=(e.warning?'⚠ ':'')+(e.length!=null?e.length.toFixed(2)+' m':'1대');
    btn.setAttribute('aria-label',`${KIND_NAMES[e.type]} ${e.id} 고치기`);
    if(e.warning)btn.title=e.warning;
    btn.append(dot,text,size);
    btn.onclick=()=>{
      clearPending();selectedId=e.id;refreshList();$('panel').scrollTop=0;
      setStatus(e.warning||'이 조명을 바꿀 수 있어요. 바꾸면 화면에 바로 보입니다.',e.warning?'bad':'');
    };
    list.appendChild(btn);
  }
  if(!installed.length){const t=document.createElement('span');t.className='empty';t.textContent='아직 없습니다. 벽을 눌러 첫 조명을 달아 보세요.';list.appendChild(t);}
  $('lineTotal').textContent=sum.line[1].toFixed(2)+' m';$('lineCount').textContent=sum.line[0]+'개';
  $('indirectTotal').textContent=sum.indirect[1].toFixed(2)+' m';$('indirectCount').textContent=sum.indirect[0]+'개';
  $('floodCount').textContent=sum.flood[0]+'대';
  $('itemCount').textContent=String(installed.length);
  $('metrics').hidden=$('btnClear').hidden=!installed.length;
  refreshSelected();
}
const isRoof=e=>Math.abs(e.normal[1])>.75;
/** 고칠 때 쓰는 위치 값. 벽은 벽의 왼쪽 끝에서 잰 거리와 바닥에서 잰 높이, 지붕과 건물을 못 찾은 조명은 동 · 북 좌표. */
function positionOf(e){
  const p=e.points[0],record=recordOf(e.buildingId),w=record&&!isRoof(e)?nearestWall(record,p,e.normal):null;
  if(!w)return {u:p[0],v:-p[2],along:[1,0,0],up:[0,0,-1],names:['동쪽 (m)','북쪽 (m)']};
  const along=[(w.b[0]-w.a[0])/w.length,0,(w.b[1]-w.a[1])/w.length];
  return {u:(p[0]-w.a[0])*along[0]+(p[2]-w.a[1])*along[2],v:p[1]-w.y0,along,up:[0,1,0],names:['왼쪽 끝에서 (m)','바닥에서 (m)']};
}
function refreshSelected(){
  const e=installed.find(i=>i.id===selectedId);
  $('selected').hidden=!e;$('addView').hidden=!!e;drawSteps();
  for(const i of installed)i.visual?.label.classList.toggle('on',i===e);
  if(!e)return;
  $('selTitle').textContent=`${KIND_NAMES[e.type]} ${e.id} 고치기`;
  for(const b of document.querySelectorAll('[data-sel-color]'))b.classList.toggle('active',b.dataset.selColor===e.colorMode);
  $('selColorRow').hidden=e.colorMode!=='rgb';$('selColor').value=e.color;
  $('selIntensity').value=String(e.intensity);$('selIntensityVal').textContent=String(e.intensity);
  const cm=Math.round(e.offset*100);$('selOffset').value=String(cm);$('selOffsetVal').textContent=cm+' cm';
  const at=positionOf(e);
  $('selUName').textContent=at.names[0];$('selVName').textContent=at.names[1];
  $('selU').value=at.u.toFixed(2);$('selV').value=at.v.toFixed(2);
  for(const n of document.querySelectorAll('[data-only]'))n.hidden=(n.dataset.only==='flood')!==(e.type==='flood');
  if(e.type==='flood'){
    $('selElevation').value=String(e.elevation);$('selElevationVal').textContent=Math.round(e.elevation)+'°';
    $('selAngle').value=String(e.angle);$('selAngleVal').textContent=Math.round(e.angle)+'°';
    $('selPan').value=String(e.pan);$('selPanVal').textContent=Math.round(e.pan)+'°';
  }else $('selLength').value=e.length.toFixed(2);
}
function showBuilding(id){
  const b=recordOf(id);if(!b)return;
  const more=[];
  if(b.floors)more.push(`${b.floors}층`);
  if(Math.abs(b.base_y)>.005)more.push(`바닥 높이 ${b.base_y.toFixed(2)} m`);
  $('buildingInfo').hidden=false;$('btnNear').dataset.id=b.id;
  $('buildingName').textContent=(b.name||(site.old?'이름 없는 건물':`건물 ${b.id}`))+(more.length?' · '+more.join(' · '):'');
  $('buildingHeight').textContent=`높이 ${b.height.toFixed(1)} m · ${heightLabel(b.height_source)}`;
  $('buildingCaution').hidden=!b.caution;$('buildingCaution').textContent=b.caution?`⚠ 실제와 다른 곳: ${b.caution}`:'';
}

/** 조명이 건물을 뚫는지, 붙을 면이 있는지 본다. error 가 있으면 설치하지 않는다. */
function checkEntry(e){
  const record=recordOf(e.buildingId),n=entryNormal(e),roof=isRoof(e),own=roof?record:null;
  const gap=e.offset+(e.type==='flood'?.16:0),p=e.points.slice(0,2).map(q=>surfacePoint(q,array3(n),gap));
  const nameOf=b=>b===record?'이 건물':b.name?`옆 건물 ‘${b.name}’`:'겹친 옆 건물';
  if(e.type==='flood'){
    const hit=pointInside(buildingRecords,p[0],own);
    if(hit){const m=`투광기가 ${nameOf(hit)}을 뚫고 들어갑니다. 다른 곳을 눌러 주세요.`;return {error:m,warning:m};}
    return {};
  }
  const cut=penetration(buildingRecords,p[0],p[1],own);
  if(cut.length>TOLERANCE){
    const m=`여기로는 건물을 뚫고 지나갑니다 (${cut.length.toFixed(1)} m). 튀어나온 벽 앞에서 끝내 주세요.`;
    return {error:m,warning:m};
  }
  if(!record)return {warning:'이 조명이 붙은 건물을 지금 자료에서 찾지 못했습니다.'};
  const loose=roof?outsideRoof(record,e.points[0],e.points[1]):unsupportedOnWall(record,e.points[0],e.points[1],array3(n));
  if(loose<=TOLERANCE)return {loose:0};
  const m=`${loose.toFixed(2)} m 는 뒤에 ${roof?'지붕':'벽'}이 없습니다.`;
  return roof?{error:`지붕 밖으로 나갑니다. ${m}`,warning:m,loose}:{warning:m,loose};
}
function guidance(){
  const txt={line:['벽에서 조명이 시작될 곳을 누르세요.','같은 벽에서 조명이 끝날 곳을 누르세요.'],
    indirect:['벽에서 조명이 시작될 곳을 누르세요.','같은 벽에서 조명이 끝날 곳을 누르세요.','빛이 퍼져 나갈 쪽을 누르세요. 벽, 땅, 하늘 모두 됩니다.'],
    flood:['투광기를 달 곳을 누르세요. 한 번이면 달립니다.']};
  const far=!pending.length&&camera.position.distanceTo(controls.target)>FAR;
  setStatus(far?'조명을 달 건물을 누르세요. 가까이 다가갑니다.':txt[mode][pending.length]);drawSteps();if(far)$('steps').hidden=true;
}
function clearPending(){pending=[];resetGroup(markerGroup);hidePreview();guidance();}
const touch=matchMedia('(max-width:700px)');
function fold(on){$('panel').classList.toggle('folded',on);$('btnFold').textContent=on?'조명 · 색 바꾸기':'설정 접기';$('btnFold').setAttribute('aria-expanded',String(!on));}
/** 시작점 다음에 고른 자리를 벽에 맞춘다. 달 수 없으면 까닭을 준다. 누를 때와 미리보기가 같은 판정을 쓴다. */
function resolveEnd(hit){
  const start=pending[0],normal=start.normal,from=array3(start.point),n=normal3(normal);
  if(!hit.isBuilding)return {error:'건물 벽이나 지붕을 눌러 주세요.'};
  if(String(hit.buildingId)!==String(start.buildingId))return {error:'다른 건물입니다. 시작한 건물의 같은 벽에서 끝내 주세요.'};
  // Reject other faces and parallel facade planes; cross-corner lines would cut through a building.
  if(normal.dot(hit.normal)<.94||Math.abs(hit.point.clone().sub(start.point).dot(normal))>.4)return {error:'다른 벽면입니다. 시작한 벽과 같은 면에서 끝내 주세요.'};
  const edge=nearestWall(recordOf(start.buildingId),from);     // 지붕에서는 누른 자리에서 가장 가까운 변에 맞춘다
  const axis=edge&&[edge.b[0]-edge.a[0],0,edge.b[1]-edge.a[1]];
  const end={...hit,point:v3(snapStripEnd(from,array3(hit.point),n,currentSnap(),axis)),normal:normal.clone()},to=array3(end.point),length=distance(from,to);
  if(length<.2)return {error:'시작점과 너무 가깝습니다. 조금 더 떨어진 곳을 눌러 주세요.',near:true};
  return {hit:end,length,error:checkEntry({type:mode,points:[from,to],normal:n,offset:currentOffset(),buildingId:start.buildingId}).error};
}
// ---- 누르기 전에 보여 주는 미리보기 ----
const preview=new THREE.Group();scene.add(preview);
let hoverAt=null;
function hidePreview(){hoverAt=null;resetGroup(preview);$('hoverTip').hidden=true;}
function drawPreview(){
  const at=hoverAt;hoverAt=null;if(!at||!dataLoaded)return;
  resetGroup(preview);const tip=$('hoverTip');tip.hidden=true;
  if(selectedId!=null||pending.length>1||(pending.length&&mode==='flood'))return;
  const hit=pick(at);$('viewport').classList.toggle('aim',!!hit?.isBuilding);
  if(!hit?.isBuilding)return;
  const dot=p=>{const m=new THREE.Mesh(new THREE.SphereGeometry(.004*camera.position.distanceTo(p),12,8),new THREE.MeshBasicMaterial({color:0xffdd80,depthTest:false,toneMapped:false}));m.position.copy(p);preview.add(m);};
  if(!pending.length){dot(hit.point);return;}
  const end=resolveEnd(hit);if(end.near)return;
  if(end.hit){
    const n=pending[0].normal,a=offsetPoint(pending[0].point,n,currentOffset()),b=offsetPoint(end.hit.point,n,currentOffset());
    const bar=makeCylinder(a,b,Math.max(.05,.0018*camera.position.distanceTo(b)),end.error?0xff8a5c:0x7fe7a8);if(bar){bar.material.depthTest=false;preview.add(bar);}
    dot(end.hit.point);
  }
  tip.textContent=end.error?'여기는 안 돼요':end.length.toFixed(2)+' m';tip.className='hover-tip'+(end.error?' bad':'');
  const box=canvasHost.getBoundingClientRect();tip.style.left=(at.clientX-box.left)+'px';tip.style.top=(at.clientY-box.top)+'px';tip.hidden=false;
}
function handleSelection(hit){
  if(!dataLoaded){setStatus('건물을 아직 불러오는 중입니다. 잠시만 기다려 주세요.');return;}
  if(selectedId!=null){selectedId=null;refreshList();}             // 고치던 중에 벽을 누르면 새 조명을 단다
  const required=STEP_COUNT[mode];
  if(hit.buildingId!=null&&pending.length<2)showBuilding(hit.buildingId);
  if(pending.length<2&&!hit.isBuilding){setStatus(hit.isInner?'난간 안쪽 면입니다. 벽 바깥쪽이나 지붕을 눌러 주세요.':'건물 벽이나 지붕을 눌러 주세요.','bad');return;}
  if(mode!=='flood'&&pending.length===1){
    const end=resolveEnd(hit);
    if(end.error){setStatus(end.error,'bad');return;}              // 시작점은 남겨 두어 끝점만 다시 고르게 한다
    hit=end.hit;
  }
  hidePreview();
  if(pending.length<required-1){pending.push(hit);newMarker(hit.point,hit.normal);guidance();if(touch.matches)fold(true);return;}
  const all=[...pending,hit],pts=all.map(e=>array3(e.point)),first=all[0],normal=normal3(first.normal);
  const length=mode==='flood'?null:distance(pts[0],pts[1]);
  const entry={id:counter+1,type:mode,points:pts,normal,offset:currentOffset(),snap:currentSnap(),colorMode:toneMode,color:currentColor(),
    intensity:currentIntensity(),elevation:currentElevation(),angle:currentAngle(),pan:0,front:frontOf(recordOf(first.buildingId),pts[0],normal),length,buildingId:first.buildingId};
  const check=checkEntry(entry);
  if(check.error){setStatus(check.error,'bad');return;}
  counter++;installed.push(entry);selectedId=null;                // 설치한 조명을 고르지 않는다: 위의 설정은 다음 조명의 것이다
  clearPending();rebuildEntries();
  setStatus(entry.warning?`달았지만 확인이 필요해요. ${entry.warning}`:`${KIND_NAMES[mode]}${mode==='line'||mode==='indirect'?'을':'를'} 달았어요${length!=null?` (${length.toFixed(2)} m)`:''}. 이어서 또 달거나, 목록에서 눌러 고칠 수 있어요.`,entry.warning?'bad':'done');
}
function safeEntry(candidate){
  if(!candidate || !['line','indirect','flood'].includes(candidate.type))return null;
  const flood=candidate.type==='flood',counts={line:[2],indirect:[3],flood:[1,2]}[candidate.type];   // version 2 의 투광기는 점이 둘이다
  if(!Array.isArray(candidate.points)||!counts.includes(candidate.points.length))return null;
  if(!candidate.points.every(p=>Array.isArray(p)&&p.length===3&&p.every(v=>typeof v==='number'&&Number.isFinite(v)&&Math.abs(v)<50000)))return null;
  const vec=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)&&Math.hypot(...v)>.1;
  const number=(v,lo,hi,other)=>THREE.MathUtils.clamp(Number.isFinite(v)?v:other,lo,hi);
  const record=recordOf(candidate.buildingId),points=candidate.points.map(p=>p.slice());
  const normal=vec(candidate.normal)?candidate.normal.slice():inferNormal(record,points[0]);
  const offset=THREE.MathUtils.clamp(Number(candidate.offset)||.18,.08,.5);
  const colorMode=TONE_NAMES[candidate.colorMode]?candidate.colorMode:'rgb';                        // 예전 파일의 색은 그대로 둔다
  const entry={id:++counter,type:candidate.type,points,normal,offset,snap:!!candidate.snap,colorMode,
    color:TONES[colorMode]||(/^#[a-f0-9]{6}$/i.test(candidate.color)?candidate.color:'#64dfff'),
    intensity:Math.max(1,Math.min(10,Number(candidate.intensity)||7)),elevation:number(candidate.elevation,-25,88,40),
    angle:Math.max(15,Math.min(100,Number(candidate.angle)||45)),pan:number(candidate.pan,-180,180,0),
    front:vec(candidate.front)?candidate.front.slice():frontOf(record,points[0],normal),length:null,buildingId:candidate.buildingId??null};
  if(flood&&points.length===2){
    entry.pan=Number(panToward(entry.front,surfacePoint(points[0],normal,offset+.16),points[1]).toFixed(4));
    points.pop();
  }
  const moved=reattach(entry,candidate.anchors);
  if(!flood)entry.length=distance(points[0],points[1]);
  return {entry,moved};
}
/** 저장한 (건물, 벽, 벽 위 좌표) 로 다시 붙인다. 건물 모델이 그대로면 좌표를 건드리지 않는다. 돌려주는 값은 옮긴 거리 (m). */
function reattach(entry,anchors){
  const record=recordOf(entry.buildingId);
  if(!record||!Array.isArray(anchors))return 0;
  const fixed=entry.type==='flood'?1:2,to=[];
  for(let i=0;i<fixed;i++){
    const a=anchors[i],ok=a&&[a.u,a.wall_length,a.on==='roof'?a.d:a.v].every(Number.isFinite);
    const p=ok?anchorToWorld(record,a):null;if(!p)return 0;
    to.push(p);
  }
  const far=Math.max(...to.map((p,i)=>distance(p,entry.points[i])));
  if(far<=.002)return 0;
  const shift=[0,1,2].map(k=>to.reduce((s,p,i)=>s+p[k]-entry.points[i][k],0)/fixed);
  to.forEach((p,i)=>{entry.points[i]=array3(v3(p));});
  if(entry.type==='indirect')entry.points[2]=array3(v3(entry.points[2].map((v,k)=>v+shift[k])));
  if(!isRoof(entry)){
    const w=record.walls.find(e=>e.id===anchors[0].wall_id);
    entry.normal=[w.normal[0],0,w.normal[1]];
    entry.front=entry.normal.slice();
  }
  return far;
}
function planJSON(){
  return {version:3,project:'HANA LIGHT SIMULATOR',site:{id:site?.id||null,name:site?.name||null},dataSource:window.__hanaDataSource||'unknown',
    savedAt:new Date().toISOString(),measurements:'3D model approximation; verify on site',
    entries:installed.map(({visual,warning,...e})=>{
      const record=recordOf(e.buildingId);
      return {...e,anchors:record?e.points.slice(0,e.type==='flood'?1:2).map(p=>anchorOf(record,p,e.normal)):null};
    })};
}
for(const btn of document.querySelectorAll('[data-tool]'))btn.onclick=()=>{
  mode=btn.dataset.tool;
  selectedId=null;refreshList();
  for(const el of document.querySelectorAll('[data-tool]')){el.classList.toggle('active',el===btn);el.setAttribute('aria-pressed',String(el===btn));}
  showSettings();clearPending();
};
/** 고른 조명에 쓰는 설정만 보인다 */
function showSettings(){for(const n of document.querySelectorAll('[data-for]'))n.hidden=(n.dataset.for==='flood')!==(mode==='flood');}
// ---- 다음 설치의 설정 ----
function setTone(mode){
  toneMode=mode;$('colorRow').hidden=mode!=='rgb';
  for(const b of document.querySelectorAll('[data-color]'))b.classList.toggle('active',b.dataset.color===mode);
}
for(const b of document.querySelectorAll('[data-color]'))b.onclick=()=>setTone(b.dataset.color);
for(const [id,unit] of [['intensity',''],['angle','°'],['elevation','°'],['surfaceOffset',' cm']])$(id).oninput=()=>{$(id+'Val').textContent=$(id).value+unit;};
// ---- 선택한 조명의 설정 ----
/** 고친 뒤 검사에 걸리면 되돌린다 */
function editSelected(change){
  const e=installed.find(item=>item.id===selectedId);if(!e)return;
  const before={...e,points:e.points.map(p=>p.slice())},was=checkEntry(e);
  change(e);
  const now=checkEntry(e),error=now.error&&!was.error?now.error
    :(now.loose||0)>(was.loose||0)+TOLERANCE?`벽을 벗어납니다. ${now.warning}`:e.type==='flood'&&!isRoof(e)&&offWall(e)?'벽을 벗어납니다.':'';
  if(error){Object.assign(e,before);refreshSelected();setStatus('그렇게는 바꿀 수 없어요. '+error,'bad');return;}
  rebuildEntries();setStatus(e.warning||`바꿨어요.${e.length!=null?` 길이 ${e.length.toFixed(2)} m`:''}`,e.warning?'bad':'done');
}
function offWall(e){
  const record=recordOf(e.buildingId);if(!record)return false;
  const p=e.points[0],w=nearestWall(record,p,e.normal),a=w&&anchorOf(record,p,e.normal);
  return !w||a.u<-.02||a.u>w.length+.02||a.v<-.02||a.v>w.y1-w.y0+.02;
}
for(const b of document.querySelectorAll('[data-sel-color]'))b.onclick=()=>editSelected(e=>{e.colorMode=b.dataset.selColor;e.color=TONES[e.colorMode]||e.color;});
$('selColor').oninput=()=>editSelected(e=>{if(e.colorMode==='rgb')e.color=$('selColor').value;});
for(const [id,key,k] of [['selIntensity','intensity',1],['selAngle','angle',1],['selElevation','elevation',1],['selPan','pan',1],['selOffset','offset',.01]])
  $(id).oninput=()=>editSelected(e=>{e[key]=Number((Number($(id).value)*k).toFixed(4));});
function moveSelected(id,key,axis){
  const value=parseFloat($(id).value);
  if(!Number.isFinite(value)){refreshSelected();return;}
  editSelected(e=>{const at=positionOf(e),d=value-at[key];e.points=e.points.map(p=>array3(v3(p.map((c,i)=>c+at[axis][i]*d))));});
}
$('selU').onchange=()=>moveSelected('selU','u','along');
$('selV').onchange=()=>moveSelected('selV','v','up');
$('selLength').onchange=()=>{
  const value=parseFloat($('selLength').value);
  if(!(value>=.2)){refreshSelected();setStatus('길이는 0.2 m보다 길어야 해요.','bad');return;}
  editSelected(e=>{const [a,b]=e.points,k=value/distance(a,b);e.points[1]=array3(v3(a.map((c,i)=>c+(b[i]-c)*k)));e.length=distance(a,e.points[1]);});
};
$('btnUndo').onclick=()=>{if(pending.length){pending.pop();resetGroup(markerGroup);for(const p of pending)newMarker(p.point,p.normal);guidance();return;}const e=installed.pop();if(!e){setStatus('되돌릴 것이 없어요.');return;}disposeEntry(e);selectedId=null;rebuildEntries();setStatus('마지막에 단 조명을 뺐어요.','done');};
$('btnDelete').onclick=()=>{const i=installed.findIndex(e=>e.id===selectedId);if(i<0)return;const [e]=installed.splice(i,1);disposeEntry(e);selectedId=null;rebuildEntries();setStatus('조명을 지웠어요.','done');};
$('btnClear').onclick=()=>{if(!installed.length&&!pending.length)return;if(!confirm(`단 조명 ${installed.length}개를 모두 지울까요? 되돌릴 수 없습니다.`))return;for(const e of installed)disposeEntry(e);installed=[];selectedId=null;clearPending();rebuildEntries();};
$('btnExport').onclick=()=>{
  const payload=planJSON();
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));a.download='hana-light-plan.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  setStatus('작업 파일을 내려받았어요. 불러오기로 다시 열 수 있어요.','done');
};
$('btnImport').onclick=()=>$('fileImport').click();
$('fileImport').onchange=async e=>{const file=e.target.files?.[0];if(!file)return;
  try{const json=JSON.parse(await file.text());if(!Array.isArray(json.entries))throw new Error('entries 형식이 아닙니다.');
    if(json.entries.length>1000)throw new Error('조명은 최대 1,000개까지 불러옵니다.');
    const parsed=json.entries.map(safeEntry);if(parsed.some(x=>!x))throw new Error('일부 조명 데이터의 형식이 잘못되었습니다.');
    for(const a of installed)disposeEntry(a);installed=parsed.map(x=>x.entry);selectedId=null;clearPending();rebuildEntries();
    const moved=parsed.filter(x=>x.moved),warned=installed.filter(x=>x.warning).length,notes=[];
    if(json.site?.id&&json.site.id!==site.id)notes.push(`다른 건물 자료 (${json.site.name||json.site.id}) 에서 저장한 파일입니다.`);
    if(moved.length)notes.push(`건물 모델이 바뀌어 ${moved.length}개를 벽에 다시 붙였습니다 (가장 많이 옮긴 거리 ${Math.max(...moved.map(x=>x.moved)).toFixed(2)} m).`);
    if(warned)notes.push(`⚠ 표시 ${warned}개는 건물을 뚫거나 붙을 면이 없습니다. 목록에서 확인해 주세요.`);
    setStatus([`조명 ${parsed.length}개를 불러왔어요.`,...notes].join(' '),warned?'bad':'done');
  }catch(err){setStatus('이 파일은 열 수 없어요. '+err.message,'bad');}finally{e.target.value='';}
};
/** 땅의 색. 밤에는 도시의 옅은 빛을 흉내 내 사진을 밝힌다 (그대로 두면 길과 주차장이 까맣게 묻힌다) */
function paintPlain(){
  paintAround(aroundGroup.children,night);
  if(!land){ground.material.color.set(night?0x66707c:0x203c34);return;}
  const k=night?3.2:1;ground.material.color.copy(land.tone).multiplyScalar(k);for(const m of land.meshes)m.material.color.setScalar(k);
}
function setNight(value){
  night=value;setNightLight(value);scene.background=value?SKY.night:SKY.day;scene.fog.color.set(value?0x101d33:0xc9e3f3);
  paintPlain();ambient.color.set(value?0x8fa9d8:0xa4cfff);ambient.groundColor.set(value?0x1a1c22:0x203444);
  ambient.intensity=value?.32:2.6;sun.color.set(value?0xa9c0ff:0xffedd3);sun.intensity=value?.12:2.3;renderer.toneMappingExposure=value?1.3:1.15;
  $('btnDay').classList.toggle('active',!value);$('btnNight').classList.toggle('active',value);
}
function download(blob,name,kind){
  const d=new Date(),two=v=>String(v).padStart(2,'0'),a=document.createElement('a');
  a.href=URL.createObjectURL(blob);a.download=`${name.replace(/[\\/:*?"<>|]+/g,' ').trim()}-${kind}-${d.getFullYear()}${two(d.getMonth()+1)}${two(d.getDate())}-${two(d.getHours())}${two(d.getMinutes())}.png`;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
// ---- 밤 그림 저장: 지금 보는 쪽을 밤으로 다시 그려 한 장으로 내려받는다 ----
async function savePicture(){
  if(!dataLoaded)return;
  const wasNight=night,btn=$('btnPicture');btn.disabled=true;hidePreview();
  const aspect=THREE.MathUtils.clamp(camera.aspect,1,2.4),w=touch.matches?1920:2560,h=Math.round(w/aspect/2)*2,ratio=renderer.getPixelRatio(),out=document.createElement('canvas');out.width=w;out.height=h;
  try{
    setNight(true);markerGroup.visible=false;renderer.setPixelRatio(1);renderer.setSize(w,h,false);camera.aspect=aspect;camera.updateProjectionMatrix();
    renderer.render(scene,camera);const g=out.getContext('2d');g.drawImage(renderer.domElement,0,0,w,h);
    const k=w/1920,pad=26*k,bar=92*k,font=(size,weight)=>`${weight} ${size*k}px Pretendard,'Apple SD Gothic Neo','Noto Sans KR',system-ui,sans-serif`;
    g.fillStyle='#07121ccc';g.fillRect(0,h-bar,w,bar);g.textBaseline='middle';g.fillStyle='#eef5fa';g.font=font(30,700);g.fillText(site.name,pad,h-bar*.64,w*.5);
    g.font=font(19,400);g.fillStyle='#b3c5d2';g.fillText(site.attribution||'',pad,h-bar*.25,w*.6);
    g.textAlign='right';g.fillStyle='#ffd08a';g.font=font(28,700);g.fillText(site.real?'추정 모델':'가상 건물',w-pad,h-bar*.64);
    g.font=font(19,400);g.fillText(`건물 크기와 빛은 실제와 다를 수 있습니다${site.internal?' · 내부 전용':''}`,w-pad,h-bar*.25);
  }finally{
    markerGroup.visible=true;renderer.setPixelRatio(ratio);resize();setNight(wasNight);renderer.render(scene,camera);btn.disabled=false;
  }
  const blob=await new Promise(ok=>out.toBlob(ok,'image/png'));
  if(!blob){setStatus('그림을 만들지 못했어요. 다른 창을 닫고 다시 눌러 주세요.','bad');return;}
  download(blob,site.name,'밤');
  setStatus(`밤 그림을 내려받았어요 (${w} × ${h}).`,'done');
}
$('btnPicture').onclick=()=>savePicture().catch(err=>{console.error(err);setStatus('그림을 만들지 못했어요. 다시 눌러 주세요.','bad');});
// ---- 고품질 저장: 지금 시점과 조명을 서버로 보내 따로 그린 그림을 받는다. 그리는 동안 계속 쓸 수 있다 ----
function pictureSite(){try{return siteURL().pathname.match(/\/sites\/((?:auto\/)?[\w-]+)\/site\.json$/)?.[1]||null;}catch{return null;}}
async function saveFine(){
  if(!dataLoaded)return;
  const btn=$('btnFine'),face=btn.innerHTML,H={'X-Light-App':'1'},sorry=text=>setStatus(`${text||'고품질 그림을 그리지 못했습니다.'} ‘밤 그림 저장’은 그대로 쓸 수 있어요.`,'bad');
  const body={site:pictureSite(),plan:planJSON(),view:{position:camera.position.toArray(),target:controls.target.toArray(),fov:camera.fov},
    aspect:THREE.MathUtils.clamp(camera.aspect,1,2.4),width:touch.matches?1920:2560,around:aroundGroup.visible},name=site.name;
  btn.disabled=true;btn.textContent='고품질 그림을 부탁하는 중…';setStatus('고품질 그림을 그리고 있어요. 다 되면 저절로 내려받습니다. 그동안 계속 쓰셔도 됩니다.');
  try{
    const r=await fetch('./api/picture',{method:'POST',headers:{...H,'Content-Type':'application/json'},body:JSON.stringify(body)});let s=await r.json();
    if(!r.ok){sorry(s.text);return;}
    for(let miss=0;s.state==='waiting'||s.state==='working';){
      btn.textContent=(s.state==='waiting'&&s.ahead?`앞에 ${s.ahead}장 · 기다리는 중…`:s.text.replace(/\.$/,'')+'…')+` ${Math.round(s.seconds)}초`;
      await new Promise(ok=>setTimeout(ok,1000));
      try{const q=await fetch(`./api/picture/${s.id}`,{cache:'no-store',headers:H});if(q.status===404){s={state:'failed'};break;}if(!q.ok)throw 0;s=await q.json();miss=0;}catch{if(++miss>20){s={state:'failed',text:'서버와 연결이 끊겼습니다.'};}}
    }
    if(s.state!=='ready'){sorry(s.text);return;}
    const q=await fetch(`./api/picture/${s.id}.png`,{cache:'no-store'});if(!q.ok)throw new Error(`HTTP ${q.status}`);
    download(await q.blob(),name,'밤-고품질');setStatus('고품질 밤 그림을 내려받았어요.','done');
  }finally{btn.innerHTML=face;btn.disabled=false;}
}
$('btnFine').onclick=()=>saveFine().catch(err=>{console.error(err);setStatus('고품질 그림을 받지 못했어요. ‘밤 그림 저장’은 그대로 쓸 수 있어요.','bad');});
$('btnDay').onclick=()=>setNight(false);$('btnNight').onclick=()=>setNight(true);
$('btnHome').onclick=goHome;
$('btnAround').onclick=()=>{aroundGroup.visible=!aroundGroup.visible;$('btnAround').setAttribute('aria-pressed',aroundGroup.visible);$('btnAround').classList.toggle('active',aroundGroup.visible);};
$('btnCancel').onclick=clearPending;
$('btnBack').onclick=()=>{selectedId=null;refreshList();guidance();};
$('btnFold').onclick=()=>fold(!$('panel').classList.contains('folded'));
$('btnNear').onclick=()=>{const b=recordOf($('btnNear').dataset.id);if(b)flyTo(b);};
/** 지금 보는 쪽에서 건물 앞으로 0.6초 동안 다가간다 */
let flight=null;
/** 언덕 속으로 들어가지 않게 카메라를 땅 위로 올린다 */
function stayAbove(){
  const p=camera.position,b=land.box;if(p.x<b[0]||p.x>b[2]||p.z<b[1]||p.z>b[3])return;
  const low=land.height(p.x,p.z)+1.6;if(p.y<low){p.y=low;camera.lookAt(controls.target);}
}
function flyTo(b){
  const [x0,z0,x1,z1]=[0,1].flatMap(k=>[Math.min(...b.outline.map(p=>p[k]))]).concat([0,1].map(k=>Math.max(...b.outline.map(p=>p[k]))));
  const c=new THREE.Vector3((x0+x1)/2,b.base_y+b.height*.5,(z0+z1)/2),d=camera.position.clone().sub(controls.target);d.y=0;d.normalize();
  const to=c.clone().addScaledVector(d,Math.min(FAR*.85,Math.max(b.height,Math.hypot(x1-x0,z1-z0))*1.35/Math.min(1,camera.aspect)+12));to.y+=b.height*.25+4;
  flight={t0:performance.now(),p:camera.position.clone(),q:controls.target.clone(),to,c};if(touch.matches)fold(true);
}
function fly(){
  const k=matchMedia('(prefers-reduced-motion:reduce)').matches?1:Math.min(1,(performance.now()-flight.t0)/600),e=1-(1-k)**3;
  camera.position.lerpVectors(flight.p,flight.to,e);controls.target.lerpVectors(flight.q,flight.c,e);
  if(k===1){flight=null;guidance();}
}
function goHome(){flight=null;fold(touch.matches);camera.position.set(...home.position);controls.target.set(...home.target);controls.update();if(dataLoaded&&!pending.length&&selectedId==null)guidance();}
window.addEventListener('keydown',e=>{if($('finder').open)return;if(e.key==='Escape'){if(selectedId!=null){selectedId=null;refreshList();}clearPending();}else if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();$('btnUndo').click();}});
let pointerDown=null;
renderer.domElement.addEventListener('pointerdown',e=>{flight=null;if(e.button!==0)return;pointerDown={x:e.clientX,y:e.clientY,time:Date.now()};});
renderer.domElement.addEventListener('pointerup',e=>{
  if(!pointerDown)return;
  const moved=Math.hypot(e.clientX-pointerDown.x,e.clientY-pointerDown.y);
  pointerDown=null;if(moved>7)return;
  const aimClick=mode==='indirect'&&pending.length===2;
  const hit=pick(e,aimClick);
  if(hit?.isBuilding&&dataLoaded&&!pending.length&&selectedId==null&&camera.position.distanceTo(hit.point)>FAR){showBuilding(hit.buildingId);flyTo(recordOf(hit.buildingId));return;}
  if(hit)handleSelection(hit);
});
renderer.domElement.addEventListener('pointermove',e=>{if(e.pointerType!=='touch'&&!e.buttons)hoverAt=e;});
renderer.domElement.addEventListener('pointerleave',hidePreview);
renderer.domElement.addEventListener('pointercancel',()=>{pointerDown=null;});
function resize(){const r=canvasHost.getBoundingClientRect();const w=Math.max(1,r.width),h=Math.max(1,r.height);camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h,false);}
window.addEventListener('resize',resize);
resize();
function loop(){requestAnimationFrame(loop);if(flight)fly();controls.update();if(land)stayAbove();if(hoverAt)drawPreview();
  const rect=canvasHost.getBoundingClientRect();
  for(const e of installed){if(!e.visual)continue;tempV.copy(e.visual.at).project(camera);
    const visible=tempV.z<1&&Math.abs(tempV.x)<1.15&&Math.abs(tempV.y)<1.15;
    e.visual.label.style.display=visible?'block':'none';
    if(visible){e.visual.label.style.left=((tempV.x*.5+.5)*rect.width)+'px';e.visual.label.style.top=((-tempV.y*.5+.5)*rect.height)+'px';}
  }
  renderer.render(scene,camera);
}
loop();
// ---- 단지 찾기 ----
let complexes=null,everywhere=[],choices=[],choice=0;
const SHOW=30;
function openComplex(c){
  if(!c.site){if(canMake)makeComplex(c);else finderNote(`‘${c.name}’은(는) 찾았지만 아직 3D 모델이 없습니다.`,true);return;}
  if(installed.length&&!confirm(`단 조명 ${installed.length}개는 저장하지 않으면 사라집니다. 다른 단지를 열까요?`))return;
  const u=new URL(location.href),path=new URL(c.site);u.hash='';u.search='';u.searchParams.set('site',path.pathname);location.href=u.href;
}
// ---- 없는 단지 만들기: 서버가 자료를 받아 만들고, 화면은 단계를 보여 준다 ----
let canMake=false,making=null;
async function checkMaker(){try{const r=await fetch('./api/health',{cache:'no-store'});canMake=r.ok&&(await r.json()).collect===true;}catch{canMake=false;}}
const MAKING={'단지 정보':'동 수와 주소를 확인합니다','위치':'지도에서 자리를 찾습니다','건물 윤곽':'동마다 건물 모양을 받습니다','층수':'건축물대장에서 층수를 확인합니다','모델':'건물을 세웁니다','땅':'항공 사진과 땅 높이를 받습니다','저장':'저장합니다'};
function drawMaking(c,s){
  const failed=s.state==='failed',at=failed?(s.steps||[]).indexOf(s.stage):s.step??0;
  $('finderForm').hidden=true;$('making').hidden=false;$('btnRetry').hidden=!failed;
  $('makingTitle').textContent=failed?`‘${c.name}’ 모델을 만들지 못했습니다`:`‘${c.name}’ 모델을 만드는 중입니다`;
  $('makingInfo').textContent=failed?`‘${s.stage}’ 단계에서 멈췄습니다. ${s.reason}`:s.state==='waiting'?'앞의 단지를 만들고 있어 잠시 기다립니다.':'보통 20초 안에 끝나고, 끝나면 바로 열립니다.';
  $('makingInfo').classList.toggle('none',failed);
  $('makingSteps').replaceChildren(...(s.steps||[]).map((name,i)=>{const li=document.createElement('li'),b=document.createElement('b'),t=document.createElement('span');
    b.textContent=name;t.textContent=MAKING[name]||'';li.className=i<at?'past':i===at?(failed?'bad':'now'):'';li.append(b,t);return li;}));
}
async function makeComplex(c){
  const mine=making={};let s={state:'waiting',step:0,steps:Object.keys(MAKING)};drawMaking(c,s);$('btnRetry').onclick=()=>makeComplex(c);
  const fail=reason=>drawMaking(c,{state:'failed',stage:s.steps?.[s.step]||'단지 정보',steps:Object.keys(MAKING),reason});
  try{
    let r=await fetch(`./api/complex/${encodeURIComponent(c.id)}`,{method:'POST',headers:{'X-Light-App':'1'}}),miss=0;
    for(;;){
      const now=await r.json();if(making!==mine)return;
      s={steps:Object.keys(MAKING),...now};
      if(s.state==='ready'){openComplex({...c,site:new URL(`./sites/auto/${s.site}`,location.href).href});return;}
      if(s.state==='failed'){drawMaking(c,s);return;}
      if(s.state==='none'){fail('서버가 이 단지를 모릅니다.');return;}
      drawMaking(c,s);await new Promise(ok=>setTimeout(ok,500));if(making!==mine)return;
      for(;;){try{r=await fetch(`./api/complex/${encodeURIComponent(c.id)}`,{cache:'no-store'});miss=0;break;}catch(err){if(++miss>10)throw err;await new Promise(ok=>setTimeout(ok,1000));}}
    }
  }catch(err){console.warn(err);if(making===mine)fail('서버와 연결이 끊겼습니다.');}
}
// ---- 외벽 사진: 상자 모델을 먼저 쓰고, 준비되면 단 조명은 그대로 둔 채 겉모습만 바꾼다 ----
const facade=$('facade');
function facadeNote(text,done=false){facade.hidden=!text;facade.textContent=text;facade.classList.toggle('done',done);}
async function watchFacade(url){
  const m=url.pathname.match(/\/sites\/auto\/([A-Z]\d+)\/site\.json$/);if(!m||site.buildings.some(b=>b.mesh))return;
  await checkMaker();if(!canMake)return;
  for(let miss=0;miss<20;){
    let s=null;try{s=(await (await fetch(`./api/complex/${m[1]}`,{cache:'no-store',headers:{'X-Light-App':'1'}})).json()).photo;}catch{miss++;}
    if(s?.state==='ready'){
      facadeNote('실제 외벽 사진을 불러오는 중입니다.');
      const next=readSite(await (await fetch(url,{cache:'no-store'})).json()),old=[...modelGroup.children];
      const failed=await loadModels({buildings:next.buildings,scenery:[]},url,()=>{});
      if(failed.length){for(const g of modelGroup.children.filter(g=>!old.includes(g))){modelGroup.remove(g);disposeObject(g);}facadeNote('외벽 사진을 불러오지 못했습니다. 새로고침해 주세요.');return;}
      for(const g of old){modelGroup.remove(g);g.userData.night?.free();disposeObject(g);}
      facadeNote(s.text,true);setTimeout(()=>facadeNote(''),6000);return;
    }
    if(!s||s.state==='none'||s.state==='failed'){facadeNote(s?.text||'');if(s)setTimeout(()=>facadeNote(''),8000);return;}
    facadeNote(s.text);await new Promise(ok=>setTimeout(ok,1500));
  }
}
// ---- 단지 둘레의 3D: 건물을 먼저 열어 주고 뒤이어 불러온다. 서버가 만들고 있으면 기다렸다가 넣는다 ----
async function showAround(list,url){
  if(!list.length)return false;
  const b=site.buildings.map(e=>e.bounds),box=[0,1].map(k=>Math.min(...b.map(e=>e[k]))).concat([2,3].map(k=>Math.max(...b.map(e=>e[k]))));
  const got=await loadAround(list,url,box,Math.min(...site.buildings.map(e=>e.base_y)),touch.matches?2048:0);if(!got.length)return false;
  aroundGroup.add(...got);paintPlain();relight();$('btnAround').hidden=false;window.__hanaAround=got.map(g=>g.name);return true;
}
async function watchAround(url){
  try{
    if(site.around.length){
      facadeNote('둘레의 길과 건물을 불러오는 중입니다.');const ok=await showAround(site.around,url);
      facadeNote(ok?'':'둘레의 3D를 읽지 못했습니다. 새로고침하면 다시 불러옵니다.');if(!ok)setTimeout(()=>facadeNote(''),8000);return;
    }
    const m=url.pathname.match(/\/sites\/auto\/([A-Z]\d+)\/site\.json$/);if(!m)return;await checkMaker();if(!canMake)return;
    for(let miss=0;miss<20;){
      let s=null;try{s=await (await fetch(`./api/complex/${m[1]}`,{cache:'no-store',headers:{'X-Light-App':'1'}})).json();}catch{miss++;await new Promise(ok=>setTimeout(ok,1500));continue;}
      const a=s.around;
      if(a?.state==='ready'){await showAround(readSite(await (await fetch(url,{cache:'no-store'})).json()).around,url);facadeNote(a.text,true);setTimeout(()=>facadeNote(''),6000);return;}
      if(!a||a.state==='none'||a.state==='failed'){if(a?.text){facadeNote(a.text);setTimeout(()=>facadeNote(''),8000);}return;}
      facadeNote(a.text);await new Promise(ok=>setTimeout(ok,2500));
    }
  }catch(err){console.warn(err);facadeNote('');}
}
function stopMaking(){making=null;$('making').hidden=true;$('finderForm').hidden=false;}
$('btnOther').onclick=()=>{stopMaking();$('finderInput').focus();$('finderInput').select();};
function finderNote(text,none=false){$('finderInfo').textContent=text;$('finderInfo').classList.toggle('none',none);}
function drawChoices(){
  const text=$('finderInput').value.trim(),found=text?findComplexes([...complexes,...everywhere],text):[],list=$('finderList');
  choices=found.length?found.slice(0,SHOW):complexes;choice=0;
  finderNote(!complexes.length?'열 수 있는 단지가 없습니다. 단지 목록을 확인해 주세요.':!text?'지금 열 수 있는 단지':found.length>SHOW?`${found.length.toLocaleString()}곳 가운데 ${SHOW}곳입니다. 동네 이름을 함께 넣어 보세요.`:found.length?`찾은 단지 ${found.length}곳`:`‘${text}’을(를) 찾지 못했습니다. 지금은 아래 단지를 열 수 있습니다.`,!!text&&!found.length);
  list.replaceChildren(...choices.map((c,i)=>{
    const li=document.createElement('li'),name=document.createElement('b'),where=document.createElement('span'),size=document.createElement('em');
    li.id=`choice${i}`;li.setAttribute('role','option');li.dataset.id=c.id;name.textContent=c.name;if(!c.site)li.className='later';
    where.textContent=[c.address,c.site?c.note:canMake?'고르면 지금 만듭니다':'아직 3D 모델 없음'].filter(Boolean).join(' · ');size.textContent=c.dongs!=null?`${c.dongs.toLocaleString()}개 동`:'동 수 모름';
    li.append(name,size,where);li.onclick=()=>openComplex(c);return li;
  }));
  markChoice(text&&found.length?0:-1);
}
function markChoice(i){
  choice=i;[...$('finderList').children].forEach((li,k)=>li.setAttribute('aria-selected',String(k===i)));
  if(i>=0){$('finderInput').setAttribute('aria-activedescendant',`choice${i}`);$('finderList').children[i].scrollIntoView({block:'nearest'});}else $('finderInput').removeAttribute('aria-activedescendant');
}
async function openFinder(){
  stopMaking();const box=$('finder');$('btnFinderClose').hidden=!dataLoaded;if(!box.open)box.showModal();$('finderInput').focus();
  if(complexes){drawChoices();return;}
  $('finderInfo').textContent='단지 목록을 불러오는 중입니다.';
  try{await checkMaker();complexes=await loadCatalogs(['./sites/catalog.json','./sites/auto/catalog.json','./data/catalog.json']);
    // 단지 단위로 연다. 온전한 단지가 하나라도 있으면 연습용 · 지역 지도 · 한 동짜리 시험판은 후보에 넣지 않는다
    const whole=complexes.filter(c=>!c.partial);if(whole.length)complexes=whole;drawChoices();}
  catch(err){console.error(err);finderNote(err.message,true);return;}
  // 전국 이름은 뒤이어 읽는다. 못 읽어도 준비된 단지는 열 수 있다
  try{everywhere=await loadIndex('./sites/index.json',complexes);if(everywhere.length&&$('finderInput').value.trim())drawChoices();}catch(err){console.warn(err);}
}
$('finderInput').oninput=()=>{if(complexes)drawChoices();};
$('finderInput').onkeydown=e=>{
  if(e.isComposing||!choices.length||!['ArrowDown','ArrowUp'].includes(e.key))return;
  e.preventDefault();markChoice((choice+(e.key==='ArrowDown'?1:-1)+choices.length+(choice<0&&e.key==='ArrowUp'?1:0))%choices.length);
};
$('finderForm').onsubmit=e=>{e.preventDefault();if(choices[choice])openComplex(choices[choice]);};
$('finder').addEventListener('cancel',e=>{if(!dataLoaded)e.preventDefault();});       // 연 단지가 없으면 닫지 않는다
$('btnFinderClose').onclick=()=>$('finder').close();
$('btnFind').onclick=openFinder;
/** 주소의 ?site=경로 로 건물 자료를 연다. 같은 서버의 파일만 읽는다. 없으면 단지 찾기부터 보인다. */
function siteURL(){
  const url=new URL(new URLSearchParams(location.search).get('site'),location.href);
  if(url.origin!==location.origin)throw new Error('건물 자료는 같은 서버에 있는 파일만 열 수 있습니다.');
  return url;
}
/** 만든 결과를 오래 두지 않는 서버에서 주소만 남은 단지는 다시 만든다. */
async function remake(url){
  const m=url.pathname.match(/\/sites\/auto\/([A-Z]\d+)\/site\.json$/);if(!m)return false;await checkMaker();if(!canMake)return false;
  banner('');$('coach').hidden=true;await openFinder();makeComplex({id:m[1],name:everywhere.find(c=>c.id===m[1])?.name||'이 단지'});return true;
}
async function init(){
  setNight(true);setTone(toneMode);showSettings();refreshList();if(touch.matches)fold(true);
  if(!new URLSearchParams(location.search).get('site')){banner('');$('coach').hidden=true;openFinder();return;}
  try{
    const url=siteURL(),response=await fetch(url,{cache:'no-store'});
    if(response.status===404&&await remake(url))return;
    if(!response.ok)throw new Error(`HTTP ${response.status}`);
    site=readSite(await response.json());
    if(!site.old){
      ground.position.y=site.ground_y;
      const b=site.buildings.map(e=>e.bounds),x0=Math.min(...b.map(e=>e[0])),z0=Math.min(...b.map(e=>e[1])),x1=Math.max(...b.map(e=>e[2])),z1=Math.max(...b.map(e=>e[3]));
      const cx=(x0+x1)/2,cz=(z0+z1)/2,r=Math.max(40,Math.hypot(x1-x0,z1-z0)/2),y=site.buildings.reduce((s,e)=>s+e.base_y+e.height/2,0)/site.buildings.length;
      home={position:[cx+r*.95,y+r*1.05,cz+r*1.35],target:[cx+r*.2,y-r*.1,cz]};goHome();
    }
    dress(ground);ground.userData.night.floorY=ground.position.y;makeBuildings(site);makeRoads(site);
    window.__hanaDataSource=site.source;
    if(site.attribution)$('attribution').textContent=site.attribution;
    const landing=site.ground?loadLand(site.ground,url,buildingRecords).catch(err=>{console.warn(err);return null;}):null;
    const failed=await loadModels(site,url,(i,n)=>banner(`건물 모델을 불러오는 중… ${i}/${n}`));
    if(landing){
      banner('땅 사진을 불러오는 중…');land=await landing;
      if(land){for(const m of land.meshes){dress(m);m.userData.night.floorY=land.top;landGroup.add(m);}for(const name of site.ground.hides||[]){const o=sceneryGroup.getObjectByName(name);if(o)o.visible=false;}paintPlain();relight();}
      else{site.terrain_note='';site.notes=[...site.notes,'땅 사진을 읽지 못해 평평한 바닥으로 보임'];}
    }
    dataLoaded=true;$('btnFine').hidden=!(pictureSite()&&response.headers.get('X-Light-Picture')==='1');watchFacade(url).finally(()=>watchAround(url));
    const notes=[site.name,`${site.label} ${countDongs(site).toLocaleString()}동`,heightSummary(site),site.terrain_note];
    if(!site.real)notes.push(site.old?'실제 대구 데이터가 아닙니다. 먼저 OSM 수집 스크립트를 실행하세요':'실제 건물이 아닙니다');
    if(site.kind==='estimated')notes.push('추정 모델');
    if(site.internal)notes.push('내부 전용');
    notes.push(...(site.notes||[]));
    if(failed.length)notes.push(`모델 ${failed.length}개를 읽지 못해 간단한 모양으로 대신 그림`);
    banner(notes.filter(Boolean).join(' · '),failed.length?'error':site.real&&!site.notes?.length?'':'demo');
    guidance();
  }catch(err){banner('도시 데이터 로딩 실패: '+err.message+' · 건물 자료 파일을 확인하세요','error');setStatus('건물 자료를 열지 못했어요. 위의 ‘단지 찾기’에서 다시 골라 주세요.','bad');console.error(err);}
}
init();
