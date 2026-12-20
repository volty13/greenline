"""An angled garden pine, in local coordinates of the lower IT water garden."""
from math import cos, sin, pi
import random

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from textiles import uv, color, fbm, write_model_texture


def materials():
    u,v = uv(256,256)
    ripple = fbm(u,v,19,4,4,.56,67)
    grain = fbm(u+.024*ripple,v,37,8,3,.62,81)
    wood = color(u,[(0,(32,30,27)),(.32,(58,47,37)),(.65,(98,71,48)),
                    (.9,(142,108,74)),(1,(184,150,108))])
    wood += (12*ripple+18*grain-24*np.exp(-((grain+.35)/.09)**2))[...,None]
    write_model_texture('pb_bark',wood,clamp=True)

    # Sixteen seed-grown fan sprays. Shade, reflected pool light, and sunlit
    # spring growth each have a separate row of the coverage atlas.
    rng = random.Random(30)
    atlas = np.zeros((512,512,4),'u1')
    stops = [(0,[14,43,35]),(.27,[23,74,45]),(.5,[54,110,43]),
             (.73,[104,151,39]),(.9,[161,198,45]),(1,[206,224,78])]
    for row in range(4):
        for col in range(4):
            card = Image.new('RGBA',(128,128))
            ink = ImageDraw.Draw(card)
            def tone(t):
                return tuple(color(t,stops).astype(int))+(255,)
            for j in range(11):
                a = (j-5)*.177+rng.uniform(-.13,.13)
                x = 64+sin(a)*rng.uniform(43,56)
                y = 110-cos(a)*rng.uniform(35,69)
                ink.line([(65,121),((64+x)/2,(y+119)/2+7),(x,y)],
                         tone(.06+row*.07),width=4)
                shade = row*.158+.05+rng.uniform(-.08,.08)
                for k in range(48):
                    angle = a*.57+rng.uniform(-1.28,1.28)
                    length = rng.uniform(10,31)*(1 if abs(angle)<1 else .68)
                    tip = (x+sin(angle)*length,y-cos(angle)*length)
                    width = rng.uniform(.7,2.4)
                    t = shade+.16*k/48+rng.uniform(-.11,.15)
                    ink.polygon([(x-width,y+5),(x+width,y+4),tip],tone(t))
                    if k%4==0:
                        ink.line([(x*.39+tip[0]*.61,y*.39+tip[1]*.61),tip],
                                 tone(t+.21),width=2)
            rgba = np.array(card)
            rgba[:3,:,3]=rgba[-3:,:,3]=rgba[:,:3,3]=rgba[:,-3:,3]=0
            # Dilate RGB only so lower mip levels keep bright needle tips.
            nearest=distance_transform_edt(rgba[:,:,3]==0,return_distances=False,
                                           return_indices=True)
            rgba[:,:,:3]=rgba[tuple(nearest)][:,:,:3]
            atlas[row*128:(row+1)*128,col*128:(col+1)*128]=rgba
    write_model_texture('pb_bough',atlas,alpha=True,
                        plus={'$alphatestreference':.32},clamp=True)


def norm(v):
    return v/max(np.linalg.norm(v),1.e-7)


def draw(mesh,transform):
    rng = random.Random(562)
    sun = norm(np.array([-.32,1.,.44]))
    shadows = []

    def cast(p):
        for a,b in zip(p,p[1:]):
            for x,y,z,w in zip(a,a[1:],b[1:],b):
                shadows.extend(((x,y,z),(z,w,x)))

    def branch(points,sides=6):
        xyz = np.array(points,float)
        p = xyz[:,:3]
        tangent = np.gradient(p,axis=0)
        ring = np.linspace(0,2*pi,sides+1)
        up = np.array([0.,1.,0.])
        grid,tex = [],[]
        for j,(center,t) in enumerate(zip(p,tangent)):
            t = norm(t)
            v = norm(np.cross(t,up))
            up = norm(np.cross(v,t))
            a = ring+j*.13
            d = up*np.cos(a[:,None])+v*np.sin(a[:,None])
            r = xyz[j,3]*(1+.076*np.cos(a*3+j*.21)+.045*np.sin(a*5))
            grid.append(center+r[:,None]*d)
            value = np.clip(.54+.29*(d@sun)-.06*d[:,0]-.06*np.cos(5*a),.06,.98)
            tex.append(np.column_stack((value,np.full_like(value,.98-.96*j/(len(p)-1)))))
        mesh.grid('pb_bark',transform(np.array(grid)),np.array(tex),loop=True)
        if xyz[0,3]>.95:
            cast(np.array(grid))

    # Tapered root flare and an old leader with three changes of direction.
    branch([(63,92,5,7.7),(63,92,10,6.7),(61,91,15,5.4),(55,91,21,5.),
            (49,92,29,4.7),(49,93,35,4.2),(54,94,41,4.1),(62,95,47,3.8),
            (64,96,51,3.7),(61,96,56,3.25),(54,93,62,3.1),(52,90,67,2.85),
            (55,88,71,2.3),(67,87,77,2.1),(72,88,81,1.85),
            (71,90,86,1.4),(77,92,91,.59)],12)
    for i in range(7):
        a = i*2*pi/7
        root = [(63+r*cos(a+off),92+.8*r*sin(a+off),z,w)
                for r,z,w,off in ((2,13,3.3,0),(6,9,2.4,.15),(11,7,1.4,-.07),(14,4,.28,.1))]
        branch(root)
    branch([(50,92,36,3.2),(59,90,34,2.8),(71,87,31,2.35),(82,85,32,1.8),
            (94,84,29,1.5),(104,85,32,1.2),(110,87,37,.55)],8)
    branch([(60,95,46,2.8),(51,99,45,2.2),(42,100,43,1.9),(32,100,46,1.65),
            (25,98,46,1.3),(21,96,51,.55)],8)
    branch([(61,96,56,2.35),(71,101,58,2.),(77,103,55,1.75),
            (89,104,55,1.1),(96,106,61,.64)],8)
    branch([(53,90,67,1.9),(46,87,67,1.45),(38,85,69,1.1),(35,81,73,.5)])
    branch([(70,88,80,1.43),(81,87,80,1.09),(90,88,84,.58)])
    branch([(67,88,77,1.4),(61,98,79,1.1),(58,104,84,.6)])

    def spray(pos,angle,height,width,reach,light):
        x,y = np.cos(angle),np.sin(angle)
        d = np.array([x,y,0.])
        side = np.array([-y,x,0.])
        t = np.array([0.,1.])[:,None,None]
        w = np.array([-1.,0.,1.])[None,:,None]
        # Fold each tuft into a shallow fan. Tips rise and spread out from
        # their attachment, revealing different branch layers at oblique views.
        p = (pos+d*(t*reach-abs(w)*.73)+side*w*width*(.32+.68*t)
             +[0.,0.,1.]*(t*height-abs(w)*t*.96))
        uv = np.empty((2,3,2))
        uv[:,:,0]=(rng.randrange(4)+np.array([.014,.5,.986])[::rng.choice((-1,1))])/4
        uv[:,:,1]=(max(0,min(3,round(light)))+np.array([[.982],[.018]]))/4
        mesh.grid('pb_bough',transform(p),uv)

    def pad(start,center,extent,tint):
        # Independent extensions from a common branch, shaped to leave
        # distinct negative spaces between the cloud-pruned branch tiers.
        center = np.array(center,float)
        rx,ry,h = extent
        pivot = center-[0,0,2.5]
        start = np.array(start,float)
        if np.linalg.norm(start-pivot)>2.:
            branch([(*start,1.05),(*(.55*start+.45*pivot-[0,0,1.4]),.75),
                    (*pivot,.35)],5)
        for k in range(9):
            a = k*2*pi/9+rng.uniform(-.12,.12)
            tip = center+[rx*.56*cos(a),ry*.56*sin(a),rng.uniform(-.45,1.6)]
            stem = tip*.58+pivot*.42-[0.,0.,.35+.68*cos(3*a)]
            branch([(*pivot,.47),(*stem,.33),(*tip,.15)],4)
        for layer,n,r,z in [(0,18,.60,-1.7),(1,15,.41,.42),(2,9,.17,2.4)]:
            for j in range(n):
                a = 2*pi*(j+rng.random()*.65)/n+.18*layer
                ca,sa = cos(a),sin(a)
                local = center+[rx*r*ca,ry*r*sa,z+rng.uniform(-1.65,1.1)-1.+.64*cos(3*a)]
                gain = tint+.88*layer-.48*ca+.41*sa+rng.uniform(-.64,.64)
                height = h*rng.uniform(.61,.96)*(.75+.12*layer)
                spray(local,a+rng.uniform(-.54,.54),height,
                      rng.uniform(3.55,5.75),rng.uniform(3.1,6.1),gain)
        t = np.linspace(0,2*pi,9)
        hull = [center+np.column_stack((rx*q*np.cos(t),ry*q*np.sin(t),np.full(9,z)))
                for q,z in ((.09,-2.5),(.79,1.3),(.57,4.2),(.08,h))]
        cast(hull)

    pad((82,85,32),(82,80,40),(11,10,6),.42)
    pad((105,85,32),(111,86,36),(14,10,7),.76)
    pad((94,84,29),(98,89,40),(12,11,7),.8)
    pad((25,98,46),(22,96,50),(12,11,7),.62)
    pad((42,100,43),(37,104,53),(11,10,8),.75)
    pad((78,103,55),(78,98,61),(12,11,7),.83)
    pad((89,104,55),(94,105,58),(14,12,7),1.01)
    pad((46,87,67),(47,85,71),(12,11,7),.79)
    pad((38,85,69),(34,80,69),(10,9,7),.94)
    pad((58,104,84),(61,103,84),(11,11,7),1.15)
    pad((81,87,80),(89,90,84),(13,10,7),1.37)
    pad((71,90,86),(74,90,90),(13,10,8),1.5)
    return np.asarray(shadows,dtype='f')
