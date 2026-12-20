"""Glazed bamboo galleries fitted to the curved mid towers on Process F12.

Run with the kit Python. The generator only writes in this directory.
The map assembler mirrors these non-solid props to the other team.
"""
import json
import math
import os
from pathlib import Path
import random
import shutil
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path[:0]=[str(ROOT),str(ROOT.parent / 'kit')]
from mesh import Mesh, BASE, compile_one
from textiles import color, gauss, mix, sm, uv, write_model_texture
from chamber import draw_room, finishes, drum_cut, JOINTS, POT


CENTER = np.array([1024., 0., 1084.])
ORIGIN = np.array([763., 0., 1084.])
PANE = 283.
BOTTOM, TOP = 977., 1191.
BED = BOTTOM + 15.
PANES = len(JOINTS)-1
WIDTH = math.pi * 270.
HALF = WIDTH / 2.
PROFILE = np.linspace(-HALF, HALF, 85)


def xyz(u, z, radius):
    """Unroll the half cylinder in arc lengths, increasing left to right."""
    angle, height, r = np.broadcast_arrays(np.asarray(u) / 270., z, radius)
    return CENTER - ORIGIN + np.stack((-r*np.cos(angle), -r*np.sin(angle), height-CENTER[2]), axis=-1)


def coords(x, y):
    return np.stack(np.broadcast_arrays(x, y), axis=-1)


def ribbon(mesh, mat, profile, u=PROFILE):
    """A revolved, bevelled section. The perimeter carries the baked edge lighting."""
    r, z, v = np.array(profile).T
    a = np.asarray(u)[None, :]
    mesh.grid(mat, xyz(a, z[:, None], r[:, None]), coords((a+HALF)/WIDTH, v[:, None]))


def structure(shell, glass):
    # At player height a generous sloping underside closes the return to the
    # existing wall. Its inner edge penetrates the wall to seal the stock facets.
    for z, sign in ((BOTTOM, -1), (TOP, 1)):
        ribbon(shell, 'ma_edge', [
            (252.,z+sign*8.5,.994), (259.,z+sign*8.5,.94),
            (277.8,z+sign*13.,.84), (284.6,z+sign*13.,.73),
            (286.,z+sign*11.6,.68), (286.,z+sign*4.1,.42),
            (285.,z+sign*3.1,.37), (282.9,z+sign*3.1,.32),
            (282.9,z+sign*1.1,.26), (281.8,z,.21),
            (274.,z,.14), (272.,z+.2*sign,.10), (252.,z+.2*sign,.04),
            (252.,z+sign*8.5,.994)
        ])
    # With the wall above the spandrel retired, seal behind both inner lips.
    # This geometry sits within the ceramic collar and closes grazing angles.
    for z, sign in ((BOTTOM, -1), (TOP, 1)):
        ribbon(shell, 'ma_edge', [(251.5,z,.86), (251.5,z+sign*17.,.98)])
    for side in (-1, 1):
        x = side*HALF
        rs = [252., 258., 279., 283., 286.]
        for z, dz, ts in ((BOTTOM, -1., (.95,.93,.84,.76,.72)),(TOP, 1., (.04,.15,.25,.3,.36))):
            limits = [8.5,8.5,13.,13.,11.6]
            zz = np.array([[z, z, z, z, z],[z+dz*v for v in limits]])
            shell.grid('ma_edge',xyz(x,zz,rs), coords([.02,.16,.50,.84,.98], [ts,ts]))
        heights = np.array([[BOTTOM-1., TOP+1.]]).T
        shell.grid('ma_return',xyz(x,heights,[251.,260.,274.,283.]),
                   coords([.02,.37,.62,.97],[[.999],[.001]]))
    # Restore the rear half of the ceramic drum up to the canopy without
    # bisecting the glass room. The old roof meets the rear skin at z1104.
    rear=np.linspace(HALF,3.*HALF,97)
    shell.grid('ma_rear',xyz(rear,[[1096.],[1160.],[1202.]],[[254.],[254.],[253.]]),
               coords(np.linspace(0,1,len(rear)),[[1.],[.47],[0.]]))
    draw_room(shell,ORIGIN,BOTTOM,TOP)
    # The glazing has its own translucent model. Smoothly curved inner jambs
    # contrast with the faceted reflections of flat sheets of glass.
    angles = JOINTS*270.
    for j, a in enumerate(angles):
        arc = np.array([-2.20,-2.16,-1.84,-1.30,1.30,1.84,2.16,2.20])*.88
        depth = np.array([279.9,284.1,284.64,285.,285.,284.64,284.1,279.9])
        h = np.array([BOTTOM-.5, TOP+.5])[:,None]
        left = max(-HALF+1.93, min(HALF-1.93, a))
        shell.grid('gd_batten',xyz(left+arc,h,depth),
                   coords([.002,.145,.238,.32,.7,.759,.855,.998],[[.998],[.002]]))
        if j==PANES:
            break
        # A pane runs only from seal to seal. The outermost edge is inset
        # into its end jamb so that no translucent polygon extends off the end.
        # A continuous bent pane in the middle bay follows the sill and
        # head without introducing a bar directly in front of the light.
        pair = np.linspace(a+(1.6 if j==0 else .22),
                           angles[j+1]-(1.6 if j==PANES-1 else .22),7)
        glass.grid('ma_optic', xyz(pair,[[BOTTOM-.1],[TOP+.1]],PANE),
                   coords((np.array(pair)+HALF)/WIDTH,[[1.],[0.]]))


def frame_finishes():
    # A chamfered porcelain band, dark waterproofing and brushed stainless steel.
    x,y=uv(512,128)
    edge = color(y,[
        (0.,[42,55,17]), (.11,[115,139,32]), (.21,[176,200,58]), (.24,[63,72,31]),
        (.29,[55,58,50]),(.335,[106,107,99]),(.371,[132,140,132]),
        (.411,[225,228,224]),(.61,[225,224,219]),(.67,[216,214,209]),
        (.70,[252,254,251]),(.76,[190,194,191]),(.87,[178,182,183]),
        (.94,[135,146,153]),(1.,[113,127,137])
    ])
    gain = .87+.15*gauss((x-.29)/.38)+.079*gauss((x-.21)/.15)
    edge *= gain[:,:,None]
    write_model_texture('ma_edge',edge,clamp=True)
    # Radius is mapped directly onto U, with no subdivisions across the lens.
    p,_=uv(256,16)
    led=color(p,[(0.,[255,251,227]),(.57,[255,249,217]),(.788,[253,245,197]),
                 (.824,[227,221,159]),(.848,[123,131,69]),(.89,[176,181,117]),
                 (.94,[196,200,143]),(.973,[144,151,84]),(1.,[91,99,47])])
    write_model_texture('ma_led',led,plus={'$color2':'[1.22 1.22 1.17]'},clamp=True)

    # A very mild warm green transmission leaves the leaf silhouettes visible.
    # The bright bands include the high, low-angle reflections from nearby roofs.
    x,y=uv(1024,256)
    span=np.interp(x,.5+JOINTS/np.pi,np.arange(PANES+1))
    pane=np.floor(span)
    edge=np.abs((span%1.)-.5)
    lead = np.exp(-((edge-.423)/.018)**2)
    low = np.exp(-((edge-.45)/.055)**2)
    outer=sm(.18,.86,np.abs(2*x-1))
    tower=gauss((x+.005*y-.291)/.015)+gauss((x-.706-.01*y)/.021)
    sheen=sm(.29,.295,x-.006*y)*sm(.318,.31,x-.006*y)*sm(.64,.62,y)
    horizon=sm(.42,.64,y)*sm(.83,.78,y)
    glint=gauss((y-.31+.09*np.cos(7*x))/.008)*outer
    strength=15+5*np.cos(5.2*pane)+8*low+44*lead+32*tower+27*sheen
    strength+=outer*(41+27*horizon)+27*glint
    base=mix((165,212,29),(73,186,199),outer)
    face=mix(base,(203,247,233),np.clip(.08+lead+.43*tower+sheen+glint,0,1))
    write_model_texture('ma_optic',np.dstack((face,strength)),plus={
        '$translucent':1,'$envmap':'greenline/gl_atrium','$envmaptint':'[.069 .095 .074]',
        '$surfaceprop':'glass'},clamp=True)


class Forest:
    """Five slim, free-standing canes with folded three-dimensional blades."""
    def __init__(self):
        self.canopy = Mesh('ma_canopy')
        self.stems = Mesh('ma_canes')
        self.shadows = []
        self.r = random.Random(1837)

    def draw(self, material, points, uv, shadow):
        # Local U increases across the back wall. Use true depth instead
        # of conforming the leaves to the exterior radius.
        points=np.array(points,copy=True,dtype=float)
        # Leave a clear strip of ceiling between the highest leaves and
        # the recessed light from the frontal and low yard cameras.
        points[...,1]=BED+(points[...,1]-BED)*.924
        u,z,d=np.moveaxis(points,-1,0)
        world=np.stack((1024.-d,-u,z),axis=-1)-ORIGIN
        mesh=self.canopy if material=='gd_blade' else self.stems
        mesh.grid(material,world,uv)
        self.shadows.append(np.concatenate([points[:,0],points[::-1,shadow]],axis=0))

    def culm(self, p, q, base, tip, tone):
        turn=np.linspace(0.,2.*math.pi,8)
        t=np.array([0.,.086,.16,1.])
        r=np.array([base*.94,base*1.11,base,tip*.98])
        v=p+(q-p)*t[:,None]
        d=np.stack((-np.cos(turn),np.zeros_like(turn),np.sin(turn)),axis=-1)
        points=v[:,None]+r[:,None,None]*d[None,:]
        self.draw('gd_culm',points,coords(np.linspace(.005,.995,8),((tone+.96-.92*t)/8.)[:,None]),4)

    def leaf(self, p, reach, rise, depth, width, tone):
        t=np.array([.0,.28,.66,1.])
        flex=4.*t*(1.-t)
        length=math.hypot(reach,rise)
        mid=p+np.outer(t,[reach,rise,depth])+np.outer(flex,[.05*reach,.13*length,-.2*depth])
        half=.5*width*np.array([.06,1.,.83,.045])
        grad=np.array([-rise/length,reach/length,self.r.uniform(-.75,.75)])
        points=mid[:,None,:]+np.outer(half,[-1.,0.,1.])[...,None]*grad
        points[:,1,2]+=.30*half
        self.draw('gd_blade',points,coords([.02,.50,.98],((tone+.92-.85*t)/8.)[:,None]),-1)

    def branch(self,p,side,tone):
        r=self.r
        reach=side*r.uniform(11.,25.)
        rise=r.uniform(2.,13.)
        depth=r.uniform(-15.,15.)
        def line(t):
            return p + np.array([reach*t,rise*t+13.*t*(1.-t),depth*t])
        t=np.linspace(0.,1.,4)
        mid=np.array([line(a) for a in t])
        radial=np.array([.59,.48,.34,.12])
        points=mid[:,None,:]+np.outer(radial,[-1.,1.])[...,None]*np.array([-.25*side,1.,0.])
        self.draw('gd_culm', points,coords([.14,.36],((tone+.93-.84*t)/8.)[:,None]),-1)
        phase = r.uniform(-.62,.42)
        n=r.randint(6,10)
        for i in range(n):
            q=.18+.82*(i/(n-1))**.81
            start=line(q)
            angle=phase+(-1 if i%2 else 1)*r.uniform(.40,1.2)-.76*(q-.45)
            if i==n-1:
                angle=r.uniform(-.81,.12)
            size=r.uniform(14.,25.)*(1.1-.3*q)
            bright=max(0,min(7,tone+r.randint(-2,2)))
            self.leaf(start,side*math.cos(angle)*size,(math.sin(angle)-.44)*size,
                      r.uniform(-11.,11.),size*r.uniform(.14,.21),bright)

    def stalk(self,u,lean,height,radius,d,tone):
        rng=self.r
        count=round(height/20.)
        base=np.array([u,BED-.2,d])
        def pt(t):
            return base+np.array([t*lean+math.sin(t*math.pi)*2.,t*height,3.*math.sin(3*t)])
        sense=rng.choice((-1,1))
        for i in range(count):
            a=i/count
            b=(i+1)/count
            center=pt(b)
            def taper(t):
                return radius*(1.-.49*t*t)
            lit=max(0,min(7,tone+rng.choice((-1,0,0,0,0,1))))
            self.culm(pt(a),center,taper(a),taper(b),lit)
            if b<.22 or (i<count-1 and rng.random()>.66):
                continue
            self.branch(center,sense,lit)
            if (i==count-1 and height<166.) or rng.random()<.19:
                self.branch(center,-sense,min(7,lit+1))
            sense*=-1

    def build(self):
        # Root the original five stems relative to the center of the dish.
        for u,lean,h,rad,d,tone in [
            (-6.,-9.,124.,1.78,143.,2),(6.,-3.,159.,2.50,115.,1),
            (16.,3.,170.,2.66,153.,1),(27.,11.,145.,2.36,131.,0),
            (38.,8.,103.,1.89,148.,2)
        ]:
            self.stalk(u-16.-POT[1],lean,h,rad,d+888.-POT[0],tone)
        return [self.stems,self.canopy]


def compile_models(models):
    entries=[]
    for m in models:
        meta=m.finish()
        lo=np.minimum(meta['lo'],0.)
        hi=np.maximum(meta['hi'],0.)
        compile_one(m.name)
        mdl=(BASE/'models/greenline'/(m.name+'.mdl')).read_bytes()
        bounds=np.array(struct.unpack_from('<6f',mdl,104)).reshape(2,3)
        rot=np.array([[-hi[1],lo[0],lo[2]],[-lo[1],hi[0],hi[2]]])
        assert np.allclose(rot,bounds,atol=.025),(rot,bounds)
        # Register every layer with the same visible leaf set as the opening.
        # The plant geometry itself is behind the original solid wall, and
        # would have no leaves or a very small visible region on its own.
        if m.name=='ma_arcade':
            shell_lo=lo.copy()
            shell_hi=hi.copy()
        lo=np.minimum(shell_lo,lo)
        hi=np.maximum(shell_hi,hi)
        entries.append([m.name,ORIGIN.astype(int).tolist(),[0,-90,0],
                        np.floor(lo-.1).astype(int).tolist(),np.ceil(hi+.1).astype(int).tolist()])
        print(m.name,len(m.tri),'tris',bounds.round(2).ravel(),flush=True)
    Path('props.json').write_text(json.dumps(entries,indent=2)+'\n',encoding='utf8')


def main():
    BASE.mkdir(exist_ok=True)
    shutil.copyfile(ROOT.parent/'kit/gameinfo.txt',BASE/'gameinfo.txt')
    shell,glass=Mesh('ma_arcade'),Mesh('ma_panes')
    frame_finishes()
    structure(shell,glass)
    trees=Forest()
    plants=trees.build()
    finishes(trees.shadows,BOTTOM,TOP)
    drum_cut()
    compile_models([shell,*plants,glass])


if __name__=='__main__':
    main()
