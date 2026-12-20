"""Rebuild the Greenline map board and instruments with the kit Python.

The original model slots, collision hulls, chair origins and wiring stay
intact. Each end uses the actual desk and display orientations from F12.
Only the ceramic board and the new central dial need additional assets.
"""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1')
from pathlib import Path
import sys,shutil,subprocess,json,math
import numpy as np
from PIL import Image,ImageDraw

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TEMP=HERE/'.stage'
sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/'kit'),str(ROOT/'survey')]
from source_map import VMap,TF
from room import Atlas
from props import PROP,prop_leaves
from validation.assets import check_mdl,check_vtf
from occlusion.fittings import model,place
from plot import diagram

STOCK=ROOT/'build/passages/stock.bsp'
POWER='[1.46 1.48 1.43]'
ANCHORS=[1110,1111,1112,1113]
TWINS=[1128,1129,1130,1127]
TURN=np.array([-1.,-1.,1.])


def gauge():
    # A two-channel circular level meter with a short spectral trace.
    im=Image.new('RGB',(1024,512),(221,239,229))
    d=ImageDraw.Draw(im)
    dark=(28,99,94)
    green=(142,181,20)
    metal=(161,199,186)
    amber=(239,161,49)
    for k in range(32,993,32):
        length=23 if k%128==32 else 12
        d.line((k,10,k,10+length),dark,4)
        d.line((k,502-length,k,502),dark,4)
    for k in range(32,1024,64):d.line((k,48,k,464),metal,2)
    for j in range(64,460,64):d.line((32,j,992,j),metal,2)
    for x in (256,768):
        def radial(deg,r):
            theta=np.radians(deg)
            return (x+np.cos(theta)*r,261+np.sin(theta)*r)
        a=318 if x==256 else 232
        for r,w,c,z in [(174,30,metal,400),(174,30,dark,a),(125,22,metal,400),
                        (125,22,green,238 if x==256 else 366)]:
            d.arc((x-r,261-r,x+r,261+r),140,z,c,w)
        for k in range(140,401,10):
            d.line([radial(k,179),radial(k,196 if k%40==0 else 187)],dark,5)
        d.line([(x,261),radial(a,172)],amber,10)
        d.ellipse((x-21,240,x+21,282),dark)
        d.ellipse((x-10,251,x+10,271),amber)
        for k in range(7):
            xx=x-99+29*k
            d.rounded_rectangle((xx,368,xx+23,410),3,green if k<=int((a-140)/32) else metal)
    y,x=np.mgrid[:512,:1024]
    light=1.-.086*np.exp(-np.minimum.reduce([x,1023-x,y,511-y])/21.)
    light+=.044*np.exp(-((x+.53*y-390.)/88.)**2)
    return np.asarray(im)*light[...,None]


def assets(s):
    import textiles
    import booth
    from mesh import Mesh
    from fittings import smd
    sheet=diagram(s)
    sheet.save(TEMP/'plot.png')
    textiles.write_model_texture('psd_route',sheet.resize((2048,1024),Image.Resampling.LANCZOS),
                                 clamp=True,plus={'$color2':POWER})
    textiles.write_model_texture('psd_meter',gauge(),clamp=True,plus={'$color2':POWER})
    board=Mesh('psd_route')

    def profile(x,w,h,r):
        p,n=booth.rounded(-w,w,-h,h,r)
        return np.column_stack((np.full(len(p),x),p)),n

    # The stock 24.5-degree display is widest at its back plate. Keep
    # the clipped corners tight to it, then roll into a white ceramic rim,
    # a charcoal gasket and a raised glass lip. Local +Y is screen right.
    rings=[
      (-.40,138.16,92.01,1.33,.55,booth.SLATE),
      ( 2.03,138.16,92.01,1.33,.71,booth.SILVER),
      ( 2.27,138.22,92.08,1.36,.98,booth.WHITE),
      ( 4.12,138.22,92.08,1.36,.92,booth.WHITE),
      ( 5.51,137.53,91.46,1.67,.89,booth.WHITE),
      ( 8.67,129.13,83.10,3.55,.97,booth.WHITE),
      ( 8.80,127.20,81.29,3.33,.98,booth.WHITE),
      ( 8.47,126.40,80.49,3.10,.62,booth.SILVER),
      ( 8.43,125.45,79.48,2.52,.62,booth.SLATE),
      ( 8.66,124.47,78.45,1.55,.84,booth.SLATE),
      ( 8.65,124.00,77.98,1.16,.52,booth.SLATE),
      ( 8.03,123.51,77.45,.82,.39,booth.SLATE),
    ]
    for a,b in zip(rings,rings[1:]):
        p,n=profile(*a[:4])
        q,_=profile(*b[:4])
        shading=.98-.032*n[:,0]+.12*n[:,1]
        booth.skin(board,[p,q],np.array([[a[4]],[b[4]]])*shading,b[-1],loop=True)
    p,_=profile(*rings[-1][:4])
    center=np.array([8.03,0.,0.])
    booth.skin(board,[p,center+(p-center)*.0001],.46,booth.SLATE,loop=True)
    def label(y,z,w,h,depth,tone,bright):
        p=[[[depth,a,b] for a in (y-w/2,y+w/2)] for b in (z-h/2,z+h/2)]
        booth.skin(board,p,bright,tone)
    for sign in (-1,1):
        # Two recessed fasteners on the upper surround.
        for z in (-82.,82.):
            label(sign*124.,z,4.2,1.26,8.85,booth.SILVER,.66)
            label(sign*124.,z,2.74,.51,8.89,booth.SLATE,.74)
    label(-109.,-82.1,14.4,1.21,8.86,booth.LIME,.99)
    label(-99.,-82.1,2.4,1.21,8.86,booth.HONEY,.97)
    label(-95.,-82.1,2.4,1.21,8.86,booth.SILVER,.72)
    uv=[[(0.,0.),(1.,0.)],[(0.,1.),(1.,1.)]]
    board.grid('psd_route',smd([[[8.19,y,z] for y in (-123.72,123.72)]
                               for z in (77.61,-77.61)]),uv)
    # Attach a dial only to the central desk. Its face sits .16 units above
    # the sloping glass of the existing pc_instrument_0 module.
    screen=Mesh('psd_meter')
    tilt=.298
    length=math.hypot(1.,tilt)
    def pixel(u,v,depth):
        return [-u,11.98-tilt*(55.3-42.)+(depth-tilt*v)/length,55.3+(v+tilt*depth)/length]
    lips=[]
    for w,h,d in ((16.33,8.32,.90),(16.18,8.17,1.167),(15.93,7.92,1.167)):
        lips.append([pixel(-18.05+u,v,d) for u,v in
                     ((w,h),(-w,h),(-w,-h),(w,-h),(w,h))])
    booth.skin(screen,lips,[[.52],[.98],[.69]],booth.SLATE,loop=True)
    screen.grid('psd_meter',smd([[pixel(u,v,1.142) for u in (-34.07,-2.03)]
                                for v in (8.02,-8.02)]),uv)
    return board,screen


def compile_mesh(mesh):
    from mesh import SRC
    mesh.finish()
    cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(mesh.name+'.qc'))]
    run=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log=(run.stdout+run.stderr).decode('utf-8','replace')
    (SRC/(mesh.name+'.txt')).write_text(log)
    if run.returncode or 'ERROR:' in log:raise RuntimeError(log[-2400:])


def lookup(key):
    for base in (TEMP,ROOT/'passprops',ROOT/'survey'):
        path=base/'tf'/key
        if path.is_file():return path
    raise FileNotFoundError(key)


def validate(name):
    rel='models/greenline/'+name+'.mdl'
    _,bounds=check_mdl(rel,lambda key:lookup(key).read_bytes(),lambda key:lookup(key).is_file())
    mesh=model(lookup(rel))
    assert np.isfinite(mesh).all() and len(mesh)
    assert (mesh>=bounds[0]-.01).all() and (mesh<=bounds[1]+.01).all()
    print(name,len(mesh),'triangles',bounds.tolist())
    return mesh


def shadows(name):
    # Low-poly opaque silhouette for both teams' lighting pass. The small
    # screen uses the desk shadow; its face is flush with that enclosure.
    from itertools import product
    from scipy.spatial import ConvexHull
    if name=='psd_meter':return []
    if name=='psd_route':
        blocks=[(0.,-137.,-91.,7.6,137.,91.)]
    else:
        blocks=[(-40.,-34.,0.,40.,2.,36.),(-40.,-34.,36.,40.,29.,42.),
                (-40.,-29.,42.,40.,8.,65.)]
    out=[]
    for limits in blocks:
        p=np.array(list(product(*np.reshape(limits,(2,3)).T)))
        out.extend(p[ConvexHull(p).simplices])
    return np.array(out,'f')


def build():
    base=VMap(STOCK)
    s=Atlas(base)
    _,names,_,_,raw=base.parse_props()
    slots=list(PROP.iter_unpack(raw))
    for piece in assets(s):compile_mesh(piece)
    items=[]
    occlusion=[]
    models={}
    desk=('pc_instrument_0','pc_instrument_0','pc_instrument_2','psd_route')
    for name in set(desk)|{'psd_meter'}:models[name]=validate(name)
    assert np.isclose(s.nrm[5894,0],.90978,atol=.0002)
    for rid,bid in zip(ANCHORS,TWINS):
        red,blu=slots[rid],slots[bid]
        assert red[9]==blu[9]==6 and red[6]==blu[6]
        assert np.allclose(red[:3]*TURN,blu[:3])
        assert (red[4]+180)%360==blu[4]
    for sign,group in ((1,ANCHORS),(-1,TWINS)):
        for i,k in enumerate((*group,group[1])):
            p=slots[k]
            name=desk[i] if i<4 else 'psd_meter'
            stem='wall_map' if i==3 else 'control_room_console'
            assert Path(names[p[6]]).stem.startswith(stem)
            origin=np.array(p[:3])
            angle=list(p[3:6])
            q=place(models[name],origin,angle).reshape(-1,3)
            qred=q*[sign,sign,1]
            assert np.all(qred>=[4249.,1141.,575.7]) and np.all(qred<=[4338.,1419.,808.])
            lo=np.floor(np.minimum(q.min(0)-origin,0.)-.4)
            hi=np.ceil(np.maximum(q.max(0)-origin,0.)+.4)
            leaves=prop_leaves(base,origin+lo,origin+hi)
            assert leaves,(k,name)
            if sign>0:items.append([name,origin.tolist(),angle,lo.tolist(),hi.tolist()])
            cast=shadows(name)
            if len(cast):occlusion.append(place(cast,origin,angle))
    for f in (TEMP/'tf/materials/models/greenline').glob('psd_*.vtf'):
        check_vtf(f.read_bytes(),f.name)
    for f in (TEMP/'tf').rglob('psd_*'):
        if f.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):continue
        dest=HERE/f.relative_to(TEMP)
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,dest)
    (HERE/'props.json').write_text(json.dumps(items,indent=2)+'\n')
    (HERE/'unique.json').write_text('[]\n')
    (HERE/'replacements.json').write_text('{}\n')
    np.save(HERE/'casters.npy',np.concatenate(occlusion).astype('f'))


if __name__=='__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    build()
