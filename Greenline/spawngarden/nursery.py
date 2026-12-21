"""Furnished propagation room, in units measured from the inner sill.

X increases to the observer's right, Y into the room, Z upwards. The worktop
is 40 units above the floor, with clear knee space underneath the trays.
"""
from math import cos, sin, pi
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from textiles import uv, gauss, sm, mix, color, fbm, write_model_texture

LEFT,RIGHT,BACK,CEILING,FLOOR = -24.,284.,166.,148.,-20.
UP = np.array([0.,0.,1.])
ICE,WHITE,STEEL,SHADOW,LIME,PETROL,BRASS,CLAY,SOIL,STEM,LEAF,NEW,OPAL,OAK,FOAM,SAGE=range(16)
TINT = {'$color2':'[1.16 1.16 1.16]'}
SUN = np.array([.59,1.,-.35])


def norm(v):
    return v/max(1e-8,np.linalg.norm(v))


def light_field(x,d,z):
    # Warm light from high left grazing the glass. Both coordinates are
    # constant along a sun ray, including at the wall and floor returns.
    h,u = z-SUN[2]*d,x-SUN[0]*d
    sweep = .75*u-1.11*h
    glow = gauss((u-43.)/89.)*gauss((h-94.)/62.)
    sun = sm(2.,-19.,sweep)*sm(-147.,-121.,sweep)*sm(45,76,h)
    sun *= 1.-.84*gauss((sweep+37.)/5.4)-.68*gauss((sweep+100.)/4.7)
    return glow,sun


def ash(x,y):
    # Quarter sawn timber with curved cathedrals and fine pores.
    u,v=x/256,y/128
    wobble = fbm(u,v,4,8,4,.45,72)
    growth = v+.008*wobble
    vein = np.sin(2*pi*(31*growth+2.7*fbm(u,v,3,7,3,.37,11)))
    return (5.4*fbm(u,growth,9,83,3,.6,83)+4.5*wobble-
            4.1*gauss((vein+.8)/.21)+1.4*vein)


def palette():
    # Shadow, reflected sky fill, key and highlight values around profiles.
    hues = [
        ((36,46,54),(192,203,202),(255,253,231)),
        ((63,63,69),(211,204,182),(255,250,221)),
        ((20,25,31),(104,124,132),(213,223,215)),
        ((13,19,25),(43,53,58),(112,131,127)),
        ((43,63,20),(139,174,27),(221,246,82)),
        ((11,33,38),(33,86,87),(103,161,143)),
        ((59,33,28),(191,91,40),(255,212,144)),
        ((78,47,37),(188,101,64),(246,191,126)),
        ((23,18,18),(63,43,32),(121,96,60)),
        ((33,49,19),(119,154,42),(230,228,109)),
        ((10,35,32),(41,107,48),(156,201,56)),
        ((15,61,42),(82,145,35),(206,233,61)),
        ((152,121,90),(249,224,172),(255,255,229)),
        ((44,34,32),(155,119,86),(233,204,162)),
        ((36,50,59),(101,139,138),(196,216,197)),
        ((29,54,46),(75,127,81),(156,184,105)),
    ]
    u,_ = uv(256,8)
    strip = [color(u,[(0.,a),(.62,b),(1.,c)]) for a,b,c in hues]
    write_model_texture('psb_lab',np.vstack(strip),plus=TINT,clamp=True)


class Shop:
    def __init__(self,m):
        self.m = m
        self.solids = []
        self.rng = random.Random(147)
        self.light = norm(np.array([-.65,-.56,.84]))

    def surface(self,points,hue,level,cast=True,loop=False):
        p = np.asarray(points,float)
        tex = np.empty(p.shape[:2]+(2,))
        if hue!=OPAL:
            glow,sun = light_field(*np.moveaxis(p,-1,0))
            key = .55+.38*glow+.26*sun
            level = np.asarray(level)*key
        tex[...,0] = np.clip(level,.01,.99)
        tex[...,1] = (hue+.5)/16
        self.m.grid('psb_lab',p,tex,loop=loop)
        if cast:
            self.solids.extend(np.stack([p[:-1,:-1],p[:-1,1:],p[1:,1:],p[1:,:-1]],
                                        axis=2).reshape(-1,4,3))

    def face(self,points,material):
        self.m.grid(material,np.array(points,float),np.array([[[0,1],[1,1]],[[0,0],[1,0]]]))

    def box(self,a,b,hue=ICE,v=.55,cast=True):
        assert np.all(np.subtract(b,a)>0),(a,b)
        corners = np.array([(x,y,z) for z in (a[2],b[2]) for y in (a[1],b[1])
                            for x in (a[0],b[0])])
        for indices,g in (([0,1,4,5],1.),([2,0,6,4],.77),([1,3,5,7],1.09),
                          ([3,2,7,6],.79),([2,3,0,1],.52),([4,5,6,7],1.38)):
            self.surface(corners[indices].reshape(2,2,3),hue,v*g*np.array([[.91],[1.045]]),cast)

    def lathe(self,x,y,z,hue,profile,n=20):
        # Real turns and beads around cups, drain pans, and rounded handles.
        r,h,shade = np.array(profile).T
        a = np.linspace(0.,2*pi,n+1)
        ring = np.stack((np.cos(a),np.sin(a),np.zeros_like(a)),axis=1)
        p = [x,y,z]+r[:,None,None]*ring+UP*h[:,None,None]
        light = .72+.56*(ring@self.light)+.29*gauss((a-3.81)/.26)+.15*gauss((a-5.81)/.24)
        self.surface(p,hue,shade[:,None]*light,loop=True)

    def tube(self,line,radius,hue=STEEL,gain=.6,n=8):
        line = np.asarray(line,float)
        r = np.broadcast_to(radius,(len(line),))
        a = np.linspace(0.,2*pi,n+1)
        p,values = [],[]
        axis = np.eye(3)[np.argmin(abs(line[1]-line[0]))]
        for j,t in enumerate(np.gradient(line,axis=0)):
            tangent = norm(t)
            v = norm(np.cross(tangent,axis))
            axis = norm(np.cross(v,tangent))
            ring = np.cos(a[:,None])*axis+np.sin(a[:,None])*v
            p.append(line[j]+r[j]*ring)
            values.append(gain*(.77+.52*(ring@self.light)))
        self.surface(p,hue,values,loop=True)

    def grille(self,x,y,z,w,h,rows):
        # A folded return and actual downward-angled louvres.
        self.box((x,y,z),(x+w,y+1.6,z+h),STEEL,.48)
        self.box((x+1,y-.2,z+1),(x+w-1,y,z+h-1),SHADOW,.19)
        for t in np.linspace(z+1.8,z+h-1.6,rows):
            self.surface([[(u,y-.85,t-.45) for u in (x+1,x+w-1)],
                          [(u,y-.22,t+.50) for u in (x+1,x+w-1)]],
                         STEEL,[[.25],[.64]],cast=False)

    def infrastructure(self):
        # Sliding service door with inset smoked viewing strip and pull.
        b = self.box
        b((197,162,FLOOR),(265,166.1,89),STEEL,.41)
        b((199,161.6,FLOOR),(263,162.2,87),SHADOW,.3)
        b((200,161.1,FLOOR+.55),(262,161.7,86),WHITE,.51)
        b((200,160.96,21),(262,161.13,39),LIME,.58)
        b((211,160.5,26),(225,161.1,73),SHADOW,.32)
        b((212,160.35,27),(224,160.53,72),PETROL,.29)
        b((212.45,160.16,28),(213.25,160.42,71),FOAM,.65)
        for h in (9,29):
            b((249,158,h),(251.6,161.4,h+1.6),STEEL,.42)
        self.tube([(250.2,158.2,8.5),(250.2,158.2,31.)],.91,STEEL,.84,10)
        b((194,157.5,88),(268,166,94),ICE,.42)
        self.grille(205,160.3,-13,50,12,6)
        self.grille(1,162.3,103,42,11,5)
        # Return cabinetry and utility shelving continue through the lateral views.
        b((-24,64,-19),(-3,158,91),STEEL,.35)
        for y in (65,96,127):
            b((-3.1,y,-16),(-1.6,y+29.,87),ICE,.5)
            b((-1.7,y,21),(-1.49,y+29.,39),LIME,.62)
            b((-1.6,y+21,28),(.05,y+23,42),SHADOW,.44)
            for z in range(72,81,3):
                b((-1.73,y+4,z),(-1.4,y+25,z+.8),STEEL,.29)
        for z in (16,47,78):
            b((260,32,z),(RIGHT+.1,118,z+1.75),ICE,.45)
            for y in (43,104):
                b((261,y,z-3),(RIGHT,y+2,z),STEEL,.39)
        for y,z in ((84,17.75),(66,48.75)):
            b((263,y-17,z),(283,y+17,z+15),OAK,.58)
            b((262.5,y-17.5,z+14),(283.5,y+17.5,z+16),WHITE,.51)
            b((262.7,y-4,z+9),(263.1,y+4,z+12),SHADOW,.41)

    def lamp(self):
        # Suspended grow light, two pairs of crimped cable hangers. The
        # diffusing sheet is uninterrupted from end cap to end cap.
        b = self.box
        for x in (48,140):
            b((x-2,66,145.5),(x+2,91,148.15),STEEL,.34)
            for y in (71,86):
                self.tube([(x,y,111),(x,y,146)],.44,STEEL,.44)
                self.tube([(x,y,111),(x,y,114)],.85,STEEL,.61)
        b((26,67,108),(162,90,112),STEEL,.47)
        b((25,66.45,107.8),(163,90.55,111.1),WHITE,.7)
        b((24.9,66.1,107.5),(163.1,90.8,108.23),OAK,.54)
        b((27,68,107.29),(161,89,107.63),SHADOW,.4)
        b((28,69,106.8),(160,88,107.46),OPAL,.99)
        for x in (29,151):
            for j in range(5):
                b((x+j*1.72,66.35,109),(x+j*1.72+.75,66.52,110.4),STEEL,.21,False)

    def bench(self):
        b = self.box
        for x in (16,207):
            for y in (54,99):
                b((x-2,y-2,-18.95),(x+2,y+2,17),ICE,.47)
                b((x-2.27,y-2.27,-20.3),(x+2.27,y+2.27,-17.5),SHADOW,.37)
                b((x-2.08,y-2.08,-17.5),(x+2.08,y+2.08,-15.6),STEEL,.63)
            b((x-1.6,55,-11.5),(x+1.6,99,-8.5),STEEL,.39)
        b((17,97,-11.5),(207,100,-8.5),STEEL,.35)
        b((18,52.4,10.4),(205,56,17.4),STEEL,.47)
        b((19,52.1,11.4),(204,52.47,16.3),SHADOW,.34)
        for start in (24,69,114,159):
            for x in range(start,start+39,3):
                b((x,51.96,12),(x+1.13,52.23,15.7),STEEL,.51,False)
        b((10,48,17),(213,106,17.36),SHADOW,.38)
        b((9,47,17.34),(214,107,19.92),OAK,.86)
        b((21,94,-8),(70,100,10),STEEL,.36)
        b((17,61,-10),(73,101,-8.1),STEEL,.43)
        b((24,66,-8.2),(63,96,6.6),PETROL,.52)
        b((23.71,65.4,5),(63.29,96.3,7),FOAM,.6)
        b((35,65.67,.9),(52,66.1,4.2),SHADOW,.3)

    def tray(self,x0,x1,y0,y1):
        self.box((x0,y0,20),(x1,y1,21.5),STEEL,.3)
        for y in (y0,y1-1.):
            self.box((x0,y,21.44),(x1,y+1.,23.4),FOAM,.46)
            self.box((x0-.12,y-.12,23.33),(x1+.12,y+1.12,23.68),ICE,.82)
        for x in (x0,x1-1.):
            self.box((x,y0+1,21.44),(x+1,y1-1,23.55),FOAM,.36)

    def pot(self,x,y,size,hue,base=21.47):
        r = size
        profile = [(a*r,h*r,g) for a,h,g in [
            (.025,.01,.18),(.69,0,.24),(.72,.04,.57),(.72,.16,.47),
            (.76,.17,.5),(.92,1.02,.75),(.92,1.06,.34),
            (1,1.06,.64),(1,1.24,.81),(.96,1.275,.95),(.84,1.275,.64),
            (.83,1.18,.35),(.83,.94,.18)]]
        self.lathe(x,y,base,hue,profile,26)
        z = base+1.145*r
        self.lathe(x,y,z,SOIL,[(.84*r,0,.28),(.46*r,.17,.51),(.015,.23,.48)],18)
        for i in range(11):
            a=self.rng.uniform(0,2*pi)
            rr=self.rng.uniform(.28,.79)*r
            cx,cy = x+rr*cos(a),y+rr*sin(a)
            self.lathe(cx,cy,z+.01,SOIL,[(.49,0,.43),(.16,.29,self.rng.uniform(.45,.94))],5)
        return np.array([x,y,z+.08])

    def blade(self,base,a,length,width,rise,droop,hue):
        # A folded lanceolate blade with a tapering, lit midrib. Varying
        # curvature reveals its underside when seen from below the bench.
        t=np.array([0.,.23,.49,.78,1.])
        d=np.array([cos(a),sin(a),0])
        mid=base+t[:,None]*length*d+(rise*t-droop*t*t)[:,None]*UP
        twist=self.rng.uniform(-.6,.6)
        across=np.cross(UP,d)+twist*UP
        w=width*np.array([.032,.74,1.,.61,.012])
        p=mid[:,None,:]+w[:,None,None]*np.array([-across,[0,0,.31],across])
        level = self.rng.uniform(.28,.52)+.14*cos(a-.3)
        g = np.array([-.24,-.05,.08,.23,.35])[:,None]+level
        self.surface(p,hue,g+[-.10,.19,.02])

    def bamboo(self,base,height,tilt,seed):
        rng=self.rng
        n=6
        points = np.column_stack((np.linspace(0,tilt,n+1),np.linspace(0,seed,n+1),
                                  np.linspace(-.1,height,n+1)))+base
        points[:,0] += .9*np.sin(np.linspace(0,2*pi,n+1))
        self.tube(points,np.linspace(1.02,.47,n+1),STEM,.82)
        for i,p in enumerate(points[1:],1):
            r=1.-.076*i
            self.lathe(*p,STEM,[(r,-.56,.36),(r+.16,-.26,.78),(r+.16,.17,.86),
                               (r,.27,.39)],9)
            if i<3:continue
            a = (pi if (i+int(seed))%2 else 0)+rng.uniform(-1.1,1.1)
            q = p+[cos(a)*rng.uniform(4.5,8),sin(a)*6.,rng.uniform(1.,4.)]
            self.tube([p,q],[.37,.15],STEM,.76,5)
            for j in range(4):
                self.blade(q,a+(j-1.5)*.62,rng.uniform(9.,16.),rng.uniform(1.21,2.38),
                           rng.uniform(4.2,12.),rng.uniform(5.,12.),self.rng.choice((LEAF,NEW)))

    def rosette(self,base,scale):
        for j in range(12):
            a=j*2.399+.73*base[0]
            stem=scale*(2.+.72*j)
            tip=base+np.array([3.8*cos(a),3.8*sin(a),stem])
            self.tube([base,tip],[.24,.16],STEM,.69,4)
            self.blade(tip,a,self.rng.uniform(6.,12.)*scale,
                       self.rng.uniform(1.72,3.8)*scale,scale*(6.+.47*j),
                       self.rng.uniform(4.,12.)*scale,LEAF if j<9 else NEW)

    def frond(self,base,a,height,reach,length,width,rise,droop,bank,hue):
        # Broad boat-shaped leaves on individual arched petioles. The angle
        # of each rib changes with the tangent so the blades can fold over.
        d=np.array([cos(a),sin(a),0])
        side=np.cross(UP,d)
        u=np.linspace(0,1,5)[:,None]
        stem=base+reach*d*u**1.5+height*UP*u
        self.tube(stem,np.linspace(.74,.37,len(stem)),STEM,.82,7)
        t=np.linspace(0,1,14)[:,None]
        yaw=self.rng.uniform(-.26,.26)
        rib=stem[-1]+length*t*d+(rise*t-droop*t*t)*UP+length*yaw*t*t*side
        tangent=np.gradient(rib,axis=0)
        tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
        normal=np.cross(tangent,side)
        roll=bank+.56*np.sin(t*3+a)
        across=side*np.cos(roll)+normal*np.sin(roll)
        up=normal*np.cos(roll)-side*np.sin(roll)
        r=width*(.013+np.sin(t*pi)**.65)*(1.12-.33*t)
        self.tube(rib,np.linspace(.29,.06,len(rib)),STEM,.93,5)
        for sign in (-1,1):
            wave=.13*np.sin(9*pi*t-a*2.+sign*2)
            edge=(1.+wave*.47)*r
            if self.rng.random()<.54:
                # The outermost edge of a mature leaf sometimes splits.
                edge[self.rng.randint(6,11)]*=.58
            pts=np.stack([rib,
                          rib+.52*r*sign*across+(.19+wave*.5)*r*up,
                          rib+edge*sign*across+(.04+wave)*r*up],axis=1)
            sun=.43+.19*t+.12*np.sin(4*t-a)+.16*(up@self.light)[:,None]
            folds=.07*np.sin(40*t+a)
            self.surface(pts,hue,sun+folds+np.array([.09,.035,-.09])*sign)

    def plants(self):
        # Young canes are set deeper than the foreground propagation tray.
        b=self.pot(36,86,11.8,SAGE,20.)
        self.bamboo(b+[-3,.4,0],32.,-7.,3.)
        self.bamboo(b+[1,-2,0],46.,6.,-3.)
        self.tray(59,89,52,77)
        self.rosette(self.pot(75,64,8.7,CLAY),1.08)
        b=self.pot(107,83,16.,WHITE,20.)
        for p in (
            (2.01,25, 8,17,7.5, 33,18,-.34,LEAF),
            ( .61,28, 8,19,7.8, 41,17,-.41,NEW),
            (3.05,22,12,24,7.8, 34,23, .52,NEW),
            (-.13,18,14,24,8.4, 23,23,-.83,LEAF),
            (3.67,16,10,19,7.7, 27,30, .71,LEAF),
            (1.24,15,12,16,6.1, 25,24, .65,LEAF),
            (-.87,14,12,18,7.1, 24,34,-.48,NEW),
            (-2.32,10, 7,14,6.2, 20,27, .38,LEAF),
            (-1.49,18, 8,13,5.3, 26,20,-.26,LEAF),
            (-.41, 9,10,16,6.6, 12,24,-.58,LEAF),
            (-1.97,23, 8,16,6.2, 31,21, .53,NEW)):
            self.frond(b+np.array([2.75*cos(p[0]),2.75*sin(p[0]),0.]),*p)

    def can(self):
        # A copper watering can with rolled rims, curved bail, tapered spout
        # and a dark open mouth. Every section meets the neighboring part.
        x,y,z = 187.,72.,20.
        self.lathe(x,y,z,BRASS,[(8.55,0,.26),(9.05,.4,.6),(9.05,1.,.8),
                    (8.85,1.15,.41),(8.85,2.,.56),(8.85,9.,.73),
                    (8.85,11.48,.61),(8.93,11.76,.39),(9.,12.,.89),
                    (9.,12.72,.97),(7.7,13.2,.7),(5.,13.4,.84),(4.9,12.7,.32)],28)
        self.lathe(x,y,z,SHADOW,[(5.1,12.56,.25),(.01,12.56,.15)])
        a=np.linspace(0,pi,15)
        self.tube(np.column_stack((x+7.7*np.cos(a),np.full(15,y+1.),
                                  z+12.6+10.75*np.sin(a))),.81,BRASS,.89,9)
        self.tube([[x-8.,y,z+3.4],[x-11.9,y,z+6.6],[x-12.6,y,z+10.8],
                   [x-10,y,z+12.95],[x-7.5,y,z+12.38]],.8,BRASS,.83,8)
        self.tube([[x+7.6,y,z+2.4],[x+11,y,z+4.2],[x+25.5,y,z+19.2]],
                  [2.4,2.1,.88],BRASS,.86,10)
        self.tube([[x+24.9,y,z+18.6],[x+25.8,y,z+19.5]],1.2,STEEL,.92,10)
        self.tube([[x+25.8,y,z+19.5],[x+26,y,z+19.7]],[1.15,.02],SHADOW,.23,10)

    def shadow(self,rectangle,plane,axis,shape,ray,blur):
        # Trace the actual table, handles, and individual leaf silhouettes
        # onto this receiver, with a different soft penumbra per distance.
        i,j = [k for k in range(3) if k!=axis]
        points = np.asarray(self.solids)
        points = points[np.min((plane-points[...,axis])*ray[axis],axis=1)>.04]
        points = points+(plane-points[...,axis:axis+1])*np.array(ray)/ray[axis]
        a,b,c,d = rectangle
        width,height = shape
        x = (points[...,i]-a)*width/(c-a)
        y = (d-points[...,j])*height/(d-b)
        im = Image.new('L',shape)
        draw = ImageDraw.Draw(im)
        for quad in np.stack((x,y),axis=2).reshape(-1,8):
            draw.polygon(quad.tolist(),fill=255)
        return np.asarray(im.filter(ImageFilter.GaussianBlur(blur)),dtype='f')/255.

    def receiver(self,name,rect,plane,axis,shape):
        i,j=[k for k in range(3) if k!=axis]
        a,b,c,d = rect
        u,v = uv(*shape)
        x,y = a+(c-a)*u,d-(d-b)*v
        def seam(x):
            return gauss(((x+32)%64-32)/.23)
        edge = np.minimum.reduce((x-a,c-x,y-b,d-y))
        ao = 1.-.255*np.exp(-edge/8.5)
        coords = [plane]*3
        coords[i],coords[j] = x,y
        glow,sun = light_field(*coords)
        if name=='surface':
            key = self.shadow(rect,plane,axis,shape,SUN,3.8)
            wash = gauss((x-91.)/88)*gauss((y-77.)/39.)
            rgb = mix((110,90,75),(221,188,128),wash)
            rgb += ash(x,y)[...,None]
            rgb += (sun*(1.-key))[...,None]*[47,41,26]
            ao -= .29*self.shadow(rect,plane,2,shape,[.25,.18,-1],1.45)
            ao -= .26*self.shadow(rect,plane,2,shape,[0.,0.,-1],8.)
            ao -= .12*key
        elif axis==2:
            wash = gauss((x-108)/144)*gauss((y-73)/77)
            rgb = mix((62,78,87),(152,156,147),wash)
            ao -= .21*(seam(x-16)+seam(y))
            if name=='floor':
                ao -= .24*self.shadow(rect,plane,2,shape,[.26,.18,-1],3.75)
                ao -= .29*self.shadow(rect,plane,2,shape,[0,0,-1],13)
                for k in (16,207):
                    for h in (54,99):
                        ao -= .27*gauss((x-k)/5.)*gauss((y-h)/5.)
        else:
            wash = gauss((x-91)/121)*gauss((y-64)/70)
            rgb = mix((69,81,88),(171,150,118),wash)
            rgb += ash(x,y)[...,None]*(.58+.42*wash[...,None])
            rgb = mix(rgb,mix((83,97,105),(184,172,140),glow),y>120)
            stripe = (y>90)&(y<120)
            rgb = mix(rgb,mix((61,92,16),(151,185,26),glow),stripe)
            ao -= .17*(seam(x-18.)+seam(y-25.))
            ao -= .27*gauss((y-120.)/.56)+.14*gauss((y-89.96)/.57)
            ao -= .23*gauss((y+18.)/5.)
            if name=='back':
                key = self.shadow(rect,plane,axis,shape,SUN,4.7)
                ao -= .21*key
                ao -= .18*self.shadow(rect,plane,axis,shape,[.13,1,-.08],11.)
                ao -= .18*gauss((x-227)/43)*gauss((y-31)/67)
                bounce = .64*glow*gauss((y-72.)/40.)
                rgb += (bounce+sun*(1.-key))[...,None]*[100,80,54]
            if name=='left':
                ao -= .26*gauss((x-101)/57)*gauss((y-49)/64)
            if name=='right':
                ao -= .24*self.shadow(rect,plane,axis,shape,[1,.09,-.54],4.7)
        rgb *= np.maximum(ao,.23)[...,None]
        rgb += .84*fbm(u,v,32,32,3,.63,4)[...,None]
        mat = 'psb_'+name
        write_model_texture(mat,rgb,plus=TINT,clamp=True)
        p = np.zeros((2,2,3))
        p[...,i] = [a,c]
        p[...,j] = [[b],[d]]
        p[...,axis] = plane
        self.face(p,mat)

    def room(self):
        # Continuous returns behind the viewer's glazing. Close the corners
        # and both lips so oblique or crouched cameras never see a back edge.
        for a,b,c,d in ((LEFT,FLOOR,0,CEILING),(224,FLOOR,RIGHT,CEILING),
                        (0,FLOOR,224,0),(0,128,224,CEILING)):
            self.surface([[(x,.35,z) for x in (a,c)] for z in (b,d)],ICE,.4,False)
        self.receiver('surface',(9,47,214,107),20.,2,(1024,256))
        self.receiver('back',(LEFT,FLOOR,RIGHT,CEILING),BACK,1,(1024,512))
        for name,x in [('left',LEFT),('right',RIGHT)]:
            self.receiver(name,(.35,FLOOR,BACK,CEILING),x,0,(512,512))
        self.receiver('floor',(LEFT,.35,RIGHT,BACK),FLOOR,2,(512,256))
        self.receiver('ceiling',(LEFT,.35,RIGHT,BACK),CEILING,2,(512,256))
        for x in (LEFT+1.5,RIGHT-1.5):
            self.box((x-1.5,.4,FLOOR),(x+1.5,BACK,-14),STEEL,.39)
            self.box((x-2,.4,140),(x+2,BACK,148.01),ICE,.64)
        self.box((LEFT,162,140),(RIGHT,166,148),ICE,.54)
        self.box((LEFT,163,FLOOR),(197,166,-14),STEEL,.39)


def studio(mesh):
    palette()
    room = Shop(mesh)
    room.infrastructure()
    room.lamp()
    room.bench()
    room.plants()
    room.can()
    room.room()
