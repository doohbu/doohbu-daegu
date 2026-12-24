// 건물 GLB 읽기 (glTF 2.0 의 일부: 삼각형 메시 · PBR 재질 · 그림). 확장은 쓰지 않는다.
// 같은 그림과 재질은 파일이 달라도 한 번만 만든다 — 한 단지의 동들이 같은 외벽 그림을 나눠 쓰기 때문이다.
import * as THREE from 'three';
const SIZE={SCALAR:1,VEC2:2,VEC3:3,VEC4:4};
const ARRAY={5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array};
const pictures=new Map(),materials=new Map();

function picture(key,load,srgb,sampler,most=0){
  const id=`${key}|${srgb}|${sampler?.wrapS}|${sampler?.wrapT}`;
  if(!pictures.has(id))pictures.set(id,load().then(async blob=>{
    const how={colorSpaceConversion:'none',premultiplyAlpha:'none'},b=await createImageBitmap(blob,how);if(!most||b.width<=most)return b;
    const small=await createImageBitmap(b,{...how,resizeWidth:most,resizeHeight:Math.round(b.height*most/b.width),resizeQuality:'medium'});b.close();return small;
  }).then(bitmap=>{
    const t=new THREE.Texture(bitmap),wrap={33071:THREE.ClampToEdgeWrapping,33648:THREE.MirroredRepeatWrapping};
    t.flipY=false;t.wrapS=wrap[sampler?.wrapS]||THREE.RepeatWrapping;t.wrapT=wrap[sampler?.wrapT]||THREE.RepeatWrapping;
    t.colorSpace=srgb?THREE.SRGBColorSpace:THREE.NoColorSpace;t.anisotropy=4;t.needsUpdate=true;return t;
  }));
  return pictures.get(id);
}
/** most 를 주면 그보다 큰 그림은 줄여서 올린다 (휴대폰의 메모리를 아낀다) */
export async function loadGLB(url,most=0){
  const res=await fetch(url);if(!res.ok)throw new Error(`HTTP ${res.status} ${url}`);
  const buf=await res.arrayBuffer(),head=new DataView(buf);
  if(buf.byteLength<20||head.getUint32(0,true)!==0x46546c67||head.getUint32(4,true)!==2)throw new Error('GLB 2.0 파일이 아닙니다: '+url);
  const jsonLength=head.getUint32(12,true),g=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,20,jsonLength)));
  if(g.extensionsRequired?.length)throw new Error('지원하지 않는 glTF 확장: '+g.extensionsRequired.join(', '));
  const bin=28+jsonLength;
  const accessor=i=>{
    const a=g.accessors[i],v=g.bufferViews[a.bufferView],n=SIZE[a.type],T=ARRAY[a.componentType];
    if(!n||!T||a.sparse)throw new Error('지원하지 않는 accessor: '+url);
    const at=bin+(v.byteOffset||0)+(a.byteOffset||0),step=v.byteStride||n*T.BYTES_PER_ELEMENT;
    if(step===n*T.BYTES_PER_ELEMENT)return new THREE.BufferAttribute(new T(buf.slice(at,at+a.count*step)),n,!!a.normalized);
    const out=new T(a.count*n);
    for(let k=0;k<a.count;k++)out.set(new T(buf.slice(at+k*step,at+k*step+n*T.BYTES_PER_ELEMENT)),k*n);
    return new THREE.BufferAttribute(out,n,!!a.normalized);
  };
  const texture=(ref,srgb)=>{
    if(!ref)return null;
    const t=g.textures[ref.index],im=g.images[t.source],sampler=g.samplers?.[t.sampler];
    if(im.uri){const u=new URL(im.uri,url).href;return picture(u,()=>fetch(u).then(r=>{if(!r.ok)throw new Error(`HTTP ${r.status} ${u}`);return r.blob();}),srgb,sampler,most);}
    const v=g.bufferViews[im.bufferView],at=bin+(v.byteOffset||0);
    return picture(`${url}#${t.source}`,async()=>new Blob([buf.slice(at,at+v.byteLength)],{type:im.mimeType}),srgb,sampler,most);
  };
  const material=async i=>{
    const m=g.materials?.[i]||{},p=m.pbrMetallicRoughness||{};
    const maps=await Promise.all([texture(p.baseColorTexture,true),texture(m.normalTexture,false),texture(p.metallicRoughnessTexture,false)]);
    const key=JSON.stringify([{...m,normalTexture:0,pbrMetallicRoughness:{...p,baseColorTexture:0,metallicRoughnessTexture:0}},maps.map(t=>t?.uuid)]);
    if(!materials.has(key)){
      const f=p.baseColorFactor||[1,1,1,1],e=m.emissiveFactor||[0,0,0];
      materials.set(key,new THREE.MeshStandardMaterial({name:m.name||'',color:new THREE.Color(f[0],f[1],f[2]),opacity:f[3],
        map:maps[0],normalMap:maps[1],metalnessMap:maps[2],roughnessMap:maps[2],metalness:p.metallicFactor??1,roughness:p.roughnessFactor??1,
        emissive:new THREE.Color(e[0],e[1],e[2]),transparent:m.alphaMode==='BLEND',depthWrite:m.alphaMode!=='BLEND',
        alphaTest:m.alphaMode==='MASK'?m.alphaCutoff??.5:0,side:m.doubleSided?THREE.DoubleSide:THREE.FrontSide}));
    }
    return materials.get(key);
  };
  const node=async i=>{
    const n=g.nodes[i],o=new THREE.Group();o.name=n.name||'';
    if(n.matrix)o.applyMatrix4(new THREE.Matrix4().fromArray(n.matrix));
    else{if(n.translation)o.position.fromArray(n.translation);if(n.rotation)o.quaternion.fromArray(n.rotation);if(n.scale)o.scale.fromArray(n.scale);}
    for(const p of n.mesh===undefined?[]:g.meshes[n.mesh].primitives){
      if((p.mode??4)!==4)continue;
      const geo=new THREE.BufferGeometry(),A=p.attributes;
      geo.setAttribute('position',accessor(A.POSITION));
      if(A.NORMAL!==undefined)geo.setAttribute('normal',accessor(A.NORMAL));
      if(A.TEXCOORD_0!==undefined)geo.setAttribute('uv',accessor(A.TEXCOORD_0));
      if(A.TEXCOORD_1!==undefined)geo.setAttribute('aSpot',accessor(A.TEXCOORD_1));      // 둘레 건물의 가운데 자리
      if(p.indices!==undefined)geo.setIndex(accessor(p.indices));
      if(A.NORMAL===undefined)geo.computeVertexNormals();
      o.add(new THREE.Mesh(geo,await material(p.material)));
    }
    for(const c of n.children||[])o.add(await node(c));
    return o;
  };
  const root=new THREE.Group();
  for(const i of g.scenes[g.scene||0].nodes)root.add(await node(i));
  return root;
}
