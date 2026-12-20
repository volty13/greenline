"""Generate and compile a private set of clerestory models for Process F12."""
import ctypes
import json
import os
from pathlib import Path
import shutil
import sys

if os.name=='nt':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE = Path(__file__).resolve().parent
os.chdir(HERE)
sys.path[:0] = [str(HERE),str(HERE.parent/'kit')]

import numpy as np
from mesh import Mesh, BASE, compile_one
from textiles import uv, gauss, sm, mix, color, fbm, write_model_texture
from layout import ROOFS, write_layout
from geometry import FRAME, SKY, bounds, casters, panels, upper


def cloudscape():
    # A thin upper veil and a wind-sheared layer of broken cumulus. Use the
    # azure and warm white of the Greenline sky without repeating any panel.
    u,v = uv(1024,1024)
    sky = mix([49,132,221],[116,187,248],.64*v+.34*u)
    sky += gauss((u-.22)/.24)[...,None]*[8.,6.,3.]
    sw = fbm(u,v,4,4,4,.46,301)
    tw = fbm(u,v,5,4,4,.48,108)
    x,y = u+.08*sw,v+.06*tw+.26*u
    air = fbm(x,y,5,17,5,.57,114)
    sky = mix(sky,[225,244,255],.24*sm(.16,1.08,air))
    thick = fbm(x,y,5,8,7,.54,138)+.22*fbm(u,v,18,24,5,.54,86)
    vapour = .82*sm(.18,.84,thick)+.16*sm(-.06,.62,thick)
    puff = mix([198,222,251],[255,254,250],sm(.16,.88,thick+.12*sw))
    sky = mix(sky,puff,vapour)
    return sky


def deck_surface(roof):
    # Preserve the original porcelain panel pitch and world UVs at each cut.
    src = HERE.parent/'shell/tf/materials/greenline/gl_ceiling.vtf'
    raw = np.frombuffer(src.read_bytes(),dtype='u1')[-3*1024*1024:].reshape(1024,1024,3)
    low,high = bounds(roof)
    w,h = 2**np.ceil(np.log2((high-low)*1.45)).astype(int)
    u,v = uv(w,h)
    x = low[0]+u*(high[0]-low[0])
    y = low[1]+v*(high[1]-low[1])
    rgb = np.zeros((h,w,3),'f')
    for du in (-.11,.11):
        for dv in (-.11,.11):
            a = np.floor(4*(x+du)).astype(int)%1024
            b = np.floor(4*(y+dv)).astype(int)%1024
            rgb += raw[b,a]*.25
    distance = np.full((h,w),np.inf,'f')
    for well in roof.wells:
        a,b,c,d = well.xy
        dx = np.maximum(0,np.maximum(a-x,x-c))
        dy = np.maximum(0,np.maximum(b-y,y-d))
        distance = np.minimum(distance,np.maximum(dx,dy))
    spill = gauss(distance/69.)
    shadow = np.exp(-abs(distance-7.5)/2.75)
    rgb *= np.array([.784,.797,.844],'f')
    rgb += spill[...,None]*np.array([27,31,34],'f')
    rgb -= shadow[...,None]*np.array([44,42,40],'f')
    return rgb


def materials():
    u,_ = uv(256,8)
    porcelain = color(u,[
        (.0,(48,56,62)),(.21,(72,80,87)),(.33,(103,118,134)),
        (.5,(155,169,184)),(.59,(177,190,207)),(.70,(202,211,228)),
        (.78,(225,231,245)),(.86,(245,246,250)),(.97,(255,254,245))])
    write_model_texture(FRAME,porcelain,plus={'$color2':'[1.13 1.13 1.13]'},clamp=True)
    write_model_texture(SKY,cloudscape(),plus={'$color2':'[1.12 1.12 1.12]'},clamp=True)
    for roof in ROOFS:
        write_model_texture('pv_deck_'+roof.name,deck_surface(roof),clamp=True)


def compile_panel(stem,origin,parts):
    model = Mesh('pv_'+stem)
    for material,xyz,texcoord in parts:
        model.grid(material,xyz-origin,texcoord)
    model.finish()
    compile_one(model.name)
    lo = np.floor(np.min(model.pos,axis=0)-.125).astype(int)
    hi = np.ceil(np.max(model.pos,axis=0)+.125).astype(int)
    # Keep the visibility origin just below the aperture. The geometry
    # itself extends into the old roof and the view leaf lies underneath.
    lo = np.minimum(lo,0)
    hi = np.maximum(hi,0)
    print(model.name,len(model.tri),'triangles')
    return [model.name,origin,[0,-90,0],lo.tolist(),hi.tolist()]


def build():
    BASE.mkdir(exist_ok=True)
    shutil.copyfile(HERE.parent/'kit/gameinfo.txt',BASE/'gameinfo.txt')
    write_layout()
    np.save(HERE/'casters.npy',casters(),allow_pickle=False)
    materials()
    props = [compile_panel(r.name,r.origin,panels(r)) for r in ROOFS]
    hall = next(r for r in ROOFS if r.name=='upper')
    patch = [compile_panel('sleeve',(2780,2204,882),upper(hall,True))]
    (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n',encoding='utf8')
    (HERE/'unique.json').write_text(json.dumps(patch,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    build()
