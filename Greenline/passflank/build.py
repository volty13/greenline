r"""Build the glazed bamboo terrace behind the end wall of the flank hall.

Run from Greenline with kit\python-portable\python.exe -B passflank\build.py.
All compiler inputs and intermediates stay under build/passages/flank.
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
TEMP = BASE / 'build/passages/flank'
sys.path[:0] = [str(BASE), str(BASE/'kit')]
from room import Atlas, VMap, TF
from props import prop_leaves
from validation.assets import check_mdl, check_vtf
from occlusion.fittings import model, place

# Local (u, depth, h) maps to world (3456+depth, 2576-u, 576+h).
# The pivot is inside the hall, with geometry entirely behind the collision face.
PIVOT = [3450., 2448., 672.]
ANGLES = [0, 180, 0]
BLU = np.array([-1., -1., 1.])
CUT = [6026, 10909]
X0, X1 = -124., 266.
FAR, HIGH = 440., 420.
BEDS = ((50., 65., 82., 59., 26., 1.86),
        (196., 116., 83., 49., 33., 1.96))
LIGHT = np.array([.28, 1., .48])
Z = np.array([0., 0., 1.])


def panel(mesh, mat, points, us=(0., 1.), vs=(1., 0.)):
    mesh.grid(mat, np.asarray(points, float), np.stack(np.meshgrid(us, vs), axis=-1))


def swatch(mesh, points, shade, row=0):
    t = (row + .5)/8
    u = float(np.clip(shade, 2, 254))/255.
    panel(mesh, 'pf_finish', points, (u*.986, u), (t-.01, t+.01))


def solid(mesh, a, b, value, row=0):
    x,y,z = a
    u,v,w = b
    p = np.asarray([[i,j,k] for k in (z,w) for j in (y,v) for i in (x,u)])
    for ix, gain in (([0,1,4,5],1.), ([2,0,6,4],.84), ([1,3,5,7],1.09),
                     ([3,2,7,6],1.08), ([2,3,0,1],.75), ([4,5,6,7],1.24)):
        swatch(mesh, p[ix].reshape(2,2,3), value*gain, row)


def finishes():
    from textiles import write_model_texture, uv, sm, gauss, sat, mix
    x,y = uv(256,64)
    tones = [[.985,1.,1.025], [.87,1.,1.07], [1.035,1.,.945], [.736,1.,.035],
             [.662,.838,.193], [.408,.531,.149], [1.015,.996,.969], [.832,.902,1.]]
    write_model_texture('pf_finish', 255*x[...,None]*np.asarray(tones)[np.int32(y*8)], clamp=True)

    # A single optical layer crosses the three panes. The small reflections at
    # either edge soften at grazing angles. The physical gaskets are opaque.
    x,y = uv(512,256)
    gap = np.minimum.reduce([224*x, 224*(1-x), 140*y, 140*(1-y),
                             abs(224*x-72), abs(224*x-152)])
    rim = gauss(gap/3.6)
    ray = x+.39*y
    flash = sm(.23,.24,ray)*sm(.445,.245,ray)*sm(.94,0.,y)
    flash += sm(.76,.80,ray)*sm(.94,.82,ray)*sm(.71,.03,y)
    tint = mix((177,228,88), (96,192,159), sat(.79*rim+.17*y))
    tint = mix(tint,(247,255,247),sat(.9*flash))
    alpha = 17.+55.*rim+25.*flash
    write_model_texture('pf_pane',np.dstack((tint,alpha)),clamp=True,plus={
        '$translucent':1, '$envmap':'greenline/gl_atrium', '$envmaptint':'[.074 .087 .076]'})

    # Use the actual Process Greenline hyperloop skyline, with a filtered
    # mip chain for the much smaller angular extent when seen from the gate.
    src = (BASE/'midsky/tf/materials/skybox/gl_cirrusrt.vtf').read_bytes()
    w,h = struct.unpack_from('<HH',src,16)
    assert w == h and struct.unpack_from('<I',src,52)[0] == 2
    sky = Image.frombytes('RGB',(w,h),src[-w*h*3:]).crop((0,0,w,h//2))
    sky = sky.resize((1024,512), Image.Resampling.LANCZOS)
    write_model_texture('pf_sky',np.asarray(sky),clamp=True,plus={'$color2':'[1.16 1.18 1.22]'})


def frame(m, glass):
    from textiles import uv, gauss, mix, write_model_texture
    u,v = uv(512,512)
    x,z = 256*u,256*(1-v)
    edge = np.minimum(x,256-x)
    cap = np.minimum(179.+.292*x-z, 174.+np.maximum(0.,x-203)-z+.295*x)
    ao = .944-.11*gauss(edge/8.)-.17*gauss(z/11.)-.22*gauss(cap/17.)
    ao -= .066*gauss((x-128)/.65)*gauss((z-204)/49.)
    ao -= .092*gauss((z-192)/.68)
    d = np.hypot(np.maximum(0,abs(x-128)-114),np.maximum(0,abs(z-94)-72))
    ao += .12*gauss(d/24.)-.12*gauss(d/1.1)
    wall = np.array([218.,223.,231.])*ao[...,None]
    # Continue the exact 604..672 Greenline datum around the two reveals.
    stripe = ((z>=28.)&(z<96.)).astype(float)
    paint = mix(wall, np.array([166.,205.,25.])*ao[...,None], stripe)
    write_model_texture('pf_liner',paint,clamp=True)
    for x0,x1,z0,z1 in ((0,16,24,164),(240,256,24,164),(0,256,0,24),
                        (0,208,164,180.705),(208,256,164,242)):
        end = [180.705,242.] if x0==0 and z0==164 else [242.,256.] if z0==164 else [z1,z1]
        p = np.array([[[x0,0,z0],[x1,0,z0]],[[x0,0,end[0]],[x1,0,end[1]]]])
        m.grid('pf_liner',p,np.stack((p[...,0]/256,1.-p[...,2]/256),axis=-1))

    # White chamfer, dark structural section, a step back to the gasket.
    # The glass sits at x=3458, recessed two units behind the wall plane.
    def ring(inset, depth):
        return np.array([[x,depth,z] for x,z in (
            (16+inset,24+inset),(240-inset,24+inset),
            (240-inset,164-inset),(16+inset,164-inset))])
    edges = [(-3.,-.04),(-2.2,-.54),(-.6,-.54),(.1,-.38),(.1,-.19),
             (.7,-.22),(1.6,-.22),(1.6,1.32),(2.14,1.32),(2.14,5.1)]
    for j,value in enumerate((190,235,200,132,88,48,59,39,65)):
        a,b = ring(*edges[j]),ring(*edges[j+1])
        for k,g in enumerate((1.1,.95,.79,1.02)):
            line = [k,(k+1)%4]
            swatch(m,[a[line],b[line]],value*g,1 if j>=4 else 0)
    for cx in (88.,168.):
        solid(m,(cx-1.26,-.1,25.64),(cx+1.26,4.7,162.36),52,1)
        solid(m,(cx-.99,-.22,25.66),(cx+.99,-.08,162.34),66,1)
        solid(m,(cx+.73,-.235,25.66),(cx+.97,-.21,162.34),109,1)
    panel(glass,'pf_pane',[[(x,2.,z) for x in (18.,238.)] for z in (26.,162.)])


def skyline(m):
    # A continuous perspective mapping around all three walls and the lid.
    # Around the edge of the opening the view travels along the side walls
    # before it can hit the far plane. No physical openings into the void.
    def fill(rows):
        p = np.asarray(rows)
        x,y,z = np.moveaxis(p,2,0)
        u = .495 + .485*np.tanh(1.71*np.arctan2(x-134.,y+224.))
        v = .85 - 3.38*(z-42.)/(y+490.)
        v = np.where(v<.08, .08*np.exp(v/.08-1.), v)
        m.grid('pf_sky',p,np.stack([u,v],-1))
    xs,ys,zs = np.linspace(X0,X1,17),np.linspace(0,FAR,17),np.linspace(0,HIGH,9)
    for x in (X0,X1):
        fill([[(x,y,z) for y in ys] for z in zs])
    fill([[(x,FAR,z) for x in xs] for z in zs])
    fill([[(x,y,HIGH) for x in xs] for y in ys])
    # Back side of the near facade visible only at acute angles.
    for a,b in ((X0,16.), (240.,X1)):
        swatch(m,[[(x,.5,z) for x in (a,b)] for z in (0,HIGH)],202)
    swatch(m,[[(x,.5,z) for x in (16.,240.)] for z in (164.,HIGH)],212)
    swatch(m,[[(x,.5,z) for x in (16.,240.)] for z in (0.,24.)],166)


def foliage(m, casters):
    from passglass.build import planting
    from passglass.court import GROUPS
    # The same jointed stalks, folded blades and leaf tones as the last point.
    # Stagger the groves by 51 units in depth to allow generous parallax.
    for i,(cx,cy,w,d,rise,scale) in enumerate(BEDS):
        def place_plant(p):
            return (np.asarray(p)-[24.,30.,16.])*[scale,scale,scale]+[cx,cy,rise]
        class Stand:
            def grid(self,mat,p,uv):
                q = place_plant(p)
                uv = np.array(uv,copy=True)
                if mat=='gd_blade' and q[...,2].mean()>93 and uv[...,1].max()<.75:
                    uv[...,1] += .125
                m.grid(mat,q,uv)
        for group in range(2):
            # Second, shorter grouping at the opposite edge of each bed.
            offset = 0. if group==0 else (20. if i==0 else -26.)
            scale *= 1. if group==0 else (.78 if i==0 else .72)
            cx += offset
            cy += 0. if group==0 else -10.
            leaves = []
            planting(Stand(), leaves, 126+i+group*11, *GROUPS[(i+group)%2])
            casters.extend(place_plant(p) for p in leaves)


def boulder(m, casters, p, sizes, seed):
    rng = np.random.default_rng(seed)
    # A skewed, faceted limestone mass with a distinct crown and a wide foot.
    points = []
    for z,rad,count,offset in ((-.36,.83,7,.13),(.31,1.,8,.22),(.73,.65,6,.51),(.98,.34,4,.9)):
        for t in np.arange(count)*math.tau/count + offset:
            r = rad*rng.uniform(.87,1.08)
            points.append((r*math.cos(t)-.24*z,r*math.sin(t)+.14*z,z+rng.uniform(-.13,.09)))
    points = np.asarray(points)*sizes+p
    hull = ConvexHull(points)
    for ids,eq in zip(hull.simplices,hull.equations):
        a,b,c = points[ids]
        # Split each facet into two real triangles to preserve flat shading.
        shade = 181+max(0.,np.dot(eq[:3],LIGHT))*68
        shade += rng.uniform(-9.,9.)
        shade *= .82+.21*np.clip((np.mean([a[2],b[2],c[2]])-p[2])/sizes[2],0.,1.)
        swatch(m,[[a,b],[(a+c)*.5,c]],shade,2 if shade>189 else 6)
        casters.append(np.array([a,b,c]))


ROCKS = ((112,84,21,17,14,24),(122,76,21,11,8,11),(100,68,21,7,9,10),
         (139,117,21,11,9,16),(222,60,21,13,9,11),(234,68,21,9,10,15),
         (132,65,21,4,3,3),(139,69,21,2.4,2,2),(147,90,21,5,4,4),
         (115,61,21,6,5,5),(228,48,21,4,4,4),(207,61,21,6,5,4))


def gardens(m, casters):
    from textiles import uv, gauss, sat, fbm, mix, write_model_texture
    rng = random.Random(214)
    # One low gravel terrace and two raised porcelain troughs. Narrow shadow
    # lines under each lip keep their walls readable from the far shutter.
    for idx,(x,y,width,depth,top) in enumerate(
            [(127.,99.,254.,160.,21.)]+[b[:5] for b in BEDS]):
        a,b = x-width/2, y-depth/2
        e,f = x+width/2, y+depth/2
        low = 20. if idx else 0.
        solid(m,(a,b,low),(e,f,top-1.6),195)
        solid(m,(a-.26,b-.26,top-1.65),(e+.26,f+.26,top-.24),226,2)
        solid(m,(a+1,b+1,top-.34),(e-1,f-1,top),133,2)
        u,v = uv(256 if idx else 512,128 if idx else 256)
        xx = a+1.4+(width-2.8)*u
        yy = f-1.4-(depth-2.8)*v
        sun = .93+.12*sat((xx-yy*.21-13.)/24.)
        edge = np.minimum.reduce([xx-a, e-xx, yy-b, f-yy])
        ao = 1.-.39*gauss(edge/2.5)
        if idx:
            ao -= .55*gauss((xx-x)/14.)*gauss((yy-y)/6.)
        else:
            for cx,cy,z,rx,ry,h in ROCKS:
                ao *= 1.-.65*gauss((xx-cx)/rx)*gauss((yy-cy)/ry)
            for cx,cy,w,d,*rest in BEDS:
                ao *= 1.-.38*gauss(np.maximum(0,abs(xx-cx)-w/2)/4.)*gauss(np.maximum(0,abs(yy-cy)-d/2)/4.)
        speck = fbm(u,v,n=12,m=7,layers=4,p=.68,seed=610+idx)
        tex = mix((44,83,19),(180,207,54),sat(.51+.42*speck))
        mat = 'pf_moss'+str(idx)
        shade = shadow(casters, (a+1.4,e-1.4,b+1.4,f-1.4),top, u.shape)
        write_model_texture(mat,tex*(ao*sun*(1.-.39*shade))[...,None],clamp=True)
        panel(m,mat,[[(i,j,top+.035) for i in (a+1.4,e-1.4)] for j in (b+1.4,f-1.4)])

    # Short clusters at the feet of the stones; each tapered blade has a
    # different pitch, a darker base and a curved, backlit tip.
    for xx,yy,z,r in ((82,59,21,8),(110,65,21,6),(137,85,21,9),(157,78,21,6),
                      (198,73,21,8),(54,34,21,5),(21,42,26,4),(36,84,26,4),
                      (181,103,33,5),(222,123,33,6)):
        for _ in range(28):
            angle = rng.random()*math.tau
            along = np.array([math.cos(angle),math.sin(angle),0])
            p = np.array([xx,yy,z-.28])+along*rng.random()*r
            side = np.cross(along,Z)*rng.uniform(.24,.56)
            bend = along*rng.uniform(1.,5.)
            lift = Z*rng.uniform(r*.7,r*2.)
            t = np.array([0.,.52,.84,1.])
            center = p+t[:,None]*lift+t[:,None]**2*bend
            blade = center[:,None,:]+np.array([-side,side])*(1.-.97*t[:,None,None])
            tone = rng.choice((2,3,4,5))
            m.grid('gd_blade',blade,np.stack(np.meshgrid([.06,.94],(tone+.97-.90*t)/8.),axis=-1))


def shadow(faces, bounds, height, shape):
    a,e,b,f = bounds
    h,w = shape
    image = Image.new('L',(2*w,2*h))
    draw = ImageDraw.Draw(image)
    for p in faces:
        if p[:,2].max()<=height:
            continue
        proj = p - np.maximum(0,p[:,2:]-height)*LIGHT/LIGHT[2]
        x = (proj[:,0]-a)*(2*w)/(e-a)
        y = (f-proj[:,1])*(2*h)/(f-b)
        draw.polygon(list(zip(x,y)),fill=255)
    def soft(r):
        blur = image.filter(ImageFilter.GaussianBlur(radius=r))
        return np.asarray(blur.resize((w,h),Image.Resampling.BOX),float)/255.
    return .66*soft(1.7)+.34*soft(6.6)


def terrace(m, casters):
    from textiles import uv, gauss, sat, sm, mix, write_model_texture
    # The rear curb deliberately falls below the skyline horizon. It overlaps
    # both side returns, keeping the exterior fully closed at oblique angles.
    u,v = uv(256,128)
    for i,(a,b,top) in enumerate(((X0,-4.,134.),(-4.,X1,50.),(0.,205.,100.),(0.,205.,100.))):
        x = a+(b-a)*u
        z = (1-v)*top
        if i<2:
            pts = [[(x,205.,h) for x in (a,b)] for h in (0.,top)]
            solid(m,(a,204.1,top-2.),(b,213.,top+.15),231,2)
            lit = .7*sm(-27.,-23.,x+.71*z-126.)+.15
            stripe = (z>top-18.)&(z<top-6.)
        else:
            cx = X0+1. if i==2 else X1-1.
            pts = [[(cx,y,h) for y in (a,b)] for h in (0.,top)]
            solid(m,(cx-1.66,0.,98.),(cx+1.66,206.,100.3),233,2)
            lit = sm(27.,31.,z+x*.45-58.) if i==3 else sm(9.,14.,z-.42*x)
            stripe = (z>59.)&(z<80.)
        # A cool reveal under the parapet coping, warm sky bounce above
        # the gravel and a tapered light cut across the far terrace.
        relief = .975-.17*gauss(z/12.)-.19*gauss((top-z-2.)/2.)
        relief -= .13*gauss((x-a)/9.)+.08*gauss((b-x)/6.)
        relief -= .086*gauss((((x+3.)%64)-3.)/.48)
        wall = mix((177,190,207),(255,245,219),lit)
        color = mix(wall,mix((132,174,21),(205,235,16),lit),stripe)
        mat = 'pf_retaining'+str(i)
        write_model_texture(mat,color*relief[...,None],clamp=True)
        panel(m,mat,pts)
    # End reveal where the long parapet steps down below the sightline.
    swatch(m,[[(-4.,y,h) for y in (205.,213.)] for h in (50.,133.)],184)

    # Overhead sun-breakers and two pale uprights give the open sky a
    # foreground layer when seen from low on the approach.
    for x in (-34.,248.):
        solid(m,(x-3,174.,0.),(x+3,181.,216.),201)
        solid(m,(x-3.1,173.7,98.),(x+3.1,181.1,112.),224,3)
        solid(m,(x-3,0.,205.),(x+3,181.,216.),213)
    for y in (28.,78.,128.,178.):
        solid(m,(-45.,y-2.2,215.9),(257.,y+2.2,222.),227)

    u,v = uv(512,256)
    x = X0+(X1-X0)*u
    y = (1-v)*206.
    shade = shadow(casters,(X0,X1,0.,206.),0,u.shape)
    light = sm(-38.,-28.,x-.28*y)
    ao = .98-.19*gauss((y-205)/16.)-.17*gauss(y/14.)
    ao -= .21*gauss(np.maximum(0,abs(x-127)-127)/6.)*gauss(np.maximum(0,abs(y-99)-80)/8.)
    tex = mix((177,190,205),(255,246,217), light*(1.-shade))
    tex *= (ao-.16*gauss((x+1.)%64-1)-.11*gauss((y+1.)%64-1))[...,None]
    write_model_texture('pf_stone',tex,clamp=True)
    panel(m,'pf_stone',[[(x,y,0.) for x in (X0,X1)] for y in (0.,206.)])
    swatch(m,[[(x,y,0.) for x in (X0,X1)] for y in (206.,FAR)],197)


def compile_model(piece):
    from mesh import SRC
    stats = piece.finish()
    cmd = [str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(piece.name+'.qc'))]
    job = subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                         creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log = (job.stdout+job.stderr).decode('utf-8','replace')
    (SRC/(piece.name+'.txt')).write_text(log)
    if job.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-2400:])
    def lookup(key):
        for root in (TEMP/'tf',BASE/'garden/tf'):
            if (root/key).is_file():
                return root/key
        raise FileNotFoundError(key)
    rel = 'models/greenline/'+piece.name+'.mdl'
    check_mdl(rel,lambda key:lookup(key).read_bytes(),lambda key:lookup(key).is_file())
    compiled = model(lookup(rel))
    assert np.isfinite(compiled).all() and len(compiled)
    print(piece.name,stats['n'],'triangles,',len(compiled),'compiled',flush=True)
    return place(compiled,PIVOT,ANGLES)


def geometry():
    from mesh import Mesh
    class Fitted(Mesh):
        def grid(self,mat,p,uv,*args,**kwargs):
            super().grid(mat,np.asarray(p,float)+[-128.,6.,-96.],uv,*args,**kwargs)
    finishes()
    metal = Fitted('pf_sash')
    pane = Fitted('pf_glass')
    garden = Fitted('pf_grove')
    frame(metal,pane)
    skyline(garden)
    casters = []
    foliage(garden,casters)
    for i,(x,y,z,rx,ry,h) in enumerate(ROCKS):
        boulder(garden,casters,(x,y,z),(rx,ry,h),56+i)
    gardens(garden,casters)
    terrace(garden,casters)
    return metal, pane, garden


def build(stock):
    atlas = Atlas(stock)
    for face in CUT:
        assert np.allclose(atlas.low[face],(3456.,2320.,576.))
        assert np.allclose(atlas.high[face],(3456.,2576.,832.))
        assert atlas.model[face] == 0 and atlas.nrm[face,0] < -.999
    items = []
    parts = geometry()
    posed = [compile_model(piece) for piece in parts]
    # The fully opaque perimeter and the mullions are the only shadow casters
    # fed back into the corridor bake. Keep the sky and glass out of that BVH.
    frame_triangles = np.concatenate((posed[0],posed[0]*BLU)).astype('f')
    glass = posed[1].reshape(-1,3)
    assert np.allclose(glass[:,0],3458.)
    assert np.allclose(glass.min(0),(3458.,2338.,602.))
    assert np.allclose(glass.max(0),(3458.,2558.,738.))
    grove = posed[2].reshape(-1,3)
    assert np.all(grove>=[3455.99,2305.,568.]) and np.all(grove<=[3897.,2703.,1000.])
    assert np.min(posed[0][...,0]) > 3455.4
    # Shared model bounds include the pivot six units inside the hall, keeping
    # even the recessed garden in the doorway's visibility set on both teams.
    world = np.concatenate(posed).reshape(-1,3)
    lo = np.floor(np.minimum(world.min(0)-PIVOT,0.)-.5)
    hi = np.ceil(np.maximum(world.max(0)-PIVOT,0.)+.5)
    for flip in (np.ones(3),BLU):
        box = np.sort((np.stack((lo,hi))+PIVOT)*flip,axis=0)
        leaves = prop_leaves(stock,*box)
        assert leaves
        print('leaves',len(leaves),'bounds',box.tolist())
    for piece in parts:
        items.append([piece.name,PIVOT,ANGLES,lo.tolist(),hi.tolist()])
    for path in (TEMP/'tf/materials/models/greenline').glob('pf_*.vtf'):
        check_vtf(path.read_bytes(),path.name)
    for path in (TEMP/'tf').rglob('pf_*'):
        if path.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):
            continue
        output = HERE/path.relative_to(TEMP)
        output.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(path,output)
    (HERE/'props.json').write_text(json.dumps(items,indent=2)+'\n')
    (HERE/'hide.json').write_text(json.dumps(CUT)+'\n')
    np.save(HERE/'casters.npy',frame_triangles)


if __name__ == '__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    build(VMap(TEMP.parent/'stock.bsp'))
