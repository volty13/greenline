"""Architectural details drawn in Source units, with the mid sunlight baked in."""
from math import sin, cos, pi
import numpy as np
from mesh import Mesh
from textiles import uv,vtf,MODEL,write_vmt,write_model_texture
from fittings import smd,block,cylinder,X,Y,Z
from limestone import SUN

PEARL='mp_pearl'
CABLE='mp_cable'
O=np.zeros(3)

def surface():
    # Keep the lookups unmipped so narrow steel railings keep their contrast.
    u,v=uv(256,64)
    cold=u[...,None]*np.array([240,247,273])+np.array([0.,1.,-.7])
    warm=u[...,None]*np.array([264,254,248])+np.array([1.,-.6,-1.])
    key=MODEL+PEARL
    vtf(key,cold*(1-v[...,None])+warm*v[...,None],clamp=True,mip=False)
    write_vmt(key,'UnlitGeneric',{'$basetexture':key,'$model':1,'$nocull':1,
                                   '$color2':'[1.43 1.48 1.54]'})
    # Woven stainless-steel perimeter. A single flat alpha-tested mesh keeps a
    # transparent center and avoids dense geometry at long sightlines.
    u,v=uv(128,128)
    a=np.abs((u+v+.5)%1-.5)
    b=np.abs((u-v+.5)%1-.5)
    alpha=np.clip((.053-np.minimum(a,b))*100,0,1)
    grain=184.+18*np.cos(2*pi*u)+28*np.cos(31*np.minimum(a,b))
    write_model_texture(CABLE,np.stack([grain-.5,grain+2,grain+7,207*alpha],axis=-1),
                        plus={'$translucent':1,'$color2':'[1.35 1.38 1.4]'})

def light(n,ao=1,shine=.08):
    sun=n@SUN
    nz=n[...,2]
    # Cool skylight in the glancing shade, warm reflected sunlight above.
    high=np.exp(-np.square((sun-.81)/.123))
    diffuse=.745+.095*nz+.185*np.maximum(0,sun)+.054*np.tanh(sun*8)
    glow=shine*(high+.77*np.exp(-np.square((nz-.69)/.122)))
    gain=np.clip((diffuse+glow)*ao,.036,.99)
    hue=.50+.39*np.tanh(sun*3)
    return np.stack((gain,hue),axis=-1)

class Part(Mesh):
    def __init__(self,name,origin=O,yaw=0):
        super().__init__('mp_'+name)
        rad=np.deg2rad(yaw)
        self.inv=np.array([[cos(rad),-sin(rad),0],[sin(rad),cos(rad),0],[0,0,1]])
        self.origin=np.array(origin)
    def grid3(self,xyz,lum,loop=True,key=PEARL):
        super().grid(key,smd((xyz-self.origin)@self.inv),lum,loop=loop)
    def turn(self,profile,n=48,p=O,k=Z,shine=.095):
        # A lathe about k with a separate shade factor on every bevel.
        t=np.linspace(0,2*pi,n+1)
        a=X if abs(k[0])<.9 else Y
        a=a-a.dot(k)*k; a/=np.linalg.norm(a)
        b=np.cross(k,a)
        radial=np.cos(t)[:,None]*a+np.sin(t)[:,None]*b
        z,r,ao=np.array(profile).T
        coords=p+z[:,None,None]*k+r[:,None,None]*radial
        slope=np.gradient(np.c_[z,r],axis=0)
        slope/=np.maximum(1e-8,np.linalg.norm(slope,axis=1,keepdims=True))
        norms=radial*slope[:,None,0,None]-k*slope[:,None,1,None]
        self.grid3(coords,light(norms,ao[:,None],shine))
    def bar(self,p0,p1,r,gain=1,n=10):
        p0=np.array(p0,float)
        p1=np.array(p1,float)
        length=np.linalg.norm(p1-p0)
        axis=(p1-p0)/length
        self.turn([(0,r,gain),(length,r,gain)],p=p0,k=axis,n=n)
    def halo(self,z,r,radius,ao=1,n=112,sides=8):
        t=np.linspace(0,2*pi,n+1)
        radial=np.cos(t)[:,None]*X+np.sin(t)[:,None]*Y
        u=np.linspace(0,2*pi,sides+1)[:,None,None]
        normals=np.cos(u)*radial+np.sin(u)*Z
        points=radial*r+z*Z+normals*radius
        self.grid3(points,light(normals,ao,.158))

def dome(side,anchor):
    # The original prop anchor is offset from the world-space tower axis.
    # Rotate our canopy back to the original prop basis to retain its leaves.
    offset=np.array(anchor[:3])-[1024*side,0,1260]
    m=Part('dome_'+('east' if side>0 else 'west'),offset,anchor[4])
    # The atrium owns the window recess and rear closure. Start the opaque
    # collar above the planting gallery at world z=1194.
    m.turn([(-66,254,.95),(-57,254,.81),
            (-56,270,.78),(-55,272,.96),(-53,272,.99),(-51,271,.82),
            (-50,269,.99),(-7,269,.94),(-4,268,.71),(-3,260,.64)],n=96)
    m.turn([(-14,259,.65),(-5,262,.79),(-3,270,.78),(-2,281,.87),
            (-2,309,.90),(0,313,.98),(2,314,1.05),(16,314,1.04),
            (17,313,.87),(18,313,.84),(18.7,314,1),(24,314,1.06),
            (25,311,1),(25,276,.84),(25,258,.57),(33,258,.73),
            (36,260,.81),(38,260,.65),(40,258,.40),(44,258,.41),
            (46,260,.92),(48,265,1),(51,265,1.08),(52,264,.99),
            (53,257,.71),(56,254,.78)],n=96)
    # Thin marine-grade cable rail on a circular observation deck.
    for z,r,g in [(29,2.1,.98),(46,1.45,.78),(63,2.25,.84)]:
        m.halo(z,303,r,g,n=96,sides=6)
    for t in np.arange(0,2*pi,2*pi/36):
        p=303*(X*cos(t)+Y*sin(t))
        m.turn([(24,3.8,.51),(26.5,3.8,.70),(27,1.9,.75),
                (35,1.68,.78),(63,1.68,.86)],n=6,p=p)
    # Fluted enamel cupola with standing seams. The reveal shading is continuous
    # from one rib to the next, including the meridian at angle zero.
    elev=np.linspace(0,pi/2-.014,16)[:,None,None]
    sectors=24
    phase=np.array([0,.045,.12,.43,.72,.968])
    t=np.r_[((np.arange(sectors)[:,None]+phase).ravel()),sectors]*(2*pi/sectors)
    radial=X*np.cos(t[:,None])+Y*np.sin(t[:,None])
    ring=radial*np.cos(elev)+Z*np.sin(elev)
    pts=ring*[267.,267.,314.]+Z*54.
    m.turn([(52,254,.84),(53,266,.9),(54,267,1.)],n=96)
    def ceramic(n):
        n=n/[1.,1.,314./267.]
        return n/np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),.0001)
    exposure=np.r_[np.tile([.57,.80,.97,1.,1.,.96],sectors),.57]
    exposure=exposure[None,:]*(1-.14*np.exp(-8*elev[...,0]))
    m.grid3(pts,light(ceramic(ring),exposure,.085))
    for angle in np.linspace(0,2*pi,sectors,endpoint=False):
        radial=X*cos(angle)+Y*sin(angle)
        normal=radial*np.cos(elev)+Z*np.sin(elev)
        ortho=Y*cos(angle)-X*sin(angle)
        edge=normal*[267.,267.,314.]+Z*54.
        normal=ceramic(normal)
        width=np.array([-2.4,-1.63,1.41,2.41])[None,:,None]
        h=np.array([-.62,2.27,2.27,-.62])[None,:,None]
        gain=np.array([.50,.73,1.08,.65])[None,:]
        m.grid3(edge+normal*h+ortho*width,light(normal+0*width,gain,.12),loop=False)
    m.turn([(366.2,17,.74),(369,16,1.),(371,15,1.),(372,.1,1.)],n=32)
    return m

def chimney(positive):
    m=Part('stack_'+('east' if positive else 'west'),yaw=180 if positive else 0)
    m.turn([(-1,34,.72),(4,34,.9),(7,32,.98),(7.7,26,.8),(9,25,.75),
            (22,25,.9),(52,25,.85),(63,25,.52),(64,44,.68),(67,49,1.0),
            (70,49,1.1),(71,46,.78),(73,46,.6),(74,45,.28),(80,45,.31),
            (81,48,.85),(83,48,.98),(115,48,.99),(116,49,1.06),
            (120,49,1.08),(122,46,1.),(122,38,.78),(120,36,.48),
            (112,36,.31),(111,.1,.24)],n=32,shine=.15)
    for a in np.linspace(0,2*pi,12,endpoint=False):
        p=46.3*(X*cos(a)+Y*sin(a))
        m.bar(p+71*Z,p+83*Z,1.26,.83,n=6)
    return m

def rails(length,join=False):
    m=Mesh('mp_guard'+str(length)+('_to_corner' if join else ''))
    x=length*.5-1.6
    posts=np.linspace(-x,x,4 if length<300 else 9)
    for y in posts:
        cylinder(m,(0,y,0),Z,[(-.20,2.1,.69),(.46,2.1,.80),(.60,1.42,.84)],paint=False)
        cylinder(m,(0,y,0),Z,[(.47,1.39,.70),(1.45,1.34,.83),(3.,1.16,.94),
                              (30.92,1.16,1.07),(32.11,.96,1.),(32.4,.11,.99)],strength=1.09)
    for z,r in [(8,.96),(15.71,.96),(23.43,.96),(31.3,1.31)]:
        rings=[(-x-1.14,.11,.78),(-x-.81,.89*r,.89),(-x,r,.88),(-x+2.3,r,1.)]
        for y in posts[1:-1]:
            rings.extend([(y-1.5,r,1.),(y,r,.82),(y+1.5,r,1.)])
        rings.extend([(x-2.3,r,1.),(x,r,.88),(x+.81,.89*r,.89),(x+1.14,.11,.78)])
        cylinder(m,(0,0,z),Y,rings,n=8,strength=1.12)
        if join:
            cylinder(m,(0,0,z),Y,[(x,r,.88),(x+.76,r,1.),(x+4.44,r,1.),
                                   (x+5.2,r,.88)],n=8,strength=1.12)
    return m

def fence(length):
    m=Part('screen'+str(length))
    # Segment models use an offset datum, not a centered origin.
    left,right={32:(16.,31.),512:(-480.,30.),256:(-224.86,29.70),128:(-91.92,-7.0)}[length]
    posts=np.linspace(left,right,max(1,length//128)+1)
    # Keep the terminal upright one radius in front of the side wall while
    # allowing the mesh and rails to continue into the masonry behind it.
    if length==128:posts[-1]=-20.
    for x in posts:
        m.turn([(-131,3.7,.74),(-119,3.7,.92),(-116,2.57,.86),
                (130,2.57,1.),(133,3.,.79),(135,3.,1.),(136,.1,1.)],
               p=x*X,n=10)
    for z in (-126.,131.):
        m.bar(left*X+Z*z,right*X+Z*z,2.35)
    if length>=128:
        if length==512:
            m.bar(left*X-126*Z,right*X+131*Z,1.72,.96)
            m.bar(left*X+131*Z,right*X-126*Z,1.72,.96)
        elif length==256:
            m.bar(left*X-126*Z,right*X+131*Z,1.72,.96)
    coords=np.array([[(left,0,-126),(right,0,-126)],[(left,0,131),(right,0,131)]],float)
    m.grid3(coords,coords[...,[0,2]]/10.25,loop=False,key=CABLE)
    return m

def trunk():
    # Flanged 256-unit duct segment on the mid point.
    m=Part('trunk',yaw=90)
    axis=Y
    m.turn([(-.03,16,1.),(1,16,1.),(1,15,.80),(2,15,.79),
            (2,16,.91),(7,16,1.01),(8.2,14.4,.81),(10.,14.4,.92),
            (13,14.4,.99),(243,14.4,.99),(246,14.4,.92),(247.8,14.4,.81),
            (249,16,1.),(254,16,.91),(254,15,.79),(255,15,.80),
            (255,16,1.),(256.03,16,1.)],n=32,k=axis,shine=.135)
    for a in np.linspace(0,2*pi,8,endpoint=False):
        p=(X*np.cos(a)+Z*np.sin(a))*15.86
        for y in [2.4,249.6]:
            m.bar(p+y*axis,p+(y+4)*axis,.95,.71,n=6)
    return m

def entrance():
    # Recessed overhead light for each flank. White housing with a hot center.
    m=Mesh('mp_wall')
    block(m,-.25,7.85,-32,32,-7,7,177,.73)
    block(m,7.7,8.52,-30,30,-5,5,74,.23)
    block(m,8.44,9.3,-28,28,-2.61,2.61,254,.31,.94)
    for sign in (-1,1):
        y=sign*30
        cylinder(m,(7.7,y,0),X,[(0.,.71,.78),(.48,.69,.8),(.55,.05,.97)],n=8,paint=False)
        # Stainless hangers reach the underside of the actual awning.
        cylinder(m,(2.75,sign*24,0),Z,[(6.85,2.4,.65),(9,2.4,.9),(9.5,1.26,.75),
                                      (43.,1.26,1.),(56.15,1.26,.77)],n=10,paint=False)
    return m

def links(side):
    """Close the 5, 24 and 100 unit gaps between the original rooftop runs."""
    m=Mesh('mp_corner_'+('east' if side>0 else 'west'))
    origin=np.array([387.,-1190.,930.])*[side,side,1]
    routes=[
        [(206.40 if side>0 else 198.40,-1026.),(255.,-1026.),(283.76,-1054.76)],
        [(434.24,-1205.24),(462.,-1233.),(462.,-1276.),(462.,-1319.6)],
        [(637.24,-1409.24 if side>0 else -1408.24),(638.,-1433.6)],
    ]
    for path,z in zip(routes,[1024.2,1024.25,624.]):
        pts=np.array([[x*side,y*side,z] for x,y in path])-origin
        for p in pts[1:-1]:
            cylinder(m,p,Z,[(-.20,2.1,.69),(.46,2.1,.80),(.60,1.42,.84)],paint=False)
            cylinder(m,p,Z,[(.47,1.39,.7),(1.45,1.34,.83),(3.,1.16,.94),
                            (30.92,1.16,1.07),(32.11,.96,1.),(32.4,.11,.99)],strength=1.09)
        for p,q in zip(pts,pts[1:]):
            length=np.linalg.norm(q-p)
            for h,r in [(8,.96),(15.71,.96),(23.43,.96),(31.3,1.31)]:
                cylinder(m,p+h*Z,(q-p)/length,[(0,r,.80),(2,r,1.),(length-2,r,1.),
                                               (length,r,.8)],n=8,strength=1.12)
    return m,origin.tolist()

def service():
    """Recessed latch and lit stainless frame for closed maintenance bays."""
    m=Mesh('mp_service')
    # The original door leaf projects one unit out of the wall.
    # The new threshold and recessed face fully cover that shallow brush.
    block(m,-.25,1.44,-31.85,31.85,-.06,116.1,74,.36)
    for sign in (-1,1):
        y=sign*30
        block(m,-.03,4.9,y-2.36,y+2.36,0.,116.25,196,.48)
        y=sign*26.85
        block(m,1.25,3.55,y-.56,y+.56,.12,112.3,96,.23)
    block(m,1.,4.89,-27.66,27.66,111.2,116.25,202,.38)
    block(m,1.1,4.84,-27.61,27.61,-.02,1.94,118,.2)
    # A sampled light falloff along the upper jamb. Keep the receiver distinct
    # from the surrounding near-white cladding so the reveal is legible.
    yt=np.array([-26.,-24.,-16.,-7.,0.,7.,16.,24.,26.])
    zt=np.array([2.4,6.,14.,20.,43.,70.,88.,99.,106.,110.7])
    y,z=np.meshgrid(yt,zt)
    d=np.minimum.reduce([26.-np.abs(y),z-2.4,110.7-z])
    ao=.70+.30*(1-np.exp(-d/1.53))
    glow=np.exp(-((z-108)/22.)**2-((y-1.)/19.)**2)
    value=(.734+.057*z/110.7+.19*glow)*ao
    xyz=np.stack([y*0+1.88,y,z],axis=-1)
    m.grid(PEARL,smd(xyz),np.stack([value,.34+.43*glow],axis=-1))
    # Brushed kick plate, satin knob, shadowed lever and RFID indicator.
    block(m,1.66,2.01,-24.25,24.25,4.14,13.22,141,.13)
    for sign in (-1,1):
        cylinder(m,(2.01,sign*22,8.52),X,[(0.,.55,.62),(.16,.42,.68),(.18,.04,.63)],
                 n=8,paint=False)
    block(m,1.72,2.37,16.,23.,42.,64.,80,.29)
    block(m,2.2,2.51,16.56,22.44,42.7,63.4,132,.2)
    block(m,2.42,2.73,17.13,21.87,57.1,62.24,68,.22)
    slot=np.array([[(2.8,18.,60.),(2.8,21.,60.)],[(2.8,18.,61.),(2.8,21.,61.)]])
    m.grid('mp_signal',smd(slot),np.array([[[0.,0.],[1.,0.]],[[0.,1.],[1.,1.]]]))
    cylinder(m,(2.32,19.5,50.),X,[(0.,2.47,.38),(.54,2.40,.60),(.86,1.21,.86),
                                   (3.4,1.21,.98)],paint=False)
    cylinder(m,(5.62,8.3,50.),Y,[(0.,.04,.68),(.32,.89,.82),(.61,1.14,1.17),
                                  (10.4,1.14,1.03),(11.8,1.06,1.),(12.,.08,.72)],paint=False)
    # A canopy light with a slightly recessed emissive lens.
    block(m,-.03,4.2,-16.2,16.2,118.,124.,145,.51)
    block(m,3.8,6.45,-14.8,14.8,118.24,123.78,90,.46)
    block(m,6.1,6.83,-12.1,12.1,119.35,122.58,240,.29)
    lens=np.array([[(6.85,-11.9,119.42),(6.85,11.9,119.42)],
                   [(6.85,-11.9,122.53),(6.85,11.9,122.53)]])
    m.grid('mp_led',smd(lens),np.array([[[0.,0.],[1.,0.]],[[0.,1.],[1.,1.]]]))
    for key,pixel,gain in [('mp_signal',[153,244,20],'[1.46 1.52 1.14]'),
                           ('mp_led',[255,249,230],'[3.2 3.2 3.1]')]:
        rgb=np.full((8,8,3),pixel,dtype=np.uint8)
        write_model_texture(key,rgb,plus={'$color2':gain},clamp=True)
    return m
