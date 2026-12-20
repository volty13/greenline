"""Local sky cap. Procedural participating-media clouds and pale cirrus.

The octagonal roof lies inside its own rectangular skybox brush enclosure.
Everything here fits inside that enclosure. The surface rounds over its
eaves in a single unwrapped coordinate system, independent of global sky.
"""
import os
import numpy as np
from scipy import ndimage as ndi
from textiles import uv,sm,sat,gauss,mix,write_model_texture
from mesh import Mesh

ROLL=75.
DECK=412.-ROLL
HALF=DECK+ROLL*np.pi*.5+1468.-ROLL-1247.5

def randomfield(rng,n,m=0):
    a=rng.standard_normal((m or n,n),dtype='f')
    return ndi.spline_filter(a,order=3,output=np.float32,mode='grid-wrap')

def field(a,x,y):
    return ndi.map_coordinates(a,(y*a.shape[0],x*a.shape[1]),order=3,mode='grid-wrap',prefilter=False)

def get_clouds(n,steps):
    rng=np.random.default_rng(1679317)
    u,v=uv(n,n)
    x,y=(u*2.-1)*HALF,(1.-v*2.)*HALF
    s,r=(x-y)*.7071068,(x+y)*.7071068
    # Clear day atmospheric gradient from deep blue zenith to the rim.
    arc=np.hypot(x,y)
    da=np.hypot(x+350.,y-480.)
    a=mix([40,144,246],[107,190,255],sat((arc-40.)/640.))
    a=mix(a,[220,238,255],.185*gauss(da/240.))
    # Low-opacity wind streaks high above the two banks of fair weather clouds.
    m=field(randomfield(rng,5),u,v)
    h=field(randomfield(rng,13),u,v)
    d=.036*m+.012*h+.004*field(randomfield(rng,45),u,v)
    v0=(.85*r+.26*s)/1200.+d
    wisps=field(randomfield(rng,8,35),s/1000.,v0*1.7)
    wisps+=.93*field(randomfield(rng,16,87),s/900.,v0*1.5)
    wisps+=.55*field(randomfield(rng,32,175),s/900.,v0*1.8)
    veil=.069*sm(.56,2.4,wisps)*sm(-.33,.84,-m)*sm(145.,350.,da)
    a=mix(a,[228,243,255],veil)
    # Form individual cumulus clusters in the local angular coordinates of
    # the roof. The fork at s=0 is visible through the front two roof lights.
    banks=[
        (-22,509,40,47,1.01),(5,471,32,49,1.03),(69,528,45,46,1.07),
        (149,517,61,53,.81),(67,306,65,41,.74),(109,275,37,44,.78),
        (-151,-92,59,39,.63),(-185,-121,35,28,.76),
        (16,535,73,137,.99),(-23,596,56,90,.98),(45,484,49,92,1.08),
        (98,536,87,165,1.08),(154,445,75,124,.95),(202,379,73,110,.90),
        (277,421,138,115,.75),(368,346,45,106,.86),(417,403,62,132,.70),
        (496,221,69,55,.63),(470,40,130,86,.86),(400,-11,94,52,.76),
        (281,-307,156,103,1.02),(452,-275,112,83,.93),
        (472,-449,141,107,.93),(381,-388,101,96,.86),
        (95,-586,130,106,.79),(25,-521,70,62,.91),
        (-164,-435,120,67,.85),(-322,-501,195,103,1.14),
        (-448,-406,174,113,1.03),(-262,-383,62,82,.90),
        (-620,-101,98,133,1.),(-446,-108,103,73,.96),
        (-574,72,100,69,.80),(-516,197,72,66,.66),
        (-431,348,49,49,.78),(-216,590,61,72,.72),
        (-240,219,92,41,.70),(-316,166,64,61,.64),
        (112,184,114,49,.74),(197,140,51,43,.65),
        (-90,-212,78,32,.61)
    ]
    sdf=np.full_like(u,-2.)
    wx=s+12.*m+10.*field(randomfield(rng,31),u,v)
    wy=r+16.*h+8.*field(randomfield(rng,28),u,v)
    for cx,cy,sx,sy,density in banks:
        p=density-.41*np.hypot((wx-cx)/sx,(wy-cy)/sy)**1.39
        sdf=np.maximum(sdf,p)
    # Distance fields warp the broad 3D noise gently. Finer octaves erode
    # the silhouette to form translucent, sunlit turrets at the cloud edge.
    warp1=field(randomfield(rng,12),u,v)
    warp2=field(randomfield(rng,13),u,v)
    bx,by=u+warp1*.009,v+warp2*.009
    noise=[]
    for freq,gain in ((11,.251),(23,.186),(45,.129),(91,.082),(182,.051),(364,.028)):
        nz=max(4,round(freq*.125))
        z=0.
        n0=randomfield(rng,freq)
        n1=randomfield(rng,freq)
        noise.append([freq,gain,nz,z,n0,n1,None,None])
    # Render from the light side, tracing the shadow along the projected sun
    # direction [-.35,+.48,1]. Outscattering is blue in the denser lobes.
    tau=np.zeros_like(u)
    T=np.ones_like(u)
    daisy=np.array([.35,.48])*(n/HALF*138./steps)
    for k in range(steps):
        z=1.-(k+.5)*2./steps
        detail=np.zeros_like(u)
        for layer in noise:
            freq,gain,nz,iz,a0,a1,p0,p1=layer
            t=(k+.5)/steps*nz
            if p0 is None:
                p0=field(a0,bx,by)
                p1=field(a1,bx,by)
            while t>=iz+1:
                iz+=1
                p0,p1=p1,field(randomfield(rng,freq),bx,by)
            mixw=t-iz
            mixw=mixw*mixw*(3.-2.*mixw)
            detail+=gain*(p0+(p1-p0)*mixw)
            layer[3]=iz
            layer[6:]=[p0,p1]
        density=sdf+detail-.54-z*z*1.03
        alpha=1.-np.exp(-sat(density*1.6)*(10./steps))
        tau=ndi.shift(tau,daisy[::-1],order=1,mode='nearest',prefilter=False)
        transmission=np.exp(-tau*.72)
        tau+=alpha
        T*=1.-alpha
        q=.08+.85*transmission+.23*(.55+.45*z)+.045*detail
        lit=mix([177,211,250],[290,278,265],sat(q))
        a=mix(a,lit,alpha)
    rim=ndi.gaussian_filter(1.-T,n*.008)
    a=mix(a,[243,249,255],.35*sat(rim-1.+T))
    # Diffuse solar aureole, intentionally no disk or flare.
    bloom=.18*gauss(da/137.)+.34*gauss(da/45.)+.19*gauss(da/17.)
    a=mix(a,[255,255,245],bloom)
    a+=rng.standard_normal((n,n,1),dtype='f')*.47
    return a

def shell():
    m=Mesh('tr_firmament')
    # Superellipse coordinates provide a continuous soft roll at the corner
    # where four planar sides would otherwise leave a visible join.
    rr=np.r_[np.linspace(0,DECK,9),DECK+ROLL*np.linspace(0,np.pi/2,13)[1:],
             np.linspace(DECK+ROLL*np.pi/2,HALF,5)[1:]]
    t=np.linspace(-1,1,len(rr)*2-1)
    a,b=np.meshgrid(t,t)
    arc=rr[np.rint(np.maximum(abs(a),abs(b))*(len(rr)-1)).astype(int)]
    q=np.maximum((a**8+b**8)**.125,1e-8)
    dx,dy=a/q,b/q
    roll=np.clip((arc-DECK)/ROLL,0,np.pi/2.)
    radius=np.minimum(arc,DECK)+ROLL*np.sin(roll)
    z=ROLL*(np.cos(roll)-1)-np.maximum(0,arc-DECK-ROLL*np.pi*.5)
    loc=np.stack([dx*radius,dy*radius,z],-1)
    tex=np.stack([.5+dx*arc/(2*HALF),.5-dy*arc/(2*HALF)],-1)
    m.grid('tr_firmament',loc,tex,reverse=True)
    return m

def sky():
    n=int(os.environ.get('TR_SKY_SIZE','1024'))
    name='tr_firmament'
    a=get_clouds(n,22)
    write_model_texture(name,a,clamp=True,plus={'$nofog':1,'$color2':'[1.52 1.46 1.55]'})
    return shell()
