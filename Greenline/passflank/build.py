r"""Build the glazed quiet seating bay behind the end wall of the flank hall.

Run from Greenline with kit\python-portable\python.exe -B passflank\build.py.
All compiler inputs and intermediates stay under build/passages/flank.
"""
from pathlib import Path
import json
import math
import os
import ctypes
import shutil
import subprocess
import sys

if sys.platform == 'win32':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x40)
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
TEMP = BASE / 'build/passages/flank/alcove'
sys.path[:0] = [str(HERE),str(BASE), str(BASE/'kit')]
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
    alpha = 11.+57.*rim+21.*flash
    write_model_texture('pf_pane',np.dstack((tint,alpha)),clamp=True,plus={
        '$translucent':1, '$envmap':'greenline/gl_atrium', '$envmaptint':'[.074 .087 .076]'})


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
    room = Fitted('pf_alcove')
    frame(metal,pane)
    import alcove
    shadows = alcove.interior(room)
    return (metal,pane,room), shadows


def build(stock):
    atlas = Atlas(stock)
    for face in CUT:
        assert np.allclose(atlas.low[face],(3456.,2320.,576.))
        assert np.allclose(atlas.high[face],(3456.,2576.,832.))
        assert atlas.model[face] == 0 and atlas.nrm[face,0] < -.999
    items = []
    parts, shadows = geometry()
    posed = [compile_model(piece) for piece in parts]
    # The aperture in passages/atria.py projects 96 units past the pane.
    # Include the opaque seat and foliage silhouettes in that sun path.
    proxies = np.asarray(shadows)
    proxies = proxies[..., [1,0,2]]*[1.,-1.,1.] + [3456.,2576.,576.]
    frame = np.concatenate((posed[0],proxies))
    frame_triangles = np.concatenate((frame,frame*BLU)).astype('f')
    glass = posed[1].reshape(-1,3)
    assert np.allclose(glass[:,0],3458.)
    assert np.allclose(glass.min(0),(3458.,2338.,602.))
    assert np.allclose(glass.max(0),(3458.,2558.,738.))
    room = posed[2].reshape(-1,3)
    assert np.all(room>=[3455.99,2311.,575.9]) and np.all(room<=[3651.,2585.,746.1])
    assert np.min(posed[0][...,0]) > 3455.4
    # Shared model bounds include the pivot six units inside the hall, keeping
    # even the recessed seating in the doorway's visibility set on both teams.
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
    build(VMap(BASE/'build/passages/stock.bsp'))
