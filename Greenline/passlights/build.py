"""Generate and privately compile the opal lights for the Process F12 passages."""
import json
import os
from pathlib import Path
import shutil
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from layout import HERE, STOCK, design, emissions, retired, basis

os.chdir(HERE)
sys.path.insert(0,str(HERE.parent/'kit'))
from mesh import BASE, Mesh, compile_one, vertex
from source_map import VMap
from textiles import color, uv, write_model_texture


def materials():
    # The V axis follows the rolled lip. Keep the shadow gap, polished outer
    # edge, ceramic underside and warm bounce distinct at grazing angles.
    u,v = uv(64,128)
    finish = color(v,[
        (.00,(61,69,72)),(.08,(80,89,93)),(.14,(161,172,174)),
        (.22,(188,196,195)),(.28,(232,236,230)),(.34,(189,194,194)),
        (.41,(131,143,148)),(.49,(85,96,103)),(.63,(77,86,94)),
        (.68,(145,153,154)),(.74,(209,211,197)),(.82,(170,168,152)),
        (.87,(82,82,75)),(.94,(144,139,112)),(1.,(201,197,173))])
    finish += (5*np.sin(2*np.pi*u)+2*np.cos(4*np.pi*u))[...,None]
    write_model_texture('pl_reveal',finish,clamp=True)
    _,v = uv(8,64)
    opal = color(v,[(.00,(198,186,147)),(.14,(241,230,197)),
                    (.28,(252,245,219)),(.72,(255,250,231)),(1.,(255,251,235))])
    write_model_texture('pl_opal',opal,clamp=True,
                        plus={'$color2':'[1.92 1.87 1.70]'})


def fitting(shape):
    """Sweep a single narrow lip around an uninterrupted recessed diffuser."""
    m = Mesh('pl_'+shape)
    rot = basis(shape,0)
    if shape=='disc':
        r = 13.75
        a = np.linspace(0,2*np.pi,41)
        offset = np.zeros_like(a)
    else:
        r = 8.75
        a = np.linspace(-np.pi/2,np.pi/2,15)
        a = np.r_[a,a+np.pi,a[:1]]
        offset = np.r_[np.full(15,40.),np.full(15,-40.),40.]
    def ring(inset,z):
        x = offset+(r-inset)*np.cos(a)
        y = (r-inset)*np.sin(a)
        return np.column_stack((x,y,np.full_like(x,z))) @ rot.T

    # Transverse texture coordinates follow physical distance around the slot.
    perimeter = ring(0,0)
    distance = np.r_[0,np.cumsum(np.linalg.norm(np.diff(perimeter,axis=0),axis=1))]
    def sweep(material,profile):
        p = [ring(d,z) for d,z,_ in profile]
        uv = np.stack(np.broadcast_arrays(distance/distance[-1],
                                          np.asarray(profile)[:,2,None]),axis=2)
        m.grid(material,p,uv,loop=True,reverse=True)
        return p[-1]

    # Recess the contact into the world plane to seal the joint, leaving a
    # two-unit deep casing. All cuts and shadows are in the bezel itself.
    sweep('pl_reveal',[
        (.48,.40,.01),(.48,-.41,.08),(.20,-.47,.14),(.00,-.75,.22),
        (.00,-1.34,.28),(.16,-1.75,.34),(.51,-1.98,.41),(.84,-2.05,.49),
        (1.69,-2.05,.63),(1.91,-2.00,.68),(2.09,-1.84,.74),
        (2.18,-1.66,.82),(2.18,-1.39,.87),(2.38,-1.30,.98)])
    inner = sweep('pl_opal',[
        (2.38,-1.30,.02),(2.59,-1.39,.14),(3.10,-1.49,.28),
        (4.28,-1.56,.72)])
    # One continuous lens without seams or coincident triangles at the centre.
    center = rot @ [0.,0.,-1.6]
    normal = -rot[:,2]
    m.pos.append(center)
    for pa,pb in zip(inner,inner[1:]):
        m.tri.append('pl_opal\n'+vertex(center,normal,(.5,.99))+
                     vertex(pb,normal,(.5,.72))+vertex(pa,normal,(.5,.72)))
    return m


def write_json(name,values):
    (HERE/(name+'.json')).write_text(json.dumps(values,indent=2)+'\n',encoding='utf8')


def build():
    if os.name=='nt':
        import ctypes
        kernel = ctypes.windll.kernel32
        kernel.SetPriorityClass(kernel.GetCurrentProcess(),0x40)
    v = VMap(STOCK)
    repl,spots,glows = retired(v)
    BASE.mkdir(exist_ok=True)
    shutil.copyfile(HERE.parent/'kit/gameinfo.txt',BASE/'gameinfo.txt')
    materials()
    meshes = {}
    for shape in sorted({s for s,*_ in design()}):
        mesh = fitting(shape)
        mesh.finish()
        compile_one(mesh.name)
        print(mesh.name,len(mesh.tri),'triangles')
        meshes[shape] = mesh

    props = []
    for shape,origin,yaw,_,_ in design():
        mesh = meshes[shape]
        xyz = np.asarray(mesh.pos) @ basis('slot',yaw).T
        lo = np.floor(xyz.min(0)-.1).astype(int).tolist()
        hi = np.ceil(xyz.max(0)+.1).astype(int).tolist()
        props.append([mesh.name,origin.tolist(),[0,yaw-90,0],lo,hi])
    for key,values in [('emit',emissions()),('spot',spots),('glow',glows),
                       ('replacements',repl),('props',props)]:
        write_json(key,values)
    print(len(props),'fixtures per side')


if __name__=='__main__':
    build()
