r"""Glazed bamboo and reflecting court beside the main spawn rollout.

Run with kit\python-portable\python.exe -B spawngarden\build.py.
The existing world face stays lightmapped around the panes.json cut.
"""
from pathlib import Path
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(BASE), str(BASE/'kit')]
from room import Atlas, TF, VMap
from props import prop_leaves
from validation.assets import check_mdl, check_vtf
from occlusion.fittings import model, place
from passflank.build import panel, solid, swatch, boulder, shadow
from passglass.build import planting
from passit.build import cluster

# Local right, depth, up correspond to world -Y, +X, +Z on RED.
# The sculpted upper sill stays well below the cove at Z=748.
PIVOT = [4475., 880., 664.]
ANGLES = [0, 180, 0]
BLU = np.array([-1., -1., 1.])
LEFT, RIGHT = -25., 410.
FAR, HIGH = 400., 410.
BEDS = ((-14., 39., 68., 154., 10.), (153., 83., 250., 158., 17.))
ROCKS = ((53,74,14,12,23),(31,64,10,7,10),(44,62,7,6,6),
         (169,107,11,12,16),(186,104,9,8,7),(163,92,6,4,5),
         (129,121,13,11,14),(117,114,7,5,7),(108,111,3,3,3),
         (273,121,19,14,23),(289,116,8,7,8),(267,102,7,5,6))


def surface_materials():
    from textiles import write_model_texture, write_vmt, uv, gauss, sm, sat, mix
    x,y = uv(256,64)
    colors = [[.985,1.,1.025], [.87,1.,1.07], [1.035,1.,.945], [.736,1.,.035],
              [.662,.838,.193], [.408,.531,.149], [1.015,.996,.969], [.832,.902,1.]]
    write_model_texture('psb_enamel',255*x[...,None]*np.asarray(colors)[np.int32(y*8)],
                        clamp=True,plus={'$color2':'[1.23 1.24 1.25]'})
    # Share the panorama already in the map, with a different viewing axis
    # and a softer exposure for the bright cloud bank behind the canes.
    write_vmt('models/greenline/psb_horizon','UnlitGeneric',{
        '$basetexture':'models/greenline/pv_sky','$model':1,'$nocull':1,'$color2':'[1.28 1.28 1.28]'})
    x,y = uv(512,256)
    gap = np.minimum.reduce([224*x,224*(1-x),128*y,128*(1-y),abs(224*x-72),abs(224*x-152)])
    rim = gauss(gap/3.6)
    ray = x+.41*y
    flash = sm(.60,.614,ray)*sm(.82,.618,ray)*sm(.87,.03,y)
    tint = mix((132,214,177),(248,255,255),sat(.23+flash+.6*rim))
    alpha = 14.+58.*rim+29.*flash
    write_model_texture('psb_optic',np.dstack((tint,alpha)),clamp=True,plus={
        '$translucent':1, '$envmap':'greenline/gl_atrium','$envmaptint':'[.081 .093 .086]'})


def framing(sash,pane):
    # A continuous chamfer wraps the corners. The charcoal seal sits behind
    # the white folded lip, and the dividers sandwich the clear sheet.
    def ring(inset,d):
        return np.array([[x,d,z] for x,z in (
            (inset,inset),(224-inset,inset),(224-inset,128-inset),(inset,128-inset))])
    edges = [(-3.,-.04),(-2.2,-.54),(-.6,-.54),(.1,-.38),(.1,-.19),
             (.7,-.22),(1.6,-.22),(1.6,1.32),(2.14,1.32),(2.14,5.1)]
    for j,value in enumerate((158,219,192,132,88,48,59,39,65)):
        a,b = ring(*edges[j]),ring(*edges[j+1])
        for k,g in enumerate((1.1,.95,.79,1.02)):
            line = [k,(k+1)%4]
            swatch(sash,[a[line],b[line]],value*g,1 if j>=4 else 0)
    for cx in (72.,152.):
        solid(sash,(cx-1.3,-.1,1.64),(cx+1.3,4.7,126.36),46,1)
        solid(sash,(cx-.99,-.22,1.66),(cx+.99,-.08,126.34),59,1)
        solid(sash,(cx+.73,-.235,1.66),(cx+.97,-.21,126.34),98,1)
    panel(pane,'psb_optic',[[(x,2.,z) for x in (2.,222.)] for z in (2.,126.)])


def exterior(m):
    # Make the entire backdrop opaque, including returns and any areas only
    # visible when crouched against the glass looking directly up or down.
    def sky(p):
        p = np.asarray(p)
        x,y,z = np.moveaxis(p,2,0)
        x = x-110.
        azi = np.arctan2(x,y+155.)*1.41-.34
        elev = .09+1.62*(z+6.)/np.hypot(x,y+155.)
        m.grid('psb_horizon',p,np.stack([.5+azi/3.84,1.-elev/.96],axis=-1))
    xs,ys,zs = np.linspace(LEFT,RIGHT,25),np.linspace(0,FAR,22),np.linspace(-20,HIGH,15)
    for x in (LEFT, RIGHT):
        sky([[(x,y,z) for y in ys] for z in zs])
    sky([[(x,FAR,z) for x in xs] for z in zs])
    for z in (-20.,HIGH):
        sky([[(x,y,z) for x in xs] for y in ys])
    for a,b,l,h in ((LEFT,0.,-20,HIGH),(224.,RIGHT,-20,HIGH),(0.,224.,128.,HIGH),(0.,224.,-20.,0.)):
        swatch(m,[[(x,.35,z) for x in (a,b)] for z in (l,h)],184)

    # One continuous white and green return around three sides of the
    # court. The lowered central opening has its own coping and end caps.
    from textiles import write_model_texture, uv, gauss, sm, mix
    u,v = uv(512,64)
    span = ((LEFT,74.,42.),(74.,267.,26.),(267.,RIGHT,42.),(0.,177.,42.),(0.,177.,42.))
    for i,(a,b,h) in enumerate(span):
        x,z = a+(b-a)*u,h*(1.-v)
        if i<3:
            pts = [[(x,177.,z) for x in (a,b)] for z in (0.,h)]
            solid(m,(a,176.3,h-2.),(b,184.,h+.2),220,2)
            direct = sm(59.,64.,x+.85*z)-.74*sm(222.,227.,x+.85*z)
        else:
            cx = LEFT+6. if i==3 else RIGHT-6.
            pts = [[(cx,y,z) for y in (a,b)] for z in (0.,h)]
            solid(m,(cx-2.5,1.,40.),(cx+2.5,177.,42.2),221,2)
            direct = sm(58.,62.,x+.85*z) if i==3 else sm(7.,11.,z-.24*x)
        shadow = 1.-.21*gauss(z/6.)-.126*gauss((h-2.-z)/2.1)
        shadow -= .11*gauss((x-a)/8.)+.10*gauss((b-x)/6.)
        shadow -= .09*gauss(((x+2.)%56-2.)/.50)
        stripe = (z>h-18.) & (z<h-9.)
        color = mix(mix((171,187,209),(240,233,212),direct),
                    mix((122,166,19),(180,219,29),direct),stripe)
        mat = 'psb_bank'+str(i)
        write_model_texture(mat,color*shadow[...,None],clamp=True,plus={'$color2':'[1.20 1.21 1.22]'})
        panel(m,mat,pts)
    for x in (74.,267.):
        swatch(m,[[(x,y,h) for y in (177.,184.)] for h in (25.,41.)],166)

    # An open brise-soleil extends over the pool. Recessed posts sit at
    # the ends of the run so the view to the middle stays clear.
    for x in (-10.,247.):
        solid(m,(x-2.5,158.,-2.),(x+2.5,164.,188.),177)
        solid(m,(x-2.5,.4,183.),(x+2.5,164.,191.),206)
    for y in (22.,68.,114.,160.):
        solid(m,(-15.,y-2.,190.9),(253.,y+2.,196.),223)


def shrubs(m,casts):
    from passglass.court import GROUPS
    # A taller foreground group and a shorter grove on the far bank leave
    # an open sightline across the water. Each leaf has a folded midrib.
    for j,(cx,cy,rise,scale,index) in enumerate(((26.,100.,10.,1.76,0),
                                                (199.,129.,17.,1.54,1),
                                                (176.,123.,17.,1.19,0))):
        def transform(p):
            return (np.asarray(p)-[24.,30.,16.])*scale+[cx,cy,rise]
        class Stand:
            def grid(self,mat,p,uv):
                q = transform(p)
                uv = np.array(uv,copy=True)
                if mat=='gd_blade' and q[...,2].mean()>70 and uv[...,1].max()<.75:
                    uv[...,1] += .125
                m.grid(mat,q,uv)
        leaves = []
        planting(Stand(),leaves,227+j,*GROUPS[index])
        casts.extend(transform(p) for p in leaves)

    for i,(x,y,rx,ry,h) in enumerate(ROCKS):
        z = next((high for a,b,c,d,high in BEDS if a<x<c and b<y<d),0.)
        boulder(m,casts,(x,y,z),(rx,ry,h),301+i)
    rng = random.Random(574)
    for x,y,z in ((9,59,10),(51,53,10),(42,92,10),(27,91,10),(46,111,10),
                  (179,96,17),(213,125,17),(227,102,17),(194,106,17),(164,136,17)):
        for _ in range(24):
            theta = rng.random()*math.tau
            bend = np.array([math.cos(theta),math.sin(theta),0])
            p = np.array([x,y,z-.32])+bend*rng.uniform(0,6.)
            across = np.cross(bend,[0,0,1])*rng.uniform(.26,.65)
            t = np.array([0.,.45,.84,1.])
            pos = p+t[:,None]*[0.,0.,rng.uniform(5.,14.)]+t[:,None]**2*bend*rng.uniform(2.,6.)
            blade = pos[:,None,:]+np.array([-across,across])*(1.-.96*t[:,None,None])
            uv = np.stack(np.meshgrid([.06,.94],(rng.choice((2,3,4,5))+.97-.90*t)/8.),axis=-1)
            m.grid('gd_blade',blade,uv)


def court(m,casts):
    from textiles import uv, gauss, sat, sm, fbm, mix, write_model_texture
    for i,(a,b,c,d,h) in enumerate(BEDS):
        solid(m,(a,b,-4.),(c,d,h-2.),172)
        solid(m,(a-.32,b-.32,h-2.),(c+.32,d+.32,h-.5),225,2)
        solid(m,(a+.6,b+.6,h-.64),(c-.6,d-.6,h),103,2)
        u,v = uv(256,256)
        x,y = a+1.2+(c-a-2.4)*u, d-1.2-(d-b-2.4)*v
        edge = np.minimum.reduce([x-a,c-x,y-b,d-y])
        shade = shadow(casts,(a+1.2,c-1.2,b+1.2,d-1.2),h,u.shape)
        tone = fbm(u,v,n=14,m=16,layers=4,p=.60,seed=711+i)
        moss = mix((52,84,21),(174,211,38),sat(.53+.38*tone))
        ao = .98-.38*gauss(edge/2.5)
        for cx,cy,rx,ry,rise in ROCKS:
            ao *= 1.-.7*gauss((x-cx)/rx)*gauss((y-cy)/ry)
        key = 'psb_moss'+str(i)
        write_model_texture(key,moss*(ao*(1.-.36*shade))[...,None],clamp=True,
                            plus={'$color2':'[1.14 1.16 1.07]'})
        panel(m,key,[[(x,y,h+.05) for x in (a+1.2,c-1.2)] for y in (b+1.2,d-1.2)])

    # A rippled pool with inset stone edges. Filtered shadows of the actual
    # grove and contact rings locate every rock and stalk in the scene.
    u,v = uv(1024,512)
    x,y = LEFT+(RIGHT-LEFT)*u,(1.-v)*179.
    bend = fbm(u,v,n=25,m=101,layers=3,p=.6,seed=29)
    glint = sm(1.06,1.37,bend)*sm(0.,138.,y)
    water = mix((52,145,150),(159,210,231),sat(.18+.64*y/179.+.16*bend))
    # Broken highlights from the far coping and canopy in the shallows.
    sparkle = fbm(u,v,n=35,m=182,layers=3,p=.44,seed=946)
    ripple = y + bend*3.3 + sparkle
    sky = gauss((ripple-148.)/10.) + .48*gauss((ripple-123.)/2.)
    water = mix(water,(221,248,255),sat(.52*sky+.31*sm(.85,1.3,sparkle)))
    water = mix(water,(246,255,252),glint)
    shade = shadow(casts,(LEFT,RIGHT,0.,179.),0.,u.shape)
    light = 1.-.37*shade-.19*gauss((y-176.)/6.)
    for a,b,c,d,h in BEDS:
        gap = np.hypot(np.maximum(0.,np.maximum(a-x,x-c)),np.maximum(0.,np.maximum(b-y,y-d)))
        light *= 1.-.49*gauss(gap/4.)
    for cx,cy,rx,ry,h in ROCKS:
        dist = np.hypot((x-cx)/rx,(y-cy)/ry)
        light *= 1.-.36*gauss(dist/1.26)
        light += .26*gauss((dist-1.12)/.12)
    write_model_texture('psb_pool',water*light[...,None],clamp=True,plus={'$color2':'[1.15 1.21 1.23]'})
    panel(m,'psb_pool',[[(x,y,0.) for x in (LEFT,RIGHT)] for y in (.2,179.)])


def geometry():
    from mesh import Mesh
    class Fitted(Mesh):
        def grid(self,mat,p,uv,*args,**kwargs):
            if mat=='pf_finish':
                mat='psb_enamel'
            super().grid(mat,np.asarray(p,float)+[-112.,5.,-64.],uv,*args,**kwargs)
    surface_materials()
    sash,pane,garden = [Fitted('psb_'+key) for key in ('sash','glass','garden')]
    framing(sash,pane)
    exterior(garden)
    casts = []
    shrubs(garden,casts)
    court(garden,casts)
    return sash,pane,garden


def compile_mesh(piece,temp):
    from mesh import SRC
    stats = piece.finish()
    cmd = [str(TF/'bin/x64/studiomdl.exe'),'-game',str(temp/'tf'),'-nop4',str(SRC/(piece.name+'.qc'))]
    job = subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(temp/'tf')),
                         creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log = (job.stdout+job.stderr).decode('utf-8','replace')
    if job.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-2400:])
    def lookup(key):
        for root in (temp/'tf',BASE/'garden/tf',BASE/'passvista/tf'):
            if (root/key).is_file():
                return root/key
        raise FileNotFoundError(key)
    rel = 'models/greenline/'+piece.name+'.mdl'
    check_mdl(rel,lambda key:lookup(key).read_bytes(),lambda key:lookup(key).is_file())
    compiled = model(lookup(rel))
    assert np.isfinite(compiled).all() and len(compiled)
    print(piece.name,stats['n'],'triangles,',len(compiled),'compiled',flush=True)
    return place(compiled,PIVOT,ANGLES)


def verify(stock,lo,hi):
    s = Atlas(stock)
    # Verify both recesses are empty except for the non-rendering spawn volume.
    inside = ((s.high[:,0]>4480.1)&(s.low[:,0]<4881.)&(s.high[:,1]>581.)
              &(s.low[:,1]<1018.)&(s.high[:,2]>579.)&(s.low[:,2]<1011.))
    assert not np.any(inside & ~np.char.startswith(s.skins,'tools'))
    data = stock.lumps[4]
    panes = json.loads((HERE/'panes.json').read_text())
    for item,flip in zip(panes,(np.ones(3),BLU)):
        rect = np.sort(np.array([item['min'],item['max']])*flip,axis=0)
        assert np.allclose(rect,[[4480.,768.,600.],[4480.,992.,728.]])
        face, = item['faces']
        assert np.all(s.low[face]<=rect[0]) and np.all(s.high[face]>=rect[1])
        assert s.model[face]==0 and s.nrm[face,0]<-.999
        bounds = np.sort((np.stack((lo,hi))+PIVOT)*flip,axis=0)
        leaves = prop_leaves(stock,*bounds)
        assert leaves
        targets = {int(stock.leaves[i]['cluster']) for i in leaves}
        for eye in ((4354,902,638),(4386,753,641),(4420,993,657),(4282,981,633),(4380,1150,646)):
            c = cluster(stock,eye*flip)
            assert c>=0,(eye,flip)
            ptr = struct.unpack_from('<i',data,4+8*c)[0]
            seen = bytearray()
            while len(seen)<=max(targets)//8:
                if data[ptr]:
                    seen.append(data[ptr])
                    ptr += 1
                else:
                    seen.extend(bytes(data[ptr+1]))
                    ptr += 2
            assert any(seen[t//8] & (1<<(t%8)) for t in targets),(eye,c,targets)
        print(face,len(leaves),'leaves visible at all five test positions')


def build(temp):
    (temp/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt',temp/'tf/gameinfo.txt')
    old = Path.cwd()
    try:
        os.chdir(temp)
        pieces = geometry()
        posed = [compile_mesh(piece,temp) for piece in pieces]
        assert np.allclose(posed[1][...,0],4482.)
        assert np.min(posed[0][...,0])>4479.4 and np.min(posed[2][...,0])>=4480.
        assert np.min(posed[2][:,:,0].max(axis=1))>4480.25
        world = np.concatenate(posed).reshape(-1,3)
        assert np.all(world>=[4479.4,581.,579.]) and np.all(world<=[4881.,1018.,1011.])
        lo = np.floor(np.minimum(world.min(0)-PIVOT,0.)-.5)
        hi = np.ceil(np.maximum(world.max(0)-PIVOT,0.)+.5)
        verify(VMap(BASE/'build/passages/stock.bsp'),lo,hi)
        for f in (temp/'tf/materials/models/greenline').glob('psb_*.vtf'):
            check_vtf(f.read_bytes(),f.name)
        for f in (temp/'tf').rglob('psb_*'):
            if f.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):
                continue
            out = HERE/f.relative_to(temp)
            out.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(f,out)
        props = [[p.name,PIVOT,ANGLES,lo.tolist(),hi.tolist()] for p in pieces]
        (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n')
        np.save(HERE/'casters.npy',np.concatenate((posed[0],posed[0]*BLU)).astype('f'))
    finally:
        os.chdir(old)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        build(Path(name))
