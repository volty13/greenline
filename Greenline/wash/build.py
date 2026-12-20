"""Low-profile wall-washer prototypes for the six prerecorded spots."""
import json, math, sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from mesh import Mesh, compile_one, v3
from textiles import uv, gauss, sm, mix, write_model_texture
from source_map import VMap, np
from props import prop_leaves

# Local X spans the lens. +Y is the outward wall normal and Z is up.
# The model origin is the recorded emitter, just behind the opal slit.
angle=math.radians(38.)
normal=np.array([math.cos(angle),-math.sin(angle)])
tangent=np.array([math.sin(angle),math.cos(angle)])
def edge(r,h):
    return tuple(r*normal+h*tangent)

def materials():
    tint=np.array([
        [78,80,74],[116,116,106],[135,135,125],[155,154,144],
        [168,168,158],[183,181,170],[197,194,183],[220,217,204],
        [244,240,219],[209,207,197],[180,181,176],[162,164,159],
        [123,123,118],[105,106,100],[199,198,181],[219,215,193]
    ],float)
    u,v=uv(256,256)
    a=tint[(v*16).astype(int)]
    rng=np.random.default_rng(515)
    a+=rng.normal(0,.8,u.shape)[...,None]+rng.normal(0,1.5,(256,1,1))
    a+=(gauss((u-.35)/.31)*8.-4.)[...,None]
    write_model_texture('wa_satin',a,clamp=True,plus={'$color2':'[1.42 1.42 1.42]'})
    u,v=uv(256,32)
    mask=sm(0.,.042,np.minimum(u,1.-u))*sm(.0,.21,np.minimum(v,1.-v))
    a=mix([216,207,168],[255,253,235],mask)
    write_model_texture('wa_opal',a,clamp=True,plus={'$color2':'[1.47 1.45 1.35]'})

def quad(m,a,b,c,d,band):
    if band=='lens':
        tex='wa_opal'
        uvw=[[[0,0],[1,0]],[[0,1],[1,1]]]
    else:
        tex='wa_satin'
        h=(band+.5)/16.
        uvw=[[[.01,h],[.99,h]],[[.01,h],[.99,h]]]
    m.grid(tex,[[a,b],[d,c]],uvw)

def sweep(m,xa,xb,profile,bands,cap=None):
    p=np.asarray([[v3(x,*pt) for pt in profile] for x in (xa,xb)])
    for j,k in enumerate(bands):
        j1=(j+1)%len(profile)
        quad(m,p[0,j],p[1,j],p[1,j1],p[0,j1],k)
    if cap is not None:
        # The mounting plate and cheeks are convex even-sided contours.
        # Fan adjacent pairs of triangles with no overlapped cap surfaces.
        for side in p:
            assert len(side)%2==0
            for j in range(1,len(side)-2,2):
                quad(m,side[0],side[j],side[j+1],side[j+2],cap)

def fitting(name,depth):
    m=Mesh(name)
    # Shallow leg keyed into the actual wall or pane. The lens positions are
    # independent of the standoff, including the one recessed gallery corner.
    foot=[(-depth,3.14),(-6.07,3.14),(-6.07,-2.78),(-depth,-2.78)]
    sweep(m,-17.5,17.5,foot,[3,1,2,1],2)
    case=[(-6.66,3.53),(-6.2,3.97),(1.49,3.97),(2.03,3.54),(2.03,1.08),
          (1.84,.77),edge(1.12,1.44),edge(.99,1.28),edge(1.15,1.13),
          edge(1.15,-1.13),edge(.99,-1.28),edge(1.12,-1.44),
          (-.45,-2.74),(-1.06,-3.26),(-6.21,-3.26),(-6.66,-2.82)]
    sweep(m,-18.22,18.22,case,[5,6,8,4,7,5,0,14,'lens',15,0,7,4,3,2,1])
    # Short end cheeks, one continuous thin radius and a clean satin face.
    left=[(-6.66,3.53),(-6.2,3.97),(1.49,3.97),(2.03,3.54),(2.03,1.08),
          (1.84,.77),(-.45,-2.74),(-1.06,-3.26),(-6.21,-3.26),(-6.66,-2.82)]
    for s in (-1,1):
        sweep(m,s*18.22,s*20.8,left,[5,6,8,4,7,5,4,3,2,1],4)
    return m.finish()

def main():
    materials()
    sizes=[fitting('wa_wash',9.24),fitting('wa_wash_long',13.28)]
    for b in sizes:compile_one(b['name'])
    v=VMap()
    emitters=[(3831.46,1280,0,3840.),(3016.54,1280,180,3008.),
              (2912.54,864,180,2904.69),(2912.54,1696,180,2904.69),
              (4030.46,1732,0,4039.31),(4026.46,828,0,4039.31)]
    items=[]
    for x,y,yaw,plane in emitters:
        b=sizes[int(abs(x-plane)>10.)]
        o=np.array([x,y,1061.54])
        lo,hi=np.asarray(b['lo']),np.asarray(b['hi'])
        # StudioMDL has already rotated the SMD axes +90 degrees about Z.
        lower=np.array([-hi[1],lo[0],lo[2]])
        upper=np.array([-lo[1],hi[0],hi[2]])
        if yaw: lower[:2],upper[:2]=-upper[:2].copy(),-lower[:2].copy()
        assert lower[0]+x<plane<upper[0]+x
        assert prop_leaves(v,o+lower,o+upper)
        items.append([b['name'],o.tolist(),[0,yaw,0],lower.tolist(),upper.tolist()])
        print(b['name'],o,'bounds',np.round(o+lower,3),np.round(o+upper,3))
    Path('props.json').write_text(json.dumps(items,indent=2))

if __name__=='__main__':main()
