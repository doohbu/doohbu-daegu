"""밤 장면 시험: 벽 밝기 · 라인조명이 밝히는 정도 · 켜진 창 · 벽과 옥상 난간에 달기 · 그림 저장.

python tests/test_night.py [--site-dir site.json 이 든 폴더] [--shots 폴더]
"""
import argparse
import struct
from pathlib import Path

from harness import SITE, Report, app, direct_hit, installed, look, picture, status

READ = """pts=>{const c=__t,r=c.renderer,gl=r.getContext();c.scene.updateMatrixWorld();r.render(c.scene,c.camera);const W=gl.drawingBufferWidth,H=gl.drawingBufferHeight,V=new c.THREE.Vector3(),u=new Uint8Array(W*H*4);
  gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,u);
  return pts.map(q=>{V.set(...q).project(c.camera);const x=Math.round((V.x+1)/2*W),y=Math.round((V.y+1)/2*H);if(x<0||y<0||x>=W||y>=H||V.z>1)return null;const i=(y*W+x)*4;return [u[i],u[i+1],u[i+2]];});}"""


def light(c):
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def facing(pg):
    """앞이 트인 긴 벽 하나와 그 앞의 카메라 자리"""
    walls = pg.evaluate("()=>__t.records().flatMap(b=>b.walls.map(w=>({id:b.id,a:w.a,b:w.b,n:w.normal,y0:w.y0,y1:b.base_y+b.roof_height,L:w.length})))")
    for w in sorted(walls, key=lambda w: -min(w['L'], 45) * min(w['y1'] - w['y0'], 45)):
        at = lambda u, v, w=w: [w['a'][0] + (w['b'][0] - w['a'][0]) * u, w['y0'] + (w['y1'] - w['y0']) * v, w['a'][1] + (w['b'][1] - w['a'][1]) * u]
        for d in (max(w['L'], w['y1'] - w['y0']) * 1.05 + 6, 24):
            c = at(.5, .5)
            look(pg, [c[0] + w['n'][0] * d, c[1], c[2] + w['n'][1] * d], c)
            if all(pg.evaluate('q=>__t.vis(q)', at(u, v)) < .05 for u in (.1, .5, .9) for v in (.15, .5, .9)):
                return w, at, d
    raise RuntimeError('앞이 트인 벽이 없다')


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--site-dir')
    a.add_argument('--shots')
    o = a.parse_args()
    R = Report()
    query, mounts = ('?site=sites/x/site.json', {'sites/x': o.site_dir}) if o.site_dir else ('?site=data/example/site.json', None)
    tag = Path(o.site_dir).name if o.site_dir else 'example'
    with app(query, mounts, frozen=True) as (pg, log):
        # 거의 나란한 두 벽이 만나는 모서리: 한 삼각형의 꼭짓점은 모두 같은 벽을 써야 창이 끊기지 않는다
        bend = pg.evaluate("""async()=>{const T=await import('three'),N=await import(new URL('js/night.js',document.baseURI).href),P=[[0,0],[20,0],[39,3],[39,-12],[0,-12]],walls=P.map((a,i)=>{const b=P[(i+1)%P.length],L=Math.hypot(b[0]-a[0],b[1]-a[1]);return {id:'w'+i,a,b,length:L,normal:[-(b[1]-a[1])/L,(b[0]-a[0])/L],y0:0,y1:30};}),out=[];
          for(const shared of [false,true]){const g=new T.BufferGeometry(),V=[],F=[],M=[];const quad=(w,k)=>{const n=V.length/3;V.push(w.a[0],0,w.a[1],w.b[0],0,w.b[1],w.b[0],30,w.b[1],w.a[0],30,w.a[1]);for(let i=0;i<4;i++)M.push(w.normal[0],0,w.normal[1]);F.push(n,n+1,n+2,n,n+2,n+3);};
            if(shared){V.push(0,0,0,20,0,0,20,30,0,0,30,0,39,0,3,39,30,3);for(let i=0;i<6;i++)M.push(0,0,1);F.push(0,1,2,0,2,3,1,4,5,1,5,2);}else walls.slice(0,2).forEach(quad);
            g.setAttribute('position',new T.Float32BufferAttribute(V,3));g.setAttribute('normal',new T.Float32BufferAttribute(M,3));g.setIndex(F);const m=new T.Mesh(g,new T.MeshStandardMaterial());N.dress(m,{id:'1',floors:10,height:30,roof_height:30,base_y:0,walls});
            const A=m.geometry.attributes.aWall,I=m.geometry.index,c=I?I.count:A.count,L=[];for(let t=0;t<c;t+=3)L.push([0,1,2].map(j=>+Math.abs(A.getY(I?I.getX(t+j):t+j)).toFixed(2)));out.push(L);}
          return out;}""")
        R.add('나란한 벽이 만나는 모서리에서도 창이 끊기지 않는다', all(len(set(t)) == 1 and t[0] > 0 for part in bend for t in part) and all(len({t[0] for t in part}) == 2 for part in bend), str(bend))
        w, at, d = facing(pg)
        n = [w['n'][0], 0, w['n'][1]]
        grid = [at((i + .5) / 60, (j + .5) / 40) for i in range(60) for j in range(40)]
        off = [light(c) for c in pg.evaluate(READ, grid) if c]
        lit = sum(v > 90 for v in off) / len(off)
        R.add('조명을 끈 벽은 어둡다', sum(off) / len(off) <= 40, f'{w["id"]} 벽 평균 {sum(off) / len(off):.1f} / 255 (기준 40 이하)')
        R.add('창 일부가 켜져 있다', .01 <= lit <= .4, f'밝은 자리 {lit:.1%}')
        if o.shots:
            picture(pg, f'{o.shots}/{tag}-끔.png')
        # 라인조명: 1 m 위아래 벽. 켜진 창에 걸린 자리는 뺀다
        look(pg, [at(.5, .6)[0] + n[0] * 14, at(.5, .6)[1], at(.5, .6)[2] + n[2] * 14], at(.5, .6))
        k = min(.42, 5 / w['L'])
        p, q = at(.5 - k, .6), at(.5 + k, .6)
        near = [[p[0] + (q[0] - p[0]) * i / 40, p[1] + s, p[2] + (q[2] - p[2]) * i / 40] for i in range(3, 38) for s in (-1, 1)]
        dark = pg.evaluate(READ, near)
        direct_hit(pg, w['id'], p, q, n)
        bright = pg.evaluate(READ, near)
        ratio = sorted(light(b) / max(light(a), 1) for a, b in zip(dark, bright) if a and b and light(a) <= 90)
        mid = ratio[len(ratio) // 2]
        R.add('라인조명이 옆 벽을 밝힌다', len(installed(pg)) == 1 and mid >= 1.5, f'1 m 옆 벽 {mid:.1f}배 (기준 1.5배, 자리 {len(ratio)}곳의 가운데 값)')
        # 세 조명을 벽과 옥상 난간 옆에
        pick = """([id,n,pts,tool])=>{document.querySelector(`[data-tool=${tool}]`).click();const V=p=>new __t.THREE.Vector3(...p),rec=__t.records().find(r=>String(r.id)===String(id));
          for(const p of pts)__t.select({point:V(p),normal:V(n),buildingId:rec.id,isBuilding:true,isSky:false});return __t.inst().length;}"""
        edge = lambda u: [at(u, 1)[0] - n[0] * .3, w['y1'], at(u, 1)[2] - n[2] * .3]
        spots = {'벽': (n, lambda u: at(u, .35), at(.5, .6)), '옥상 난간': ([0, 1, 0], edge, [edge(.5)[0] - n[0] * 2, w['y1'], edge(.5)[2] - n[2] * 2])}
        got = []
        for where, (m, f, aim) in spots.items():
            for tool, pts in (('line', [f(.3), f(.7)]), ('indirect', [f(.35), f(.65), aim]), ('flood', [f(.5)])):
                was = len(installed(pg))
                got.append((where, tool, pg.evaluate(pick, [w['id'], m, pts, tool]) == was + 1, status(pg)))
        bad = [g for g in got if not g[2]]
        R.add('벽과 옥상 난간에 세 조명을 단다', not bad, f'{len(got) - len(bad)}/6 달림 {bad or ""}')
        was = len(installed(pg))
        far = pg.evaluate("([id])=>{const b=__t.records().find(r=>String(r.id)===String(id)),c=[0,1].map(k=>b.outline.reduce((s,p)=>s+p[k],0)/b.outline.length);return c;}", [w['id']])
        pg.evaluate(pick, [w['id'], n, [at(.2, .5), [far[0] * 2 - at(.2, .5)[0], at(.2, .5)[1], far[1] * 2 - at(.2, .5)[2]]], 'line'])
        R.add('벽을 뚫는 배치는 거절한다', len(installed(pg)) == was, status(pg))
        pg.evaluate('__t.clear()')
        look(pg, [at(.8, .7)[0] + n[0] * d, at(.5, .9)[1], at(.8, .7)[2] + n[2] * d], at(.5, .5))
        if o.shots:
            picture(pg, f'{o.shots}/{tag}-켬.png')
        # 낮 화면에서 눌러도 밤 그림이 나오고, 화면은 낮 그대로다
        pg.click('#btnDay')
        before = pg.evaluate('()=>[__t.camera.aspect,__t.renderer.domElement.width]')
        with pg.expect_download(timeout=90000) as dl:
            pg.evaluate("document.getElementById('btnPicture').click()")
        raw = Path(dl.value.path()).read_bytes()
        size = struct.unpack('>II', raw[16:24])
        shade = pg.evaluate("""async b64=>{const b=await createImageBitmap(await (await fetch('data:image/png;base64,'+b64)).blob()),c=document.createElement('canvas');c.width=b.width;c.height=b.height;const g=c.getContext('2d',{willReadFrequently:true});g.drawImage(b,0,0);
          const m=(x,y,w,h)=>{const d=g.getImageData(x,y,w,h).data;let s=0,y0=0;for(let i=0;i<d.length;i+=4){s+=.2126*d[i]+.7152*d[i+1]+.0722*d[i+2];y0+=d[i]>200&&d[i+1]>150&&d[i+2]<190;}return [s/(d.length/4),y0];};
          return [m(0,0,b.width,Math.round(b.height*.1))[0],m(Math.round(b.width*.6),Math.round(b.height*.93),Math.round(b.width*.4),Math.round(b.height*.06))[1]];}""", __import__('base64').b64encode(raw).decode())
        after = pg.evaluate('()=>[__t.camera.aspect,__t.renderer.domElement.width]')
        ok = raw[:4] == b'\x89PNG' and size[0] >= 1920 and shade[0] < 60 and shade[1] > 200 and before == after and 'active' in pg.get_attribute('#btnDay', 'class')
        R.add('밤 그림을 PNG 로 내려받는다', ok, f'{dl.value.suggested_filename} · {size[0]} × {size[1]} px · 하늘 밝기 {shade[0]:.0f} · 표시 글자 {"있음" if shade[1] > 200 else "없음"}')
        if o.shots:
            Path(f'{o.shots}/{tag}-저장.png').write_bytes(raw)
        bad = [m for m in log['console'] if 'GPU stall' not in m[1] and 'GL Driver' not in m[1]]
        R.add('오류 없음', not log['errors'] and not bad, str((log['errors'] + bad)[:3]))
    return R.finish()


if __name__ == '__main__':
    raise SystemExit(main())
