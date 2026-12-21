"""Greenline corridor hardware. All dimensions in local Source units.

The existing enamel table has two rows for cool alloy and porcelain, two
for glass and green paint, and a dark gasket. Shape the highlights in the
cross-sections to stay legible in either of the game's lighting modes.
"""
import numpy as np
from mesh import Mesh, vertex
from fittings import smd, X, Y, Z

WHITE,LEAF,STEEL,SEAL,ALLOY,PEARL,LENS,LINER=range(8)


class Finish(Mesh):
    def __init__(self,name):
        super().__init__('pc_'+name)
        self.shadow=[]

    def panel(self,color,xyz,brightness,loop=False):
        pts=np.asarray(xyz,float)
        uv=np.empty(pts.shape[:2]+(2,))
        uv[...,0]=np.clip(brightness,.015,.985)
        uv[...,1]=(color+.5)/8
        self.grid('mc_enamel',smd(pts),uv,loop=loop)

    def caster(self,lo,hi):
        b=np.array(np.indices((2,2,2))).reshape(3,-1).T
        p=lo*(1-b)+hi*b
        self.shadow.extend(p[np.array([[0,1,3],[0,2,3],[4,5,7],[4,6,7],
                                       [0,4,5],[0,1,5],[2,3,7],[2,6,7],
                                       [0,4,6],[0,2,6],[1,3,7],[1,5,7]])])

    def box(self,color,lo,hi,gain=1.,cast=False):
        assert np.all(np.subtract(hi,lo)>0),(self.name,lo,hi)
        for k in range(3):
            u,v=(k+1)%3,(k+2)%3
            for sign in (-1,1):
                p=np.empty((2,2,3))
                p[...,k]=lo[k] if sign<0 else hi[k]
                p[...,u]=[lo[u],hi[u]][::sign]
                p[...,v]=[[lo[v]],[hi[v]]]
                # Roll the lower edge into the soft occlusion on the base.
                factor=.58+(.145 if k==2 else .035)*sign
                light=factor if k==2 else factor*np.array([[.91],[1.06]])
                self.panel(color,p,light*gain)
        if cast:self.caster(lo,hi)

    def turned(self,color,center,rings,n=24,axis=Z,cast=False):
        # Distance along axis, radius, contact shading.
        theta=np.linspace(0,2*np.pi,n+1)
        u=X if abs(axis[0])<.9 else Y
        v=np.cross(axis,u)
        d=np.cos(theta)[:,None]*u+np.sin(theta)[:,None]*v
        h,r,exposure=np.array(rings).T[:,:,None]
        xyz=center+h[...,None]*axis+r[...,None]*d
        sheen=.14*np.exp(-((np.cos(theta)-.34)/.17)**2)
        sheen+=.065*np.exp(-((np.cos(theta)+.77)/.12)**2)
        value=.575+.065*d[:,0]-.028*d[:,1]+.09*d[:,2]+sheen
        self.panel(color,xyz,exposure*value,True)
        if cast:
            arc=np.linspace(0,2*np.pi,13)
            rim=r.max()*(np.cos(arc)[:,None]*u+np.sin(arc)[:,None]*v)
            a,b=center+h.min()*axis,center+h.max()*axis
            for p,q in zip(rim,rim[1:]):
                self.shadow.extend([[a,a+p,a+q],[b,b+p,b+q],
                                    [a+p,a+q,b+q],[a+p,b+q,b+p]])

    def disc(self,color,center,radius,level,n=32,down=False):
        """Close a lathed part with one plane and one shared centre vertex.

        Light on a flat lid varies with position. Continuing the curved
        side's angular reflection into its pole makes a starburst.
        """
        angles=np.linspace(0,(-2 if down else 2)*np.pi,n+1)
        arc=np.column_stack([np.cos(angles),np.sin(angles),np.zeros(n+1)])
        p=smd(np.vstack((np.zeros(3),arc))*radius+center)
        normal=-Z if down else Z
        uv=(level,(color+.5)/8)
        mid=vertex(p[0],normal,uv)
        self.pos.extend(p)
        rim=[vertex(v,normal,(level+.026*x-.012*y,uv[1]))
             for v,(x,y,_) in zip(p[1:],arc)]
        for a,b in zip(rim,rim[1:]):
            self.tri.append('mc_enamel\n'+mid+a+b)


def case(name,w,h,z):
    """Reusable ceramic freight case. Keep the hardware within the old footprint."""
    m=Finish(name)
    m.box(PEARL,[-w,-h,-.40],[w,h,z],.99,True)
    m.box(ALLOY,[-w-.21,-h-.17,.13],[w+.21,h+.17,3.8],.86)
    m.box(SEAL,[-w-.20,-h-.16,z-5.],[w+.20,h+.16,z-3.68])
    m.box(WHITE,[-w-.22,-h-.23,z-3.63],[w+.22,h+.23,z+.09],1.035)
    for sx in (-1,1):
        for sy in (-1,1):
            x=sx*(w-1.6)
            y=sy*(h-1.6)
            m.box(WHITE,[x-1.88,y-1.92,3.51],[x+1.88,y+1.92,z-4.95],1.06)
        # Recessed brushed-aluminum latch with a small lime release.
        for center in (-.56*w,.56*w):
            y=sx*(h+.26)
            m.box(STEEL,[center-2.8,y-.26,z-8.8],[center+2.8,y+.26,z-1.75],.91)
            m.box(ALLOY,[center-1.8,y-.48,z-6.3],[center+1.8,y+.48,z-3.12])
            m.box(LEAF,[center-1.56,y-.53,z-6.13],[center+1.56,y+.53,z-5.18],1.18)
    return m


def rack(short):
    # The half-height case is stacked directly beside a tall one, at y+80.
    # Their side edges penetrate the central post, never sharing a top plane.
    h=77.26 if short else 117.18
    w=39.63 if short else 39.29
    m=case('crate_low' if short else 'crate',w,40.13 if short else 40.28,h)
    m.box(STEEL,[-40.76,-38.7,-.23],[42.41,38.7,14.7],.97)
    for sign in (-1,1):
        a,b=sorted([sign*(w-.2),sign*(w+.52)])
        m.box(ALLOY,[a,-36,17],[b,36,h-9.],1.02)
        for mid in [-21.,0.,21.]:
            m.box(PEARL,[a-.18,mid-6.8,20.2],[b+.18,mid+6.8,h-12.5],1.02)
        a,b=sorted([sign*39.68,sign*40.75])
        m.box(WHITE,[-34,a,17.],[34,b,h-10.])
        m.box(LEAF,[-28,a-.14,h-18.],[8,b+.14,h-15.])
    return m


def drum():
    m=Finish('drum')
    m.turned(WHITE,[0,0,0],[(-.28,16.18,.63),(.25,16.56,.68),
        (1.66,16.56,1.04),(2.,16.22,.84),(8,16.22,1.),(46,16.22,1.02),
        (53.5,16.3,.82),(54.6,16.49,1.06),(55.42,16.4,1.23),
        (55.52,15.1,1.),(55.29,14.6,.81)],n=32,cast=True)
    m.disc(WHITE,[0,0,-.28],16.18,.365,down=True)
    # Keep the shallow contact shadow at the rolled rim, then transition
    # to the planar enamel finish before the centre of the lid.
    theta=np.linspace(0,2*np.pi,33)
    arc=np.column_stack([np.cos(theta),np.sin(theta),np.zeros(33)])
    radii=np.array([14.6,14.,12.7])
    ends=arc[None,:,:]*radii[:,None,None]+[0.,0.,55.29]
    light=np.array([.50,.595,.68])[:,None]+.026*arc[:,0]-.012*arc[:,1]
    m.panel(WHITE,ends,light,True)
    m.disc(WHITE,[0,0,55.29],12.7,.68)
    for z in [14.9,40.1]:
        m.turned(ALLOY,[0,0,z],[(-1.06,16.1,.68),(-.8,16.57,.82),
                   (.74,16.57,1.22),(1.04,16.12,.96)],n=32)
    m.turned(LEAF,[0,0,0],[(32,16.35,.93),(36,16.35,1.1)],n=32)
    m.turned(STEEL,[8,0,55.25],[(0.,2.15,.84),(.48,2.1,1.26),(.58,1.91,.95)],n=16)
    m.disc(STEEL,[8,0,55.83],1.91,.57,n=16)
    return m


def pack():
    m=Finish('bundle')
    # Twin four-cell bottles have different tie-downs on RED and BLU.
    # Fold the enclosure at each corner and separate the tiers with collars.
    for z,t in [(-.42,10.45),(53.65,66.53),(108.44,113.95)]:
        m.box(ALLOY,[-37.24,-37.93,z],[38.49,37.99,t],.95,True)
    for z,t in [(9.9,54.1),(66.2,108.9)]:
        panel=np.array([[-27.,-37.94],[-6.,-37.94],[-2.,-37.94],[0.,-37.8],
                        [2.,-37.94],[6.,-37.94],[27.,-37.94]])
        shade=[.56,.68,.57,.37,.57,.68,.56]
        arc=[np.c_[panel,np.zeros(len(panel))]@Rotation.T for Rotation in
             [np.array([X,Y,Z]),np.array([-Y,X,Z]),np.array([-X,-Y,Z]),np.array([Y,-X,Z])]]
        loop=np.vstack(arc+[arc[0][:1]])
        for color,a,b,gain in [(WHITE,z,t-12,.95),(LEAF,t-12,t-8,1.02),(WHITE,t-8,t,.97)]:
            p=loop[None,:,:]+np.array([a,a+.8,b-.8,b])[:,None,None]*Z
            gain=np.array([.78,1.,1.,.90])[:,None]*gain
            m.panel(color,p,gain*np.array(shade*4+shade[:1]),True)
        m.caster([-36.95,-36.95,z],[36.95,36.95,t])
    for x in (-17.7,17.7):
        for y in (-17.7,17.7):
            m.turned(WHITE,[x,y,113.95],[(-.2,16.75,.73),(.32,16.23,1.07),
                                               (.56,15.77,1.16),(.56,.05,1.08)])
    return m


def pallet():
    # Keep the open fork slots and the shadows in the slots.
    m=Finish('pallet')
    for x in (-38.,0.,38.):
        m.box(PEARL,[x-3.28,-47.34,-5.24],[x+3.28,47.34,4.35],.99,True)
    m.box(STEEL,[-41.31,-47.48,-5.31],[41.07,47.48,-2.55],1.,True)
    m.box(WHITE,[-41.5,-47.38,1.4],[42.31,47.38,4.93],1.,True)
    for x in (-40.26,40.6):
        m.box(ALLOY,[x-2.64,-46.,4.67],[x+2.64,46.,8.55])
    return m


def shelf():
    m=Finish('shelf')
    m.box(WHITE,[-26.,-87.35,-14.53],[26.,87.35,14.49],1.,True)
    for sign in [-1,1]:
        x=26.*sign
        for z in [-9.7,-3.3,3.3,9.7]:
            m.box(ALLOY,[x-.16,-87.,z-.42],[x+.16,87.,z+.42],.8)
        y=63.*sign
        m.box(STEEL,[-26.54,y-1.6,-14.82],[26.54,y+1.6,14.75])
    return m


def utility():
    # A tapered front follows the old washbasin from z=28 to the top lip.
    # The sides must reach the front, otherwise the brown basin shows in
    # the space between the counter and the lower access cabinet.
    m=Finish('wash')
    m.box(PEARL,[-.44,-41.06,-.34],[39.96,41.06,28.67],1.,True)
    m.box(ALLOY,[-.5,-41.23,26.8],[40.6,41.23,30.1])
    edge=np.array([[-.23,-40.85],[40.22,-40.85],[40.22,40.85],[-.23,40.85],[-.23,-40.85]])
    loops=[]
    for z in [28.8,30.45,34.,52.,57.5,59.2]:
        r=edge.copy()
        r[1:3,0]+=(z-28.8)*.329
        loops.append(np.c_[r,np.full(5,z)])
    gain=np.array([.49,.51,.565,.59,.49,.43])[:,None]
    m.panel(WHITE,loops,gain*np.array([.93,1.08,1.06,.92,.93]),True)
    m.caster([0.,-40.,28.5],[44.,40.,59.])
    for z in [43.25,45.45,47.65,49.85]:
        x=40.22+(z-28.8)*.329
        for y in [-19.,19.]:
            m.box(STEEL,[x-.02,y-12.,z],[x+.52,y+12.,z+.84],.87)
    m.box(STEEL,[.05,-40.9,57.44],[50.42,40.9,59.4],.88)
    for sign in (-1,1):
        y=sign*20
        m.box(WHITE,[39.73,y-19.48,2.87],[40.31,y+19.48,25.86],1.04)
        m.box(STEEL,[40.22,y-8.,20.3],[40.95,y+8.,21.9])
    m.box(WHITE,[-.38,-41.19,59.11],[50.71,41.19,64.14],1.03,True)
    m.box(LEAF,[50.6,-38.9,60.02],[50.92,38.9,61.78])
    m.box(ALLOY,[3.2,-11.06,63.97],[23.,11.06,71.67],1.025)
    return m


def tankbank():
    # Three pressure tanks at the lobby rail, preserving the original profile.
    m=Finish('tanks')
    for x in [-96.5,0.,96.5]:
        m.turned(WHITE,[x,0,0],[(-.16,.2,.61),(-.16,42.,.71),(3.,45.5,.76),
            (10.,45.5,1.),(114.,45.5,1.04),(123.,45.,1.09),(131.,36.,1.19),
            (135.,18.,1.14),(137.,.12,1.29)],n=40,cast=True)
        for z in (14.,118.):
            m.turned(ALLOY,[x,0,z],[(-2.,45.15,.77),(-1.42,46.17,.87),
                     (1.,46.17,1.14),(1.64,45.,1.21)],n=40)
        m.turned(LEAF,[x,0,0],[(78.,45.63,.93),(86.,45.63,1.09)],n=40)
        m.turned(STEEL,[x,0,132.],[(0.,23.,.79),(3.,22.,1.08),
                              (3.4,12.,1.08),(9.,12.,.9),(9.53,.1,1.11)])
    return m


def station(low):
    m=Finish('desk' if low else 'printer')
    x,y,z=(24.48,24.45,64.) if low else (16.54,23.33,66.34)
    m.box(PEARL,[-x,-y,-.29],[x,y,z],1.,True)
    m.box(WHITE,[x-.16,-y+.6,3.18],[x+.32,y-.6,z-18.],1.02)
    m.box(SEAL,[x-.17,-y+2.,z-16.95],[x+.4,y-2.,z-12.45])
    m.box(LEAF,[x+.22,-y+4.,z-15.79],[x+.47,-y+9.,z-14.01])
    m.box(ALLOY,[x-.17,-y+5.,z-9.63],[x+.38,y-5.,z-8.65])
    return m


def cabinet(inner):
    # BLU's wall cabinets are solid, unlike the RED accessories next to
    # the medkit. Encase each bank in one shell, with a precise center joint.
    assert inner in (0.,48.)
    m=Finish('cabinet_return' if inner else 'cabinet')
    m.box(STEEL,[-.37,-24.39,-.27],[4.12,72.39,112.45],.91,True)
    for y in [0.,48.]:
        m.box(WHITE,[3.98,y-23.6,15.08],[4.48,y+23.6,111.42],.97)
        m.box(WHITE,[3.98,y-23.6,.62],[4.49,y+23.6,14.4],.77)
        m.box(STEEL,[4.38,y+17.,39.],[4.72,y+20.3,50.],.70)
        m.box(ALLOY,[4.66,y+17.68,40.5],[5.01,y+19.5,48.5])
        for z in 4.1+1.75*np.arange(5):
            m.box(STEEL,[4.41,y-17.3,z],[4.62,y+17.3,z+.64],.67)
    # Share the chart, sight opening and sill height of instruments.service().
    # The solid cabinet projects farther out of the wall on this side.
    m.box(STEEL,[4.43,inner-16.8,72.],[4.80,inner+16.8,89.],.91)
    m.box(SEAL,[4.75,inner-16.,72.75],[4.91,inner+16.,88.25])
    p=[[(4.96,inner+y,z) for y in (-15.96,15.96)] for z in (88.21,72.79)]
    m.grid('pc_chart',smd(p),[[(0.,0.),(1.,0.)],[(0.,1.),(1.,1.)]],reverse=True)
    return m
