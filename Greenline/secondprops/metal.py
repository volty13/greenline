"""Procedural enamel, spun aluminium and utility hardware for the second yards.

All meshes are authored in local Source units. Use the existing mid freight
pigment table, including the bluish skylight and ivory shoulder. The daylight
bake uses the compiled surfaces for pipework and simpler proxies elsewhere.
"""
import numpy as np
from conduit import _path
from finish import Finish,WHITE,LEAF,STEEL,SEAL,ALLOY,PEARL,LENS,LINER,X,Y,Z
from scipy.spatial.transform import Rotation

SUN = np.array([-.45,.62,1.])
SUN /= np.linalg.norm(SUN)
O = np.zeros(3)


class Metal(Finish):
    def __init__(self,stem,angles=None,*,mesh_shadow=False):
        super().__init__(stem)
        self.name='sy_'+stem
        self.mesh_shadow=mesh_shadow
        self.rods=[]
        self.sky=Z
        self.sun=None
        if angles is not None:
            p,y,r=angles
            inv=Rotation.from_euler('ZYX',[y,p,r],degrees=True).inv()
            self.sky=inv.apply(Z)
            self.sun=inv.apply(SUN)

    def shade(self,n,gain):
        h=n@self.sky
        if self.sun is None:
            # Repeated pieces in both orientations reflect the overhead sky.
            sun=.85*h
            l=.565+.07*h+.11*np.maximum(sun,0)
        else:
            sun=n@self.sun
            l=.54+.075*h+.218*np.maximum(sun,0)+.028*np.tanh(sun*7)
        shine=.098*np.exp(-((sun-.68)/.135)**2)+.052*np.exp(-((h-.78)/.17)**2)
        return (l+shine)*gain

    def box(self,color,lo,hi,gain=1.,cast=False):
        assert np.all(np.subtract(hi,lo)>0),(self.name,lo,hi)
        for k in range(3):
            u,v=(k+1)%3,(k+2)%3
            for sign in (-1,1):
                p=np.empty((2,2,3))
                p[...,k]=lo[k] if sign<0 else hi[k]
                p[...,u]=[lo[u],hi[u]][::sign]
                p[...,v]=[[lo[v]],[hi[v]]]
                height=p@self.sky
                ao=1.-.15*np.exp(-(height-height.min())/9) if np.ptp(height)>1 else 1.
                l=self.shade(np.eye(3)[k]*sign,gain*ao)
                self.panel(color,p,l)
        if cast:self.caster(lo,hi)

    def turn(self,color,rings,center=O,axis=Z,n=24,cast=False):
        theta=np.linspace(0,2*np.pi,n+1)
        u=X if abs(axis[0])<.9 else Y
        u=u-axis*(axis@u)
        u/=np.linalg.norm(u)
        v=np.cross(axis,u)
        d=np.cos(theta)[:,None]*u+np.sin(theta)[:,None]*v
        h,r,g=np.asarray(rings,float).T
        p=center+h[:,None,None]*axis+r[:,None,None]*d
        slope=np.gradient(np.c_[h,r],axis=0)
        slope/=np.maximum(1e-8,np.linalg.norm(slope,axis=1,keepdims=True))
        norms=d*slope[:,None,0,None]-axis*slope[:,None,1,None]
        self.panel(color,p,self.shade(norms,g[:,None]),True)
        if cast:self.rods.append((center+min(h)*axis,center+max(h)*axis,np.max(r)))

    def rod(self,a,b,r,color=WHITE,gain=1,n=10,cast=True):
        a,b=np.asarray(a),np.asarray(b)
        L=np.linalg.norm(b-a)
        self.turn(color,[(0,r,.76*gain),(.06*L,r,gain),(.94*L,r,gain),(L,r,.76*gain)],
                  a,(b-a)/L,n,cast)

    def tube(self,pts,radius,bend,binormal=Y,collar=0.):
        # Quarter-round sweep with separate slip joints at each connection.
        cen,dirs,t=_path(pts,bend)
        theta=np.linspace(0,2*np.pi,33)[None,:,None]
        normals=np.cos(theta)*binormal+np.sin(theta)*np.cross(dirs,binormal)[:,None]
        p=cen[:,None]+normals*radius
        ao=1.-.21*np.exp(-np.minimum(t,t[-1]-t)[:,None]/2)
        self.panel(WHITE,p,self.shade(normals,ao),True)
        # Separate sun-facing strips leave wedges of light between tangents.
        # Use the shared rings of the finished tube, including its collars.
        self.mesh_shadow=True
        if collar:
            for pos,axis in [(cen[0],dirs[0]),(cen[-1],-dirs[-1])]:
                self.turn(WHITE,[(0,.02,.72),(0,collar-.44,.91),(.4,collar,1.12),
                                 (4.38,collar,1.04),(4.87,collar-.46,.91),
                                 (4.92,radius-.16,.72)],pos,axis,n=32)
                self.turn(ALLOY,[(1.27,collar+.06,.84),(1.91,collar+.06,.86)],pos,axis,n=32)


def shutter_lamp():
    """The host lamp has a 19.5 degree roll. Counter-rotate the diffuser
    about the original glow point, so all four canopy lights read level."""
    rot=Rotation.from_euler('X',19.5,degrees=True)
    class Gate(Metal):
        def panel(self,color,xyz,brightness,loop=False):
            xyz=np.asarray(xyz)
            p=rot.inv().apply(xyz.reshape(-1,3)).reshape(xyz.shape)
            super().panel(color,p,brightness,loop)
    m=Gate('gate')
    center=rot.apply([0.,-65.,-8.])
    # Mounts on the four lintels have different insets into the facade.
    m.box(PEARL,[-3.,-52.,-1.6],[3.,1.,2.1],1.07,True)
    m.box(ALLOY,[-4.5,-50.,-2.7],[4.5,-46.,3.2])
    x,y,z=center
    m.caster([-18.5,y-14,z+1.53],[18.5,y+14,z+8.8])
    from fittings import smd
    from mesh import vertex
    def ring(r,d):
        arc=np.arange(4)[:,None]*np.pi/2+np.linspace(0,np.pi/2,6)
        p=center+(13.*np.array([1.,-1.,-1.,1.])[:,None,None]+r*np.cos(arc)[...,None])*X
        p=p+(8.5*np.array([1.,1.,-1.,-1.])[:,None,None]+r*np.sin(arc)[...,None])*Y+d*Z
        return np.vstack((p.reshape(-1,3),p[0,0]))
    def lid(loop,key,uv,axis):
        center=loop[:-1].mean(0)
        normal=smd(rot.inv().apply(axis))
        p=smd(rot.inv().apply(np.vstack((loop,center))))
        m.pos.extend(p)
        a=[vertex(q,normal,uv) for q in p]
        for i in range(len(loop)-1):
            m.tri.append(key+'\n'+a[-1]+a[i]+a[i+1])
    def sweep(color,profile):
        p=[ring(r,d) for r,d,_ in profile]
        m.panel(color,p,np.array([v for _,_,v in profile])[:,None],True)
        return p[-1]
    top=sweep(WHITE,[(5.1,1.3,.46),(5.76,1.97,.6),(5.76,5.51,.64),
                    (5.17,7.63,.69),(4.1,8.82,.81)])
    lid(top,'mc_enamel',(.82,.0625),Z)
    sweep(ALLOY,[(5.93,2.52,.46),(5.93,3.54,.63)])
    sweep(SEAL,[(5.1,1.3,.6),(4.7,.75,.66),(3.4,.75,.72)])
    lens=np.stack([ring(3.47,.76),ring(3.14,.42),ring(2.4,.22)])
    uv=np.empty(lens.shape[:2]+(2,))
    uv[...,0]=.5
    uv[...,1]=np.array([.035,.25,.71])[:,None]
    m.grid('pl_opal',smd(rot.inv().apply(lens.reshape(-1,3)).reshape(lens.shape)),uv,loop=True)
    lid(lens[-1],'pl_opal',(.5,.71),-Z)
    # A shallow taper on the neck joins the horizontal arm to the shade.
    m.box(WHITE,[-6.2,y+7.5,z+8.5],[6.2,y+13.2,1.7],1.1)
    m.shadow=rot.inv().apply(np.asarray(m.shadow).reshape(-1,3)).reshape(-1,3,3).tolist()
    return m


def downpipe():
    m=Metal('riser',mesh_shadow=True)
    c=-15.5*Y
    # Solid paired canisters on the angled wall. Preserve the open gap
    # between the upper wall outlets and the cabinet bases.
    m.turn(WHITE,[(-115,32.6,.65),(-112,32.75,.71),(-100,32.6,1.),
                  (27,32.6,1.06),(91,32.6,.99),(103,32.6,.77),
                  (104,32.6,.70)],c,n=40)
    for z in (-111.,-42.,30.):
        m.turn(ALLOY,[(z,32.57,.81),(z+.4,33.42,.9),(z+2.3,33.42,1.1),
                      (z+2.8,32.57,.86)],c,n=40)
    m.turn(LEAF,[(77,32.71,.9),(85,32.71,1.19)],c,n=40)
    m.turn(WHITE,[(101,32.55,.70),(101.5,33.75,1.),(109.66,33.75,1.08),
                  (111.,30.5,1.06),(113.4,14.,1.),(113.68,.04,1.05)],c,n=40)
    m.turn(WHITE,[(2,24.7,.64),(25,24.7,.92),(50,24.7,.76)],59.5*Z,Y,28)
    m.box(ALLOY,[-33.72,44.,26.5],[33.72,49.21,92.35],.99)
    return m


def elbow():
    m=Metal('return')
    m.tube([[-.24,0,0],[28.,0,0],[28.,0,-28.24]],12.53,24,Y,16.58)
    return m


def steam(length):
    m=Metal('feed'+str(length))
    m.tube([[-.46,0,0],[length+.46,0,0]],12.7,0,Y,16.96)
    return m


def corner(length):
    m=Metal('bend'+str(length))
    x=16.-length*.5
    m.tube([[.32,0,0],[x,0,0],[x,0,16.-length-.47]],12.62,24,Y,16.85)
    return m


def intake():
    m=Metal('intake')
    m.tube([[0.,-16.,-80.76],[0.,-16.,48.5],[0.,48.,48.5]],24.28,42.,X)
    m.box(PEARL,[-32.,44.,16.5],[32.,48.4,80.5],.95)
    m.turn(WHITE,[(42,24.,.82),(42.5,27.5,1.),(44.5,27.5,.81)],48.5*Z,Y)
    for z in (-80.,-37.):
        m.turn(ALLOY,[(z,24.,.76),(z+.9,25.8,1.),(z+4.2,25.8,1.13),
                      (z+5.,24.,.87)],-16.*Y)
    m.turn(LEAF,[(-27.,24.52,.95),(-21.8,24.52,1.12)],-16.*Y,n=32)
    return m


def grille():
    m=Metal('grille')
    m.box(WHITE,[-.4,-32.,-32.],[7.,32.,32.],1.05,True)
    m.box(SEAL,[6.,-28.,-28.],[7.3,28.,28.],1.12)
    for k in range(7):
        z=-25.+k*8.
        m.box(ALLOY,[6.7,-27.9,z],[10.,27.9,z+4.],1.06)
        m.box(WHITE,[9.8,-27.7,z+3.46],[10.17,27.7,z+4.16],1.1)
    return m


def ventilator():
    m=Metal('hvac')
    m.box(ALLOY,[-143,-46,-.3],[143,46,25],.89,True)
    m.box(PEARL,[-147,-48,19.5],[147,48,128],.94,True)
    m.box(WHITE,[-149,-49,121],[149,49,128.8],1.07)
    for x in (-98.,0.,98.):
        for sign in (-1.,1.):
            pos=(sign*48.,sign*50.)
            a,b=sorted(pos)
            m.box(WHITE,[x-47.6,a-.05,24],[x+47.6,b+.05,115],1.06)
            a,b=sorted((sign*49.7,sign*50.3))
            m.box(LEAF,[x-41.,a,99.],[x+41.,b,104.],1.08)
            m.box(LINER,[x-37,a-.08,38.],[x+37,b+.08,62.],.83)
            for k in range(4):
                z=40.+5.7*k
                m.box(ALLOY,[x-36.91,a-.6,z],[x+36.91,b+.6,z+3.8],1.04)
        m.turn(PEARL,[(128.,43.,.93),(134.,43.,1.),(135.,41.,1.06),
                      (135.,36.,.99),(132.,35.,.75),(132.,.04,.63)],x*X)
        for offset in range(0,35,7):
            w=np.sqrt(36.**2-offset**2)
            for y in ([-offset,offset] if offset else [0]):
                m.box(WHITE,[x-w,y-.81,132.37],[x+w,y+.81,135.],1.1)
    return m
