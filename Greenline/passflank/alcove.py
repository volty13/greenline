"""The glazed seating bay. Positive V faces away from the passage."""
from math import sin,cos,pi
import numpy as np
import surfaces
from surfaces import (MINT,INK,CHAR,WHITE,COOL,WOOD,LIME,WARM,LAMP,FABRIC,
                      GOLD,PAPER,TEAL,DARK)


class Bench:
    def __init__(self,m):
        self.m=m
        self.cast=[]
        self.contacts=[]
        self.pose()

    def pose(self,x=0.,y=0.,angle=0.):
        a=angle*pi/180
        self.pivot=np.array([x,y,0.])
        self.rot=np.array([[cos(a),sin(a),0.],[-sin(a),cos(a),0.],[0.,0.,1.]])

    def world(self,p):
        return np.asarray(p)@self.rot+self.pivot

    def shade(self,points,material,value,loop=False):
        p=self.world(points)
        uv=np.empty(p.shape[:2]+(2,))
        uv[...,0]=np.clip(value,.012,1.30)/1.31
        uv[...,1]=(material+.5)/16.
        self.m.grid('pf_paints',p,uv,loop=loop)

    def texture(self,mat,p):
        self.m.grid('pf_'+mat,self.world(p),[[[0.,1.],[1.,1.]],[[0.,0.],[1.,0.]]])

    def face(self,mat,x,y,z):
        self.texture(mat,[[(i,y,j) for i in x] for j in z])

    def surface(self,mat,x,y,z):
        self.texture(mat,[[(i,j,z) for i in x] for j in y])

    def box(self,a,b,col=WHITE,t=1.,shadow=False):
        x,y,z=a
        u,v,w=b
        assert x<u and y<v and z<w,(a,b)
        pts=np.array([[i,j,k] for k in (z,w) for j in (y,v) for i in (x,u)])
        for ids,g in [([0,1,4,5],.85),([2,0,6,4],.68),([1,3,5,7],.78),
                      ([3,2,7,6],.92),([2,3,0,1],.54),([4,5,6,7],1.05)]:
            p=pts[ids].reshape(2,2,3)
            self.shade(p,col,g*t*np.array([[.91,.92],[1.,1.01]]))
            if shadow:
                w=self.world(p.reshape(4,3))
                self.cast.extend(w[[[0,1,3],[0,2,3]]])
        if z<.1:
            a,b,_=self.world([(x+u)/2,(y+v)/2,0])
            self.contacts.append((a,b,(u-x)/2,(v-y)/2,3.8,.47))

    def turned(self,a,b,radius,col=CHAR,t=1.,n=10):
        a,b=np.array(a,float),np.array(b,float)
        axis=(b-a)/np.linalg.norm(b-a)
        u=np.cross(axis,[1,0,0] if abs(axis[0])<.9 else [0,1,0])
        u/=np.linalg.norm(u)
        theta=np.linspace(0,2*pi,n+1)
        radial=np.outer(np.cos(theta),u)+np.outer(np.sin(theta),np.cross(axis,u))
        r,s=radius if isinstance(radius,tuple) else (radius,radius)
        gain=.77+radial@[.17,.08,.28]
        self.shade([a+r*radial,b+s*radial],col,t*gain,True)
        for p,k,sign in [(a,r,-1),(b,s,1)]:
            self.shade([p+k*radial,p+.003*radial],col,t*(.82+sign*.22*axis[2]),True)


def room(m):
    b=m.box
    m.face('rear',(-8.,264.),194.,(0.,168.))
    m.texture('side',[[(-8.,y,z) for y in (0.,194.)] for z in (0.,168.)])
    m.texture('return',[[(264.,y,z) for y in (0.,194.)] for z in (0.,168.)])
    m.surface('lid',(-8.,264.),(0.,194.),168.)
    b((52.,52.,164.),(215.,192.,167.99),COOL,.74)
    m.surface('diffuser',(55.,212.),(56.,190.),163.92)
    for x in (79.,172.):
        b((x-1.9,55.25,162.),(x+1.9,190.5,164.),WHITE)
    # Porcelain stepped reveal around the clerestory.
    b((-7.96,4.5,160.4),(263.99,53.,167.97),WHITE,1.08)
    m.surface('strip',(-7.,263.),(41.8,46.94),160.19)
    b((-7.94,4.1,158.7),(263.97,40.5,161.),COOL,1.22)
    b((-7.94,189.5,139.),(263.38,194.,145.),WHITE)
    m.surface('strip',(-7.3,263.),(190.,192.2),138.94)
    # Solid z-shaped return creates a long parallax line into a lower-lit hall.
    run=np.r_[0.,np.linspace(149.,149.+19.*pi/2,24),204.]
    t=np.clip((run-149.)/19.,0.,pi/2)
    x=-8.+np.minimum(run,149.)+19*np.sin(t)
    y=119.+19.*(1.-np.cos(t))+np.maximum(run-149.-19*pi/2,0.)
    q=np.stack((x,y,x*0.),-1)
    uv=np.stack(np.meshgrid(run/204.,[1.,0.]),axis=-1)
    m.m.grid('pf_plaster',[q+[0,0,10.],q+[0,0,142.]],uv)
    m.shade([q+[0,0,142.],q+[0,0,143.]],WHITE,1.)
    # Recessed clerestory follows the curve in the plaster.
    q2=q+np.stack((-1.4*np.sin(t),1.4*np.cos(t),t*0.),-1)
    m.shade([q+[0,0,143.],q2+[0,0,143.]],WHITE,1.04)
    m.m.grid('pf_frost',[q2+[0,0,143.],q2+[0,0,161.]],uv)
    m.shade([q2+[0,0,161.],q2+[0,0,163.]],WHITE,1.13)
    m.shade([q2+[0,0,163.],q+[0,0,163.]],WARM,1.06)
    m.shade([q+[0,0,163.],q+[0,0,168.]],COOL,.69)
    b((-7.9,159.,10.),(158.21,163.,163.),WARM)
    # Pocket door on the far axis. A single narrow channel of backlit glass.
    b((181.,189.55,10.),(241.,193.98,122.),DARK,.84)
    b((183.,188.52,10.5),(239.,190.,120.1),WOOD)
    m.face('door',(183.03,238.96),188.4,(10.6,120.))
    b((223.,187.65,33.),(233.,188.78,115.),CHAR)
    m.face('frost',(223.85,232.15),187.6,(33.88,114.1))
    b((187.,187.32,43.2),(190.5,188.66,59.),DARK)
    m.turned((188.8,187.88,55.),(188.8,185.,55.),.9,WHITE)
    m.turned((188.8,185.,55.),(198.2,185.,55.),.96,WHITE)
    b((248.,105.,10.),(263.8,193.87,138.),COOL,1.03,True)
    b((246.8,104.,135.),(263.81,193.92,139.),WHITE)
    m.texture('reveal',[[(247.83,y,z) for y in (105.,193.65)] for z in (10.,135.)])
    m.texture('strip',[[(247.75,y,z) for y in (106.2,192.)] for z in (133.4,134.88)])
    b((247.55,104.81,10.05),(263.7,193.59,14.4),CHAR,1.01)


def bench(m):
    b=m.box
    # Recessed plinth with a warm low strip under the cantilever.
    b((57.,96.,10.),(147.,118.91,31.),CHAR,.74,True)
    b((50.6,87.74,21.),(160.8,118.87,31.72),CHAR,.72)
    b((54.,93.9,17.1),(156.,115.4,21.21),WHITE)
    m.face('strip',(57.,150.),93.84,(18.32,19.74))
    b((50.23,87.3,30.),(160.68,118.79,32.),DARK,.87,True)
    for i in range(7):
        a=87.+i*4.54
        b((50.,a,31.25),(161.,a+4.13,33.86),WOOD,.94)
        p=np.array([[[x,y,34.03] for x in (50.,161.)] for y in (a,a+4.13)])
        m.m.grid('pf_seat',p,np.stack([(p[...,0]-50.)/111.,(119.-p[...,1])/32.],-1))
    for z in [21.72,25.9,30.08]:
        b((50.,86.62,z),(161.,87.56,z+3.77),WOOD,.84)
        p=np.array([[[x,86.42,h] for x in (50.,161.)] for h in (z,z+3.77)])
        m.m.grid('pf_edge',p,np.stack([(p[...,0]-50.)/111.,(p[...,2]-15.)/20.],-1))
    # Upholstered back with a rounded crown, offset seam and slight recline.
    b((65.63,116.3,33.84),(139.4,118.85,62.9),FABRIC,.72)
    for left,right in [(65.,106.),(106.34,140.)]:
        u,v=np.meshgrid([0.,.008,.028,.052,.23,.7,.949,.971,.993,1.],
                        [0.,.033,.061,.16,.38,.72,.92,.966,.985,1.])
        xround=np.maximum(0.,abs(v-.5)-.4)*10.
        zround=np.maximum(0.,abs(u-.5)-.42)*12.5
        xx=left+(right-left)*u+(1.-2.*u)*xround**3*1.7
        zz=34.+v*31.8+(1.-2.*v)*zround**3*1.66
        edge=np.minimum.reduce([u,1-u,v,1-v])
        yy=108.+4.*v+3.64*np.exp(-edge*39.)-.84*np.sin(pi*v)
        p=np.stack([xx,yy,zz],-1)
        uv=np.stack([(xx-65.)/75.,1.-v],-1)
        m.m.grid('pf_pad',p,uv)
        for q in (p[0],p[-1],p[:,0],p[:,-1]):
            r=q.copy()
            r[:,1]=118.99
            m.shade([q,r],FABRIC,.98)


def fig(m):
    b=m.box
    rng=np.random.default_rng(413)
    # One planter of satin-fired clay with a sparse, angular crown.
    origin=np.array([41.,61.,0.])
    m.pose(*origin[:2])
    theta=np.linspace(0,2*pi,41)
    r=np.stack([np.cos(theta),np.sin(theta),np.zeros(len(theta))],-1)
    profile=np.array([[10.,9.1,.38],[10.5,9.4,.51],[12.,11.4,.69],
                      [16.,13.4,.8],[20.,14.1,.94],[35.,14.8,.99],
                      [36.1,14.4,1.2],[36.3,13.3,1.16],[34.6,12.9,.61]])
    p=r*profile[:,1,None,None]+profile[:,0,None,None]*[0,0,1]
    m.shade(p,WHITE,profile[:,2,None]*(.77+.22*r[:,0]+.16*r[:,1]),True)
    m.turned((0.,0.,33.),(0.,0.,34.67),13.1,DARK,n=32)
    for i in range(12):
        t=i*2*pi/12
        q=np.array([[0,0,10.],[14*cos(t),14*sin(t),36.],[14*cos(t+pi/6),14*sin(t+pi/6),36.]])
        m.cast.append(q+origin)
    def branch(a,c,width):
        m.turned(a,c,(width,width*.64),GOLD,.77,7)
    def twig(a,c):
        branch(a,c,.44)
        for i in range(9):
            angle=i*2.39
            size=rng.uniform(8.,13.4)
            base=np.array(a)+(np.subtract(c,a))*(.21+i*.097)
            direction=np.array([cos(angle),sin(angle),rng.uniform(-.72,.46)])
            width=np.array([-sin(angle),cos(angle),.34])*size*.212
            t=np.array([0.,.3,.57,.79,1.])
            spine=base+np.outer(t,direction)*size+np.outer(np.sin(pi*t),[0,0,size*.22])
            scale=np.sin(pi*t)*.99+.024
            leaf=spine[:,None,:]+scale[:,None,None]*np.array([-width,[0,0,.53],width])
            col=[TEAL,FABRIC,LIME,TEAL,FABRIC][i%5]
            m.shade(leaf,col,np.outer([.57,.82,1.,1.02,.92],[.86,1.04,.91])*rng.uniform(.63,1.06))
            m.cast.extend((leaf[[0,2,2],[1,0,2]]+origin,leaf[[4,2,2],[1,0,2]]+origin))
    trunk=[[0.,0.,33.],[-1.,-1.,57.],[3.,1.,76.],[1.,2.,94.],[5.,.3,108.]]
    for i,(a,c) in enumerate(zip(trunk,trunk[1:])):branch(a,c,1.44-i*.24)
    for idx,elbow,tip in [(1,[10,1,69],[17,0,80]),(2,[-9,1,83],[-16,4,91]),
                          (2,[8,-11,84],[18,-16,92]),(3,[-5,7,101],[-10,9,110]),
                          (4,[14,2,112],[19,4,119]),(4,[2,-1,116],[6,-4,126])]:
        branch(trunk[idx],elbow,.65)
        twig(elbow,tip)
        twig(elbow,np.array(tip)+rng.uniform([-5.,-12.,-7.],[6.,5.,4.]))
    m.pose()


def interior(mesh):
    surfaces.base()
    surfaces.walls()
    surfaces.bench()
    m=Bench(mesh)
    room(m)
    bench(m)
    fig(m)
    surfaces.floor(m)
    return [t for t in m.cast if np.min(t[:,1])<99.]
