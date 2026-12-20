"""Private generation of the home and forward skylight prefabs for Process F12."""
import ctypes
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
from roofplan import FRAME, SKY, ROOMS, FORWARD, panels, layout, write


def azure():
    # Atmospheric blue with wind-sheared high cloud and a brighter sunward rim.
    u,v = uv(1024,1024)
    sky = mix([36,128,222],[113,188,249],.23*u+.77*v)
    sx = fbm(u,v,4,4,5,.54,328)
    sy = fbm(u,v,6,6,4,.52,142)
    x,y = u+.072*sx,v+.046*sy-.39*u
    air = fbm(x,y,7,18,5,.61,324)
    sky = mix(sky,[225,244,255],.16*sm(.16,1.08,air))
    m = fbm(x,y,6,8,7,.55,384)+.22*fbm(u,v,19,23,5,.54,75)
    vapor = .82*sm(.18,.93,m)+.14*sm(-.06,.62,m)
    puff = mix([198,222,251],[255,254,250],sm(.16,.88,m+.16*sx))
    return mix(sky,puff,vapor)


def soffit(room):
    # Register panel joints with world X and Y in both the flat and raked decks.
    src = HERE.parent/'shell/tf/materials/greenline/gl_ceiling.vtf'
    raw = np.frombuffer(src.read_bytes(),dtype='u1')[-3*1024*1024:].reshape(1024,1024,3)
    u,v = uv(512,1024)
    x = room.low[0]+u*(room.high[0]-room.low[0])
    y = room.low[1]+v*(room.high[1]-room.low[1])
    rgb = np.zeros((*x.shape,3),'f')
    for du in (-.11,.11):
        for dv in (-.11,.11):
            a = np.floor(4*(x+du)).astype(int)%1024
            b = np.floor(4*(y+dv)).astype(int)%1024
            rgb += raw[b,a]*.25

    # Cool bounce under the outer flange. The fine dark contact line keeps
    # the return looking fixed to the roof when viewed from the shutter.
    a,b,c,d = room.well.xy
    dx = np.maximum(0,np.maximum(a-x,x-c))
    dy = np.maximum(0,np.maximum(b-y,y-d))
    dist = np.maximum(dx,dy)
    edge = np.minimum.reduce([x-room.low[0],room.high[0]-x,y-room.low[1],room.high[1]-y])
    rgb *= np.array([.793,.805,.845],'f')
    rgb += gauss(dist/64.)[...,None]*np.array([24,29,33],'f')
    rgb -= np.exp(-abs(dist-7.5)/2.75)[...,None]*np.array([44,42,40],'f')
    rgb -= 15*np.exp(-edge/5.)[...,None]
    if room==FORWARD:
        # The adjacent opal fixture is a separate model over the supply bay.
        # Its spill is baked here because this ceiling replaces the old brush.
        gap = np.hypot(x-2304,np.maximum(abs(y-3016)-45,0))
        light = .72*gauss(gap/13.)+.28*gauss(gap/45.)
        rgb += light[...,None]*np.array([90,72,49],'f')
        vent = np.hypot(x-2183,np.maximum(2961-y,0))
        rgb -= gauss(vent/28.)[...,None]*24.
    return rgb


def materials():
    u,_ = uv(256,8)
    porcelain = color(u,[
        (.0,(48,56,62)),(.21,(72,80,87)),(.33,(103,118,134)),
        (.5,(155,169,184)),(.59,(177,190,207)),(.70,(202,211,228)),
        (.78,(225,231,245)),(.86,(245,246,250)),(.97,(255,254,245))])
    write_model_texture(FRAME,porcelain,plus={'$color2':'[1.13 1.13 1.13]'},clamp=True)
    write_model_texture(SKY,azure(),plus={'$color2':'[1.12 1.12 1.12]'},clamp=True)
    for room in ROOMS:
        write_model_texture('pq_deck_'+room.name,soffit(room),clamp=True)


def prefab(room):
    mesh = Mesh('pq_'+room.name)
    for mat,grid,texcoord in panels(room):
        mesh.grid(mat,grid-room.origin,texcoord)
    mesh.finish()
    compile_one(mesh.name)
    lo = np.floor(np.min(mesh.pos,axis=0)-.125).astype(int)
    hi = np.ceil(np.max(mesh.pos,axis=0)+.125).astype(int)
    # The origin sits in the open room, just beneath the lower lip.
    lo = np.minimum(lo,0)
    hi = np.maximum(hi,0)
    print(mesh.name,len(mesh.tri),'triangles')
    return [mesh.name,room.origin,[0,-90,0],lo.tolist(),hi.tolist()]


def build():
    BASE.mkdir(exist_ok=True)
    shutil.copyfile(HERE.parent/'kit/gameinfo.txt',BASE/'gameinfo.txt')
    layout()
    materials()
    write('props',[prefab(r) for r in ROOMS])


if __name__=='__main__':
    build()
