"""Fit the gallery's native two-light opening to the adjacent satin window.

Run in Greenline/sill using the neighboring kit/python-portable interpreter.
The native frosted pane, its collision and the office behind it are retained.
"""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
import numpy as np
from mesh import Mesh, compile_one, unit, vertex
from source_map import VMap
from props import prop_leaves
from textiles import uv,vtf,write_vmt,MODEL

LABEL='si_gallery'
MATERIAL='si_alloy'
ORIGIN=np.array([2944.,256.,664.])

def satin():
    # Independent satin-steel lookup, with a warm catch edge and neutral
    # recessed returns. Keep the narrow reflected stripes through all mips.
    u,v=uv(256,16)
    a=(u[...,None]*255.)*np.ones(3)+(v[...,None]-.5)*[4.,0.,-21.]
    key=MODEL+MATERIAL
    vtf(key,a,clamp=True,mip=False)
    write_vmt(key,'UnlitGeneric',{'$basetexture':key,'$model':1,'$nocull':1})

def studio(pts):
    p=np.asarray(pts,float)
    return p[...,[1,0,2]]*[1.,-1.,1.]

def sheet(m,p,t):
    t=np.asarray(t,float)
    tex=np.stack([t/255.,np.full_like(t,.64)],axis=-1)
    m.grid(MATERIAL,studio(p),tex)

def cap(m,p,c):
    # Fan the convex ends of the rolled sill. No coplanar filler polygons.
    p=studio(p)
    center=p.mean(axis=0)
    m.pos.append(center)
    for a,b in zip(p,np.roll(p,-1,axis=0)):
        n=unit(np.cross(a-center,b-center))
        m.tri.append(MATERIAL+'\n'+''.join(vertex(v,n,(c/255.,.64)) for v in (a,b,center)))

def frame():
    m=Mesh(LABEL)
    # Half-width, half-height, depth, then four lighting values. Both
    # stock glazed walls end at Y=256. RED glass is 4u inside, BLU 8u.
    # The inward wrap runs the full 16u so neither room sees a dark edge.
    section=[
        (171.70,35.70,-16.08,170,155,134,157),
        (171.70,35.70, -8.35,166,152,125,149),
        (171.70,35.70, -4.25,189,162,136,157),
        (171.70,35.70,  -.06,232,206,171,199),
        (171.95,35.92,   .46,244,235,207,230),
        (172.15,36.10,   .65,237,227,218,226),
        (173.67,37.31,   .65,215,209,204,205),
        (173.94,37.53,   .39,184,177,210,182),
        (174.12,37.65,  -.14,160,159,169,157)]
    # Each ring is shared at the mitred corners. One face per side avoids
    # smoothing a normal across a right angle or leaving a pinhole.
    rings=np.array([[(-x,y,-z),(x,y,-z),(x,y,z),(-x,y,z)]
                    for x,z,y,*_ in section])
    for side in range(4):
        shades=np.array([row[3+side] for row in section])
        sheet(m,rings[:,[side,(side+1)%4]],np.repeat(shades[:,None],2,axis=1))
    # The original center post is nine units off the overall midpoint.
    # This fold covers its existing 4u face and both recessed cheeks.
    post=[(-2.31,-16.05,151),(-2.31,-4.23,153),(-2.31,.04,196),
          (-2.03,.54,235),(-1.78,.74,224),(1.78,.74,210),
          (2.03,.54,188),(2.31,.04,173),(2.31,-4.23,142),(2.31,-16.05,153)]
    sheet(m,[[(9+x,y,z) for z in (-35.94,35.94)] for x,y,_ in post],
          [[c,c] for _,_,c in post])
    # A shallow return at the head closes the top of the center profile.
    head=[(-.36,35.57,132),(1.16,35.57,165),(1.36,35.92,203),
          (1.36,37.22,219),(.29,37.73,223),(-.36,37.65,173)]
    sill=[(-.34,-35.46,195),(3.68,-35.46,251),(4.39,-36.05,240),
          (4.39,-38.51,214),(3.83,-38.96,164),(-.34,-38.96,119)]
    for contour in (sill,head):
        strip=np.array([[(-174.25,y,z),(174.25,y,z)] for y,z,_ in contour])
        sheet(m,strip,[[c,c] for _,_,c in contour])
        cap(m,strip[:,0],165)
        cap(m,strip[::-1,1],154)
    return m

def build():
    satin()
    m=frame()
    b=m.finish()
    compile_one(LABEL)
    # Undo the SMD input rotation in the source bounds. Static-prop yaw
    # remains zero, so the assembler can rotate the entire fixture for BLU.
    lo,hi=np.asarray(b['lo']),np.asarray(b['hi'])
    a=np.array([-hi[1],lo[0],lo[2]])
    z=np.array([-lo[1],hi[0],hi[2]])
    item=[LABEL,ORIGIN.tolist(),[0,0,0],a.tolist(),z.tolist()]
    vm=VMap()
    for sign in [1,-1]:
        r=np.array([sign,sign,1])
        l,h=(ORIGIN+a)*r,(ORIGIN+z)*r
        refs=prop_leaves(vm,np.minimum(l,h),np.maximum(l,h))
        assert refs
        print('RED' if sign==1 else 'BLU',len(refs),'leaves',np.minimum(l,h),np.maximum(l,h))
    Path('props.json').write_text(json.dumps([item],indent=2))
    print(LABEL,len(m.tri),'triangles')

if __name__=='__main__':build()
