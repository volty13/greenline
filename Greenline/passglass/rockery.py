"""Layered slate, ground cover and raked stone, local to the lobby pane."""
from math import sin,cos,pi
import random

import numpy as np
from textiles import uv, gauss, sm, sat, mix, write_model_texture, fbm

LOW=-10.
# x, y, basal width and depth radii, height above sand, bearing, lean.
# The deep right-hand outcrop anchors the long branch. A few fragments
# erode out towards the glass and interrupt the regular rake marks.
BLOCKS=(
    (220,161,27,22,58,-.38,-13),
    (248,172,26,19,40,.23,-7),
    (199,141,25,17,29,-.39,-5),
    (234,133,18,14,24,.29,5),
    (175,135,12,10,14,.19,-2),
    (267,141,15,12,16,-.48,-4),
    (49,157,24,16,29,-.47,6),
    (73,146,18,12,21,.26,6),
    (21,188,19,15,42,.35,5),
    (33,137,14,11,14,.71,2),
    (98,170,11,12,18,-.21,1),
    (119,172,9,7,9,.51,1.2),
    (131,174,5,4,5,.31,-.5),
    (151,211,18,11,13,-.39,3),
    (172,208,9,9,8,.51,1.5),
    (307,180,22,13,28,.32,4),
    (287,188,13,14,21,-.19,4),
    (316,162,10,8,11,-.18,2),
    (159,129,6,6,6,.68,-.5),
    (24,120,5,7,6,.19,1.5),
    (83,122,6,5,4,.82,1.),
    (85,114,3,3,2,-.54,-.27),
    (142,199,7,4,6,.33,1.),
    (177,114,4,3,3,.32,.4),
)
# Irregular moss islands, using a common height field for the terrain,
# plant origins, stone contact and the boundary of the gravel.
ISLANDS=((61.,171.,64.,50.,21.),(95.,185.,37.,32.,12.),
         (32.,135.,33.,25.,8.),(226.,157.,63.,53.,15.),
         (186.,146.,40.,28.,10.),(274.,183.,64.,40.,14.),
         (152.,212.,37.,20.,6.),(313.,162.,29.,26.,7.))

def relief(x,y):
    ripple=1.56*np.sin(.087*x+.043*y)+1.15*np.sin(.21*y-.12*x)+.96*np.cos(.16*x+.32*y)
    d=np.zeros_like(x)+500.
    height=np.zeros_like(x)
    for cx,cy,w,h,rise in ISLANDS:
        q=(np.hypot((x-cx)/w,(y-cy)/h)-1.)*h+ripple
        d=np.minimum(d,q)
        h0=rise*sat(-q/h)**.63*(1.+.085*np.sin(x*.17-y*.04)+.09*np.cos(x*.08+y*.21))
        height=np.maximum(height,h0)
    return d,height

def elevation(x,y):
    return LOW+float(relief(np.array(float(x)),np.array(float(y)))[1])

class Contact:
    """Distance to the exposed outline of each stone at the actual bed.

    The large stones lean and are partly buried. An ellipse drawn at the
    base darkens the empty gravel on one side and leaves the other edge
    floating. Rasterise each triangular half of the same quad as the model.
    """
    scale=4.
    def __init__(self,charts):
        from scipy.ndimage import distance_transform_edt
        # The local pixel origin is (-18, 12) at the left of the glass.
        height=np.full((929,1549),LOW-1.,'f')
        for q in charts:
            for a,b,c in ((q[0,0],q[0,1],q[1,1]),(q[0,0],q[1,1],q[1,0])):
                ba,ca=b-a,c-a
                det=ba[0]*ca[1]-ba[1]*ca[0]
                if abs(det)<.00001:continue
                xx,yy,_=np.asarray([a,b,c]).T
                x0,x1=np.floor((xx.min()+18.)*4).astype(int),int((xx.max()+18.)*4)+1
                y0,y1=np.floor((yy.min()-12.)*4).astype(int),int((yy.max()-12.)*4)+1
                y,x=np.ogrid[y0:y1,x0:x1]
                x=x/4.-18.-a[0]
                y=y/4.+12.-a[1]
                s=(x*ca[1]-y*ca[0])/det
                t=(y*ba[0]-x*ba[1])/det
                patch=height[y0:y1,x0:x1]
                np.maximum(patch,a[2]+s*ba[2]+t*ca[2],out=patch,where=(s>=0)&(t>=0)&(s+t<=1))
        rows,cols=np.nonzero(height>LOW)
        d=relief(cols/4.-18.,rows/4.+12.)[1]
        cut=np.zeros_like(height,bool)
        cut[rows,cols]=height[rows,cols]>LOW+d+.02
        self.distance=(distance_transform_edt(~cut)/self.scale).astype('f')

    def at(self,x,y):
        from scipy.ndimage import map_coordinates
        return map_coordinates(self.distance,[(y-12.)*self.scale,(x+18.)*self.scale],order=1)


def stones(m,shadow):
    # Cut the apron, main face and broken top into independent charts.
    # This preserves hard folds while sampling a continuous sediment
    # pattern and light field at the world position of each texel.
    rng=random.Random(38455)
    charts=[]
    shade=[]
    for cx,cy,w,h,top,a,bend in BLOCKS:
        angle=np.arange(8)*pi/4+np.array([rng.uniform(-.135,.135) for i in range(8)])
        radius=np.array([rng.uniform(.84,1.19) for i in range(8)])
        profile=radius[:,None]*np.column_stack((w*np.cos(angle),h*np.sin(angle)))
        profile=profile@np.array([[cos(a),sin(a)],[-sin(a),cos(a)]])
        rings=[]
        phase=rng.uniform(-.32,.32)
        tone=rng.uniform(.88,1.12)
        for k,(level,r) in enumerate(((0.,.92),(.29,1.),(.77,.78),(1.,.51))):
            points=[]
            for j,(dx,dy) in enumerate(profile):
                f=r*rng.uniform(.925,1.085)
                zz=0. if k==0 else level+rng.uniform(-.088,.041)+.10*dx/w*level
                z=LOW+top*zz
                points.append([cx+bend*level+f*dx,cy+dy*f+phase*h*level,z])
            rings.append(np.array(points))
        # A continuous irregular octagon with four quads over the crown.
        for bottom,high in zip(rings,rings[1:]):
            for j in range(8):
                ix=[j,(j+1)%8]
                charts.append(np.array((bottom[ix],high[ix])))
                shade.append(tone)
        cap=rings[-1]
        peak=cap.mean(0)+[0.,0.,top*.045]
        for j in range(0,8,2):
            charts.append(np.array([[cap[j],cap[j+1]],[cap[j-1],peak]]))
            shade.append(tone)
    charts=np.array(charts)
    n=len(charts)
    assert n<=1024
    cell=32
    edge=2.5
    coord=(np.arange(cell,dtype='f')+.5-edge)/(cell-2.*edge)
    u,v=np.meshgrid(np.clip(coord,0.,1.),np.clip(coord,0.,1.))
    u,v=u[...,None],v[...,None]
    tile=np.zeros((n,cell,cell,3),'f')
    for lo in range(0,n,96):
        q=charts[lo:lo+96].astype('f')
        a,b,c,d=[p[:,None,None,:] for p in (q[:,0,0],q[:,0,1],q[:,1,0],q[:,1,1])]
        # Same diagonal split as Mesh.grid.
        xyz=a+(b-a)*u+(c-a)*v+(a+d-b-c)*np.minimum(u,v)
        x,y,z=np.moveaxis(xyz,-1,0)
        normal=np.cross((b+d-a-c)*.5,(c+d-a-b)*.5)
        normal/=np.maximum(1.e-6,np.linalg.norm(normal,axis=-1,keepdims=True))
        dot=(normal@np.array([-.33,-.53,.78],'f'))
        light,shade_leaf=shadow.light(x,y,z)
        up=normal[...,2]
        grade=relief(x,y)[1]
        ao=sm(-.91,8.5,z-LOW-grade)
        v0=.19+.27*up+.15*dot+.46*light*np.maximum(.04,dot)
        rock=mix((59.,71.,89.),(191.,195.,188.),sat(v0))
        rock+=np.maximum(0.,dot*light)[...,None]*[25.,13.,-4.]
        freq=z*.71+x*.14-y*.065+.17*np.sin(.24*x+.16*y)
        mineral=np.cos(freq)*.018+gauss(np.sin(.31*freq)/.17)*.079
        mineral-=.048*gauss(np.sin(.65*freq-.2)/.14)
        grain=fbm(x/93.,y/91.+z/110.,22,23,4,.71,923)
        da=np.array(shade[lo:lo+len(q)])[:,None,None]
        rock*=((.43+.57*ao)*da*(1.+mineral+.071*grain-.075*shade_leaf))[...,None]
        # Moss follows the damp lower folds, leaving the tall cut faces bare.
        foot=sm(9.,-3.,z-LOW-grade+grain*5.)*sm(.09,.62,up)
        tile[lo:lo+len(q)]=mix(rock,rock*[.83,1.24,.42],foot)
    # Replicate a border around every face to keep distant mips clean.
    atlas=np.empty((1024,1024,3),'f')
    atlas[:]=[101.,112.,119.]
    for k,q in enumerate(charts):
        row,col=divmod(k,1024//cell)
        a,b=col*cell,row*cell
        atlas[b:b+cell,a:a+cell]=tile[k]
        coords=np.array([edge,cell-edge])
        tex=np.stack(np.meshgrid(a+coords,b+coords),axis=-1)/1024.
        m.grid('pg_slate',q,tex)
        shadow.opaque(q)
    write_model_texture('pg_slate',atlas,clamp=True)
    return Contact(charts)

def bed(m,shadow,bounds,contact):
    xmin,xmax,ymin,ymax=bounds
    # More cross sections at the island lips. The sand itself is a
    # single mesh right out to the walls, with no overlapping decals.
    rows=np.r_[ymin,53.,85.,np.linspace(97.,232.,40),ymax]
    cols=np.linspace(xmin,xmax,85)
    x,y=np.meshgrid(cols,rows)
    _,rise=relief(x,y)
    z=LOW+rise
    tex=np.stack(((x-xmin)/(xmax-xmin),(ymax-y)/(ymax-ymin)),axis=-1)
    m.grid('pg_yard_screed',np.stack((x,y,z),axis=-1),tex)
    # This view is accessible at arm's length. Evaluate in strips to
    # keep the build's memory bounded at full resolution.
    rng=np.random.default_rng(745)
    grain=rng.normal(size=(1024,2048)).astype('f')
    pixels=[]
    for row in range(0,1024,128):
        u,v=np.meshgrid((np.arange(2048,dtype='f')+.5)/2048.,
                        (row+np.arange(128,dtype='f')+.5)/1024.)
        px=xmin+u*(xmax-xmin)
        py=ymax-v*(ymax-ymin)
        sd,h=relief(px,py)
        dx=relief(px+.65,py)[1]-h
        dy=relief(px,py+.65)[1]-h
        sun,soft=shadow.light(px,py,LOW+h)
        direct=(.79+.41*dx/.65+.48*dy/.65)/np.sqrt(1.+(dx**2+dy**2)/(.65*.65))
        direct=sun*np.clip(direct,.08,1.)
        rumple=fbm(u,v,n=47,m=26,layers=4,p=.66,seed=521)
        rough=fbm(u,v,n=255,m=130,layers=3,p=.60,seed=112)
        dust=grain[row:row+128]
        # Straight comb lines flow into a pair of ellipses, like a dry
        # stream passing between the two islands. Fade them at the foot.
        p0=np.hypot((px-59.)*.86,py-171.)-62.
        p1=np.hypot((px-242.)*.69,py-163.)-65.
        arc=np.minimum(p0,p1)
        dr=py+5.6*np.sin((px+py*.3)*.024)
        wave=.52*np.cos(dr*1.35)+.21*np.cos(2.7*dr)
        ring=.78*np.sin(arc*1.47)+.32*np.sin(arc*2.94)
        comb=sm(18.,12.,arc)*sm(-14.,-5.,arc)
        rake=(wave*(1.-sm(25.,13.,arc))+ring*comb)*sm(.4,6.,sd)
        sand=mix((170.,181.,192.),(246.,235.,214.),sat(.02+.25*v+1.12*direct))
        sand*= (1.+.12*rake+.04*rough+.028*rumple+.039*dust)[...,None]
        # Sky reflected between the blades keeps the shaded sides teal.
        moss=mix((32.,76.,39.),(155.,186.,37.),sat(.33+.19*rumple+.11*rough+
                 .12*sm(-1.,6.,h)+.66*direct-.12*soft))
        moss*= (1.+.10*dust+.09*rough-.13*gauss(sd/4.)+dy*.17)[...,None]
        ground=mix(sand,moss,sm(1.05,-1.08,sd+rumple*1.25+dust*.42))
        margin=np.minimum.reduce((py-ymin,ymax-py,px-xmin,xmax-px))
        stone=contact.at(px,py)
        trunk=np.hypot(px-68.,py-176.)
        local=.43*gauss(stone/1.48)+.22*gauss(stone/6.1)+.09*gauss(stone/15.)
        local+=.50*gauss(trunk/13.)+.14*gauss(np.maximum(sd,0.)/6.)
        ao=1.-.27*gauss(margin/14.)-.11*gauss(margin/2.)
        ao*=1.-.13*soft-.12*gauss(trunk/62.)
        ao*=1.-np.minimum(.78,local)
        pixels.append(ground*ao[...,None])
    write_model_texture('pg_yard_screed',np.concatenate(pixels),clamp=True,
                        plus={'$color2':'[1.07 1.07 1.05]'})

def understory(m,shadow):
    # A few naturally staggered clumps growing out of the moss and
    # against the foot of the rock, clear of the front gravel apron.
    u,v=uv(256,128)
    hue=mix((14.,52.,39.),(147.,194.,49.),sat(u**1.17))
    rib=.18*gauss((v-.5)/.041)+.047*gauss((v-.59)/.32)-.12*sm(.3,.02,v)
    hue*=(1.+rib+.036*fbm(u,v,8,36,3,.44,58))[...,None]
    write_model_texture('pg_frond',hue,clamp=True)
    rng=random.Random(822)
    spread=((29,158,24,16),(22,147,15,12),(50,133,12,10),
            (77,156,22,14),(85,157,12,9),(100,181,20,16),
            (39,203,26,15),(111,183,12,8),(183,157,18,14),
            (192,126,12,11),(219,135,18,14),(257,150,20,12),
            (248,200,30,18),(228,197,24,13),(282,162,20,15),
            (292,158,12,10),(146,204,11,8),(305,192,27,15))
    for cx,cy,height,count in spread:
        z=elevation(cx,cy)-2.5
        for j in range(count):
            angle=2*pi*j*.618+rng.uniform(-.21,.21)
            k=j/(count-1)
            axis=np.array([cos(angle),sin(angle),0.])
            side=np.array([-sin(angle),cos(angle),0.])
            t=np.array([0.,.39,.74,1.])[:,None,None]
            rise=height*rng.uniform(.69,1.12)
            width=rng.uniform(.6,1.33)*height/15.
            r=rise*(.10+k)*t
            vertical=rise*(1.64*t-(.49+1.17*k*k)*t*t)
            w=np.array([-1.,0.,1.])[None,:,None]
            leaf=(np.array([cx,cy,z])+axis*(r+rng.uniform(-1.5,2.1))
                  +side*(w*width*(.046+np.sin(.12+pi*t*.93))+.62*t*t)
                  +[0.,0.,1.]*(vertical-abs(w)*.38))
            leaf[...,2]=np.maximum(LOW+.018,leaf[...,2])
            day,_=shadow.light(*np.moveaxis(leaf,-1,0))
            brightness=.085+t*.54+rng.uniform(-.08,.12)-.05*axis[0]+.12*w+.23*day[...,None]
            tex=np.concatenate((sat(brightness),np.broadcast_to(.5+.48*w,brightness.shape)),axis=-1)
            m.grid('pg_frond',leaf,tex)
            shadow.opaque(leaf)
