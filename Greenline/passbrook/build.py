r"""Low courtyard and pine for the lower IT passage of Process F12.

From Greenline, run kit\python-portable\python.exe -B passbrook\build.py.
The selected faces are retained and only their panes.json rectangles masked.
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

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.spatial import ConvexHull

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
TEMP = BASE/'build/passages/brook'
sys.path[:0] = [str(HERE),str(BASE),str(BASE/'kit')]
from room import Atlas, TF, VMap
from props import prop_leaves
from validation.assets import check_mdl, check_vtf
from occlusion.fittings import model, place
from passflank.build import panel, solid, swatch
from passit.build import cluster

# Local right, depth, up correspond to world -Y, +X, +Z on RED.
PIVOT = [1659.,1440.,555.]
ANGLES = [0,180,0]
BLU = np.array([-1.,-1.,1.])
LEFT, RIGHT, FAR, HIGH = -14.,254.,204.,108.
# Give the tree one clear, panoramic pane. Two narrow returns pick up
# the reflected sky when looking along the wall from either entrance.
DIVIDERS = (32.,208.)
SUN = np.array([-.32,1.,.44])
WATER = -3.
ISLANDS = ((63.,92.,48.,34.,9.),(192.,132.,37.,24.,6.))
STONES = ((38,89,6,13,12,16),(52,72,5,8,7,9),(83,96,6,10,9,10),
          (93,76,1,7,6,7),(15,77,-3,8,7,5),(21,68,-3,5,5,4),
          (188,133,2,17,14,27),(206,127,3,14,12,15),(173,128,1,9,9,10),
          (160,110,-3,11,8,8),(152,101,-3,5,4,4),
          (126,65,-3,9,8,5),(116,63,-3,5,3,3),(133,55,-3,3,2,2))


def finishes():
    from textiles import write_model_texture,write_vmt,uv,mix,gauss,sm,sat
    x,y = uv(256,64)
    tones = [[.985,1.,1.025],[.90,1.,1.065],[1.035,1.,.945],[.736,1.,.035],
             [.662,.838,.193],[.408,.531,.149],[.865,.946,1.],[.95,.969,1.]]
    write_model_texture('pb_enamel',255*x[...,None]*np.asarray(tones)[np.int32(y*8)],
                        clamp=True,plus={'$color2':'[1.23 1.24 1.25]'})
    write_vmt('models/greenline/pb_horizon','UnlitGeneric',{
        '$basetexture':'models/greenline/pv_sky','$model':1,'$nocull':1,'$color2':'[1.30 1.31 1.32]'})
    x,y = uv(512,256)
    gap = np.minimum.reduce([240*x,240*(1-x),94*y,94*(1-y),*(abs(240*x-v) for v in DIVIDERS)])
    rim = gauss(gap/3.5)
    ray = x+.31*y
    flash = sm(.62,.632,ray)*sm(.81,.645,ray)*sm(.86,.06,y)
    tint = mix((137,218,191),(250,255,255),sat(.23+flash+.6*rim))
    alpha = 12.+52.*rim+29.*flash
    write_model_texture('pb_optic',np.dstack((tint,alpha)),clamp=True,plus={
        '$translucent':1,'$envmap':'greenline/gl_atrium','$envmaptint':'[.074 .083 .075]'})


def framing(sash,pane):
    def ring(inset,d):
        return np.array([[x,d,z] for x,z in (
            (inset,inset),(240-inset,inset),(240-inset,94-inset),(inset,94-inset))])
    edges = [(-2.2,-.04),(-1.6,-.36),(-.6,-.36),(.1,-.28),(.1,-.19),
             (.7,-.22),(1.6,-.22),(1.6,1.32),(2.14,1.32),(2.14,4.9)]
    for j,value in enumerate((154,219,192,132,88,48,59,39,65)):
        a,b = ring(*edges[j]),ring(*edges[j+1])
        for k,g in enumerate((1.1,.95,.79,1.02)):
            line = [k,(k+1)%4]
            swatch(sash,[a[line],b[line]],value*g,1 if j>=4 else 0)
    for cx in DIVIDERS:
        solid(sash,(cx-.9,-.1,1.64),(cx+.9,4.7,92.36),46,1)
        solid(sash,(cx-.71,-.22,1.66),(cx+.71,-.08,92.34),59,1)
        solid(sash,(cx-.70,-.235,1.66),(cx-.55,-.21,92.34),98,1)
    panel(pane,'pb_optic',[[(x,2.,z) for x in (2.,238.)] for z in (2.,92.)])


def enclosure(m):
    from textiles import uv,sm,mix,gauss,write_model_texture
    # The glazed ceiling and rear opening use a continuous view of the
    # actual city panorama. The closed ends never reveal the brush void.
    def sky(grid):
        p = np.asarray(grid)
        x,y,z = np.moveaxis(p,2,0)
        azi = np.arctan2(x-120,y+135.)*1.35+.28
        slope = .038+1.23*(z-10.)/np.hypot(x-120,y+135.)
        # Keep every spire on the vertical face. The horizon stays fixed at
        # the wall coping, with only clear sky crossing the roof junction.
        slope += .169*np.clip((z-39.)/(HIGH-39.),0.,1.)**1.65
        m.grid('pb_horizon',p,np.stack([.5+azi/3.84,1.-slope/.96],axis=-1))
    xs,ys,zs = np.linspace(LEFT,RIGHT,20),np.linspace(0,FAR,17),np.linspace(-14,HIGH,9)
    sky([[(x,FAR,z) for x in xs] for z in zs])
    sky([[(x,y,HIGH) for x in xs] for y in ys])
    for a,b,l,h in ((LEFT,0.,-14,HIGH),(240.,RIGHT,-14,HIGH),
                    (0.,240.,94.,HIGH),(0.,240.,-14.,0.)):
        swatch(m,[[(x,.35,z) for x in (a,b)] for z in (l,h)],175)
    for i,(a,b,top) in enumerate(((LEFT,RIGHT,40.),(.1,FAR,HIGH),(.1,FAR,HIGH))):
        u,v = uv(512,128 if i==0 else 256)
        x,z = a+(b-a)*u,top-(top+6.)*v
        if i==0:
            pts = [[(x,FAR-4.,h) for x in (a,b)] for h in (-6.,top)]
            solid(m,(a,FAR-5.,top-2.),(b,FAR-.5,top+.2),223,2)
            direct = .28+.3*sm(104.,110.,x-.37*z)
        else:
            cx = LEFT if i==1 else RIGHT
            pts = [[(cx,y,h) for y in (a,b)] for h in (-6.,top)]
            direct = sm(50.,56.,z+.40*x)*(.31 if i==1 else 1.)
            # Keep the end caps behind the painted wall. Flush caps
            # sparkle above both frame corners from a low camera.
            solid(m,(cx-1.,1.,99.),(cx+1.,FAR,106.),204,2)
        ao = .98-.19*gauss((z+3.)/8.)-.15*gauss((z-top+2.)/3.)
        ao -= .13*gauss((x-a)/9.)+.12*gauss((x-b)/9.)
        ao -= .079*gauss(((x+2.)%64-2.)/.42)
        wall = mix((170,188,207),(248,238,216),direct)
        band = mix((123,167,15),(190,226,24),direct)
        paint = mix(wall,band,(z>=19.)&(z<=29.))
        key = 'pb_lining'+str(i)
        write_model_texture(key,paint*ao[...,None],clamp=True,plus={'$color2':'[1.24 1.25 1.26]'})
        panel(m,key,pts)
    for x in (LEFT+3.,RIGHT-3.):
        solid(m,(x-2.5,194.,-3.),(x+2.5,201.,107.),201)
    for y in (16.,70.,124.,178.):
        solid(m,(LEFT,y-1.6,104.),(RIGHT,y+1.6,107.8),221)
    swatch(m,[[(x,y,-14.) for x in (LEFT,RIGHT)] for y in (0.,FAR)],112,6)


def stone(m,casts,row,seed):
    # Rounded but faceted basalt. A flatter upper surface faces the light
    # and a darker wet foot meets the soft contact ring on the water.
    x,y,z,rx,ry,h = row
    rng = np.random.default_rng(seed)
    points = []
    for t,r,n in ((-.4,.80,7),(.16,1.,8),(.74,.8,6),(1.,.46,5)):
        for angle in np.arange(n)*math.tau/n+t*.52:
            gain = r*rng.uniform(.85,1.11)
            points.append((x+rx*(gain*math.cos(angle)-.26*t),
                           y+ry*(gain*math.sin(angle)+.14*t),
                           z+h*(t+rng.uniform(-.11,.07))))
    points = np.asarray(points)
    hull = ConvexHull(points)
    for ids,eq in zip(hull.simplices,hull.equations):
        a,b,c = points[ids]
        value = 96.+max(0.,np.dot(eq[:3],SUN))*98.+eq[2]*28.
        value += rng.uniform(-9.,9.)
        value *= .76+.28*np.clip((np.mean([a[2],b[2],c[2]])-z)/h,0.,1.)
        swatch(m,[[a,b],[(a+c)*.5,c]],value,2 if value>135 else 6)
        casts.append(points[ids])


def mask(casts,bounds,shape,height,reflection=False,blur=2.):
    # Bake soft solar silhouettes or a rippled reflection as seen from the
    # center of the corridor. The shadow triangles are the pine's actual hulls.
    a,b,c,d = bounds
    h,w = shape
    image = Image.new('L',(w,h))
    dr = ImageDraw.Draw(image)
    for tri in casts:
        v = np.asarray(tri)
        if np.max(v[:,2])<=height:
            continue
        if reflection:
            eye = np.array([120.,-140.,42.])
            p = eye + (v-eye)*((eye[2]-height)/(eye[2]+v[:,2:]-2*height))
        else:
            p = v - SUN*np.maximum(0.,v[:,2:]-height)/SUN[2]
        x = w*(p[:,0]-a)/(b-a)
        y = h*(d-p[:,1])/(d-c)
        dr.polygon(list(zip(x,y)),fill=255)
    return np.asarray(image.filter(ImageFilter.GaussianBlur(blur)),float)/255.


def island(m,casts,row,index):
    from textiles import uv,sm,mix,fbm,gauss,sat,write_model_texture
    x,y,rx,ry,h = row
    u,v = uv(256,256)
    box = (x-1.25*rx,x+1.25*rx,y-1.25*ry,y+1.25*ry)
    xx = box[0]+u*2.5*rx
    yy = box[3]-v*2.5*ry
    flecks = fbm(u,v,n=17,m=14,layers=4,p=.71,seed=68+index)
    tex = mix((53,86,5),(178,212,37),sat(.49+flecks*.36))
    shade = mask(casts,box,u.shape,h,blur=2.2)
    ao = .96-.39*shade
    if index==0:
        ao -= .45*gauss(np.hypot(xx-x,yy-y)/6.)
    for sx,sy,sz,a,b,_ in STONES:
        ao *= 1.-.63*gauss((xx-sx)/a)*gauss((yy-sy)/b)
    key = 'pb_moss'+str(index)
    write_model_texture(key,tex*ao[...,None],clamp=True,plus={'$color2':'[1.22 1.24 1.08]'})
    t = np.linspace(0,math.tau,41)
    edge = 1.+.093*np.sin(t*3)+.052*np.sin(t*7+1.35)+.035*np.cos(t*11)
    rows = []
    for frac,dz in ((.002,0),(.28,0),(.59,-1.),(.78,-2.),(.96,-5.),(1.,-9.),(.95,-18.)):
        r = frac*(1.+(edge-1.)*frac)
        zz = h+dz+.45*frac*np.sin(6*t+1.)
        rows.append(np.column_stack([x+rx*r*np.cos(t),y+ry*r*np.sin(t),zz]))
    p = np.asarray(rows)
    uv = np.stack([(p[...,0]-box[0])/(rx*2.5),(box[3]-p[...,1])/(ry*2.5)],-1)
    m.grid(key,p,uv,loop=True)
    for a,b in zip(p,p[1:]):
        for j in range(len(t)-1):
            casts.extend(([a[j],a[j+1],b[j+1]],[a[j],b[j+1],b[j]]))


def rushes(m):
    from textiles import uv,mix,write_model_texture
    u,v = uv(64,128)
    grass = mix((50,96,10),(207,230,51),1.-v)
    grass *= (1.-.25*u)[...,None]
    write_model_texture('pb_rush',grass,clamp=True,plus={'$color2':'[1.13 1.16 1.07]'})
    rng = random.Random(648)
    for x,y,z,r in ((24,96,3,10),(47,81,5,11),(64,74,6,9),(78,78,6,8),
                    (93,87,5,13),(36,73,3,8),(169,135,2,8),(209,119,2,10)):
        for _ in range(34):
            a = rng.uniform(0.,math.tau)
            direction = np.array([math.cos(a),math.sin(a),0.])
            origin = [x,y,z-3]+direction*rng.uniform(0.,3.4)
            t = np.array([0.,.33,.68,.89,1.])
            center = origin+t[:,None]*[0.,0.,rng.uniform(.7,1.52)*r]+t[:,None]**2*direction*rng.uniform(2.,7.)
            across = np.cross(direction,[0.,0.,1.])*rng.uniform(.27,.75)
            blade = center[:,None,:]+np.array([-across,across])*(1.-.98*t[:,None,None])
            m.grid('pb_rush',blade,np.stack(np.meshgrid([.06,.94],.985-t*rng.uniform(.65,.97)),-1))


def pool(m,casts):
    from textiles import uv,sm,mix,gauss,sat,fbm,write_model_texture
    from scipy.ndimage import map_coordinates
    u,v = uv(1024,512)
    bounds = (LEFT,RIGHT,0.,FAR)
    x,y = LEFT+(RIGHT-LEFT)*u,(1.-v)*FAR
    a = fbm(u,v,n=19,m=96,layers=4,p=.53,seed=182)
    b = fbm(u,v,n=35,m=182,layers=3,p=.52,seed=71)
    wave = y+1.6*a+.74*b
    pond = mix((45,121,130),(168,221,225),sat(.23+.6*y/FAR+.09*a))
    reflected = mask(casts,bounds,u.shape,WATER,reflection=True,blur=2.2)
    reflected = map_coordinates(reflected,[(FAR-wave)*512/FAR,u*1024+1.5*b],order=1,mode='nearest')
    pond = mix(pond,(35,73,58),.39*reflected)
    glint = .56*sm(.94,1.38,b)+.30*gauss((wave-151.)/10.)
    pond = mix(pond,(241,253,255),sat(glint))
    shade = mask(casts,bounds,u.shape,WATER,blur=3.1)
    gain = 1.-.38*shade
    gain -= .23*gauss((y-199.)/13.)+.10*gauss(y/14.)
    for sx,sy,rx,ry,h in ISLANDS:
        d = np.hypot((x-sx)/rx,(wave-sy)/ry)
        gain *= 1.-.41*gauss((d-1.)/.27)
        gain += .13*gauss((d-1.11)/.06)
    for sx,sy,sz,rx,ry,h in STONES:
        if sz>0:continue
        d = np.hypot((x-sx)/rx,(wave-sy)/ry)
        gain *= 1.-.42*gauss(d/1.26)
        gain += .38*gauss((d-1.10)/.12)
    write_model_texture('pb_pool',pond*gain[...,None],clamp=True,plus={'$color2':'[1.18 1.23 1.24]'})
    panel(m,'pb_pool',[[(x,y,WATER) for x in (LEFT,RIGHT)] for y in (0.,FAR)])


def geometry():
    from mesh import Mesh
    import pine
    class Fitted(Mesh):
        def grid(self,mat,p,uv,*args,**kwargs):
            if mat=='pf_finish':
                mat='pb_enamel'
            super().grid(mat,np.asarray(p,float)+[-120.,5.,-47.],uv,*args,**kwargs)
    finishes()
    pine.materials()
    parts = [Fitted('pb_'+key) for key in ('sash','glass','pine','poolside')]
    sash,pane,tree,garden = parts
    framing(sash,pane)
    enclosure(garden)
    casts = list(pine.draw(tree,lambda p:p))
    for i,row in enumerate(STONES):
        stone(garden,casts,row,65+i)
    for i,row in enumerate(ISLANDS):
        island(garden,casts,row,i)
    rushes(garden)
    pool(garden,casts)
    u,d,h = np.moveaxis(np.asarray(casts),-1,0)
    return parts,np.stack([1664.+d,1560.-u,508.+h],-1)


def compile_mesh(piece):
    from mesh import SRC
    stats = piece.finish()
    cmd = [str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(piece.name+'.qc'))]
    job = subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                         creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log = (job.stdout+job.stderr).decode('utf-8','replace')
    (SRC/(piece.name+'.txt')).write_text(log)
    if job.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-2400:])
    rel = 'models/greenline/'+piece.name+'.mdl'
    check_mdl(rel,lambda key:(TEMP/'tf'/key).read_bytes(),lambda key:(TEMP/'tf'/key).is_file())
    compiled = model(TEMP/'tf'/rel)
    assert np.isfinite(compiled).all() and len(compiled)
    print(piece.name,stats['n'],'triangles,',len(compiled),'compiled',flush=True)
    return place(compiled,PIVOT,ANGLES)


def verify(stock,lo,hi):
    s = Atlas(stock)
    inside = ((s.high[:,0]>1664.1)&(s.low[:,0]<1884.)&(s.high[:,1]>1302.)
              &(s.low[:,1]<1578.)&(s.high[:,2]>482.)&(s.low[:,2]<620.))
    assert not np.any(inside & ~np.char.startswith(s.skins,'tools'))
    data = stock.lumps[4]
    panes = json.loads((HERE/'panes.json').read_text())
    for item,flip in zip(panes,(np.ones(3),BLU)):
        rect = np.sort(np.array([item['min'],item['max']])*flip,axis=0)
        assert np.allclose(rect,[[1664.,1320.,508.],[1664.,1560.,602.]])
        face, = item['faces']
        assert np.all(s.low[face]<=rect[0]+.01) and np.all(s.high[face]>=rect[1]-.01)
        assert s.model[face]==0 and s.nrm[face,0]<-.999
        bounds = np.sort((np.stack((lo,hi))+PIVOT)*flip,axis=0)
        leaves = prop_leaves(stock,*bounds)
        assert leaves
        targets = {int(stock.leaves[i]['cluster']) for i in leaves}
        for eye in ((1536,1412,542),(1444,1520,542),(1536,1150,542),(1620,1320,545),(1624,1518,530)):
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


def build():
    pieces,casts = geometry()
    posed = [compile_mesh(piece) for piece in pieces]
    assert np.allclose(posed[1][...,0],1666.)
    assert np.min(posed[0][...,0])>1663.6 and np.min(posed[2][...,0])>=1664.
    assert np.min(posed[3][:,:,0].max(axis=1))>1664.25
    world = np.concatenate(posed).reshape(-1,3)
    print('world bounds',world.min(0),world.max(0))
    assert np.all(world>=[1663.55,1304.,487.]) and np.all(world<=[1874.,1576.,616.1])
    lo = np.floor(np.minimum(world.min(0)-PIVOT,0.)-.5)
    hi = np.ceil(np.maximum(world.max(0)-PIVOT,0.)+.5)
    verify(VMap(TEMP.parent/'stock.bsp'),lo,hi)
    for f in (TEMP/'tf/materials/models/greenline').glob('pb_*.vtf'):
        check_vtf(f.read_bytes(),f.name)
    for f in (TEMP/'tf').rglob('pb_*'):
        if f.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):
            continue
        if f.suffix in ('.mdl','.vvd','.vtx') and f.name.partition('.')[0] not in {m.name for m in pieces}:
            continue
        out = HERE/f.relative_to(TEMP)
        out.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,out)
    props = [[p.name,PIVOT,ANGLES,lo.tolist(),hi.tolist()] for p in pieces]
    (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n')
    red = np.concatenate((posed[0],casts))
    np.save(HERE/'casters.npy',np.concatenate((red,red*BLU)).astype('f'))


if __name__ == '__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    build()
