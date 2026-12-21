"""One field-grown maple for the Process lobby light court.

Everything is in the pane's frame. Crown groups share leaders, then split
into short twigs with folded terminal sprays. The same leaf cutouts cast
the dappled light on the gravel and the back of the court.
"""
from math import cos, sin, pi
import random

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from textiles import uv, color, fbm, write_model_texture

Z=np.array([0.,0.,1.])
LEAF=[(0,(10,43,41)),(.18,(15,59,53)),(.38,(37,102,56)),
      (.58,(72,142,40)),(.74,(126,183,33)),(.89,(187,213,39)),(1,(220,227,86))]
BARK=[(0,(29,35,42)),(.24,(47,45,43)),(.50,(83,68,54)),
      (.78,(135,106,69)),(1,(191,162,100))]

def unit(p):
    return p/max(np.linalg.norm(p),1.e-8)

def palette():
    u,v=uv(256,512)
    whorl=fbm(u,v,14,5,4,.65,136)
    grain=fbm(u+.024*whorl,v,47,10,3,.53,5)
    bark=color(u,BARK)
    bark+=(8.*whorl+14.*grain-19.*np.exp(-((grain+.55)/.12)**2))[...,None]
    write_model_texture('pg_maple_bark',bark,clamp=True)

    # Seven narrow lobes, deep serrations and three midribs. Supersample
    # the expanding tips and keep colour right up to each cutout edge.
    rng=random.Random(92113)
    atlas=np.empty((1024,512,4),'u1')
    table=color(np.linspace(0.,1.,256),LEAF).round().astype(int)
    def rgb(t):
        return tuple(table[max(0,min(255,round(t*255)))])+(255,)

    for row in range(8):
        for col in range(4):
            card=Image.new('RGBA',(384,384))
            ink=ImageDraw.Draw(card)
            light=.08+.103*row
            def line(a,b,t,w):
                ink.line([tuple(a*3),tuple(b*3)],fill=rgb(t),width=w)

            def leaf(start,a,r,t):
                outline=[]
                def point(direction,s):
                    return start+np.array((sin(direction),-cos(direction)))*s*r
                for j in range(-3,4):
                    c=a+j*.60
                    extent=(1.03,.96,.78,.46)[abs(j)]*rng.uniform(.92,1.10)
                    for off,d in ((-.30,.34),(-.21,.66),(-.14,.59),(-.13,.77),
                                  (-.08,.72),(0.,1.),(.11,.76),(.095,.68),(.18,.70)):
                        outline.append(tuple(point(c+off,d*extent)*3))
                outline.append(tuple(start*3))
                ink.polygon(outline,fill=rgb(t))
                for j in [-1,0,1]:
                    line(start,point(a+j*.6,.82),t+.095,2 if j==0 else 1)

            stem=np.array((64.,122.))
            buds=[]
            for j in range(-2,3):
                a=j*.45+rng.uniform(-.18,.18)
                length=(87.,80.,59.)[abs(j)]*rng.uniform(.85,1.055)
                tip=stem+length*np.array([sin(a)*.78,-cos(a)])
                bend=stem*.62+tip*.38+np.array([rng.uniform(-5.,5.),-2.])
                line(stem,bend,.02+light*.37,5)
                line(bend,tip,.06+light*.51,3)
                for k,s in enumerate((.34,.53,.74,1.)):
                    p=tip*s+bend*(1.-s)
                    angle=a+(1. if k%2 else -1.)*rng.uniform(.25,1.24)
                    root=p+np.array([sin(angle),-cos(angle)])*rng.uniform(1.,4.)
                    line(p,root,light-.055,3)
                    size=min(rng.uniform(13.5,23.5),root[0]-3.,124.-root[0],root[1]-3.,124.-root[1])
                    if size>5.:
                        buds.append((root,angle,size,light+rng.uniform(-.148,.095)+.13*(s-.5)))
            for group in sorted(buds,key=lambda x:x[3]):
                leaf(*group)
            tiny=np.array(card.resize((128,128),Image.Resampling.LANCZOS))
            tiny[:2,:,3]=tiny[-2:,:,3]=tiny[:,:2,3]=tiny[:,-2:,3]=0
            near=distance_transform_edt(tiny[:,:,3]<120,return_distances=False,return_indices=True)
            tiny[:,:,:3]=tiny[tuple(near)][:,:,:3]
            atlas[row*128:(row+1)*128,col*128:(col+1)*128]=tiny
    write_model_texture('pg_maple_leaf',atlas,alpha=True,clamp=True,
                        plus={'$alphatestreference':.32})
    return atlas[:,:,3]

# Paths are tapered radii along skeletons. The tall fork is planted left
# of the opening. The lower, longer bough reaches above the open gravel.
LIMBS=[
    [(68,176,3,11.8),(67,176,14,9.3),(62,175,25,7.6),
     (61,176,34,6.65),(65,178,42,6.1),(74,179,52,5.75),
     (81,179,64,5.),(80,179,75,4.35),(84,180,83,4.),
     (96,181,94,3.55),(99,181,101,2.77),(112,178,114,2.),
     (116,178,121,1.4),(113,181,130,.42)],
    [(65,176,41,4.5),(57,178,49,3.7),(46,178,55,3.2),
     (42,182,62,2.7),(44,183,71,2.35),(35,186,81,1.94),
     (34,186,91,1.6),(29,184,99,1.),(30,184,107,.4)],
    [(80,178,65,3.8),(92,175,65,3.1),(102,169,61,2.2),
     (117,164,62,1.85),(126,160,67,1.38),(144,157,66,1.12),
     (160,156,71,.93),(168,154,80,.32)],
    [(80,179,76,3.1),(72,177,86,2.55),(60,177,95,2.22),
     (57,174,103,1.72),(62,169,114,1.43),(62,169,124,.53)],
    [(93,181,91,2.48),(106,187,94,2.02),(121,191,91,1.49),
     (137,194,98,1.11),(148,196,98,.86),(155,196,106,.35)],
    [(96,181,95,2.23),(100,168,99,1.71),(109,157,104,1.56),
     (119,151,108,1.1),(135,142,108,.47)],
    [(45,180,56,2.35),(35,174,57,1.93),(28,169,63,1.43),
     (16,163,66,1.05),(11,157,73,.36)],
    [(72,180,50,2.28),(78,188,57,1.88),(78,201,60,1.31),
     (87,211,72,.72),(89,216,81,.24)],
    [(82,180,82,2.24),(80,169,89,1.73),(70,153,95,1.32),
     (73,145,100,.7),(78,137,104,.29)],
    [(113,178,115,1.74),(127,180,119,1.28),(139,178,126,.81),(146,176,127,.23)],
    [(46,182,66,1.54),(45,175,72,1.18),(46,161,75,.86),(54,154,79,.26)],
    [(116,164,62,1.48),(127,174,70,1.01),(132,175,79,.36)],
    [(35,186,82,1.53),(28,192,87,1.04),(16,192,91,.38)],
    [(154,156,69,1.03),(170,161,72,.70),(184,166,71,.27)],
    [(58,173,104,1.34),(45,173,105,.93),(37,167,113,.36)],
    [(99,181,101,1.91),(98,197,108,1.33),(89,207,115,.81),(86,209,124,.33)],
    [(97,179,99,1.61),(94,178,108,1.11),(82,179,122,.78),(83,174,135,.33)]
]

# Branch number, crown radius, depth and lift, local exposure bias.
CROWNS=((0,26,20,13,.4),(1,20,18,14,-.3),(2,23,17,14,.2),
        (3,24,17,13,.3),(4,24,17,12,.5),(5,24,18,13,.5),
        (6,20,16,12,-.75),(7,22,17,13,-1.4),(8,23,18,12,-.45),
        (9,18,16,10,.65),(10,19,17,11,-.66),(11,18,14,10,-.5),
        (12,17,14,11,-.7),(13,15,12,10,.35),(14,18,15,11,.16),
        (15,23,17,14,.28),(16,22,17,14,.57))

def plant(m,shadow):
    rng=random.Random(3106)
    mask=palette()
    sun=unit(np.array([-.45,-.65,1.]))
    def stem(knots,n=6):
        lines=np.asarray(knots,float)
        p,w=lines[:,:3],lines[:,3]
        tangent=np.gradient(p,axis=0)
        ring=np.linspace(0.,2*pi,n+1)
        up=np.array([0.,1.,0.])
        grid,tex=[],[]
        for j,(center,d,r) in enumerate(zip(p,tangent,w)):
            d=unit(d)
            side=unit(np.cross(d,up))
            up=unit(np.cross(side,d))
            angle=ring+j*.117
            normal=up*np.cos(angle[:,None])+side*np.sin(angle[:,None])
            flare=1.+.105*np.cos(3*angle+j*.18)+.049*np.sin(5*angle-j*.22)
            grid.append(center+(r*flare)[:,None]*normal)
            value=.33+.43*(normal@sun)-.043*np.cos(5*angle)
            value+=.13*np.clip((center[2]-22.)/80.,0.,1.)-.18*np.exp(-((center[2]-7.)/10.)**2)
            v=np.full(n+1,.99-.98*j/(len(p)-1))
            tex.append(np.column_stack((np.clip(value,.02,.99),v)))
        grid=np.array(grid)
        m.grid('pg_maple_bark',grid,np.asarray(tex),loop=True)
        if w[0]>.43:shadow.opaque(grid)

    for i,path in enumerate(LIMBS):
        stem(path,13 if i==0 else 8 if i<6 else 6)
    # Spread the root flare down into the moss rather than balancing a
    # straight cylinder on the apex of a mound.
    for j in range(9):
        a=j*2*pi/9
        length=rng.uniform(.78,1.22)
        stem([(67+r*length*cos(a+t),176+r*sin(a+t),z,w)
              for r,z,w,t in ((4.,18.,4.1,0.),(9.,12.,3.,.16),
                              (16.,10.,1.98,.02),(24.,7.,1.04,-.2),(32.,3.,.23,-.27))])

    def spray(pos,angle,lift,size,spread,exposure):
        # Each leaf spray is curved in two directions to hold its shape
        # at the grazing views from underneath and either side of the glass.
        axis=np.array([cos(angle),sin(angle),0.])
        side=np.cross(Z,axis)
        t=np.array([0.,.48,1.])[:,None,None]
        w=np.array([-1.,0.,1.])[None,:,None]
        p=(pos+axis*(t*size-abs(w)*(.6+t))+side*(spread*w*(.56+.44*t))
           +Z*(t*lift-abs(w)*t*2.7+np.sin(t*pi)*2.1))
        p[...,0]=np.maximum(-16.5,p[...,0])
        p[...,1]=np.minimum(242.,p[...,1])
        uv=np.empty((3,3,2))
        uv[:,:,0]=(rng.randrange(4)+np.array([.008,.5,.992])[::rng.choice((-1,1))])/4
        uv[:,:,1]=(max(0,min(7,round(exposure)))+np.array([[.992],[.52],[.008]]))/8
        m.grid('pg_maple_leaf',p,uv)
        shadow.foliage(p,uv,mask)

    for index,rx,ry,rise,bias in CROWNS:
        center=np.array(LIMBS[index][-1][:3],float)
        for layer,length,n in ((0,.77,9),(1,.49,7),(2,.18,4)):
            for k in range(n):
                a=(k+rng.uniform(-.25,.25))*2*pi/n+.53*layer+index*2.372
                c,s=cos(a),sin(a)
                extent=length*rng.uniform(.71,1.09)
                at=center+np.array([rx*extent*c,ry*extent*s,
                                    rise*(layer*.34-.17)+rng.uniform(-1.5,2.)])
                bend=.58*at+.42*center-Z*(1.9-.5*layer)
                stem([(*center,.56),(*bend,.31),(*at,.09)],4)
                value=2.62+1.42*layer+.020*(center[2]-75.)+bias-.53*c-.56*s
                lift=rise*(.42+.2*layer)+rng.uniform(-5.,3.)
                spray(at,a+rng.uniform(-.46,.46),lift,
                      rng.uniform(10.3,17.2),rng.uniform(7.5,12.6),value+rng.uniform(-1.15,.88))
                if layer==0 or k%2==0:
                    spray(bend,a+rng.uniform(.71,1.34),rng.uniform(-6.,4.),
                          rng.uniform(9.2,15.2),rng.uniform(6.6,11.1),value+rng.uniform(-1.61,.12))
