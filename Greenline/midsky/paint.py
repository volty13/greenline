"""Build the gl_cirrus sky. Run with the project's portable Python interpreter.

The horizon is a cylindrical painting in azimuth and height/radius. It is
sampled by the same camera rays on all six faces. Angles increase clockwise
from Process RED (+X). The skyline and both cloud layers wrap around 360°.
"""
from pathlib import Path
import math
import sys
import argparse
import time

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'kit'))
sys.path.insert(0,str(HERE))
import textiles
from city import SKY
from textiles import sm, mix, sat, gauss

TAU = 2*math.pi
WIDTH = 15360
R = WIDTH / TAU
TOP = 0.72
LOW = 0.0
SUN = math.atan2(-.62,-.45)
WHITE = np.float32((255,254,249))


def lay(dst, src, alpha):
    dst += (src - dst)*sat(alpha)[...,None]


def field(shape,x,y,rng):
    # A bilinear value-noise field. Width wraps on the azimuth axis.
    values=rng.standard_normal(shape,dtype='f')
    coords=np.stack(np.broadcast_arrays(y*shape[0],x*shape[1]))
    return ndi.map_coordinates(values,coords,order=1,mode='grid-wrap')


def clouds(seed,mid,brightness):
    """Trace nearest fronts of overlapping cloud puffs in cylindrical space.
    Thickness, light angle and altitude produce lit rims and cool undersides.
    """
    rng=np.random.default_rng(seed)
    top=mid+.215
    height=int(.39*R)
    width=WIDTH
    d=np.zeros((height,width),dtype='f')
    def puff(u,v,rx,ry,z):
        x0=int(math.floor(u-rx));x1=int(math.ceil(u+rx))
        y0=max(0,int(math.floor(v-ry)));y1=min(height,int(math.ceil(v+ry)))
        if y1<=y0:return
        x=np.arange(x0,x1,dtype='f')[None,:]
        y=np.arange(y0,y1,dtype='f')[:,None]
        shape=1-((x-u)/rx)**2-((y-v)/ry)**2
        # A slightly flattened hemisphere. The depth test avoids layering
        # silhouettes over the rounded central mass of larger clouds.
        t=np.where(shape>0,z+np.sqrt(np.maximum(0,shape))*ry,0.)
        jj=(x[0]%width).astype(int)
        d[y0:y1,jj]=np.maximum(t,d[y0:y1,jj])
    for step in range(47):
        x0=(step+rng.uniform(-.45,.45))*width/47
        y0=(top-mid+rng.uniform(-.026,.03))*R
        size=R*rng.uniform(.024,.068)
        for k in range(14):
            j=rng.uniform(-1.6,1.6)
            px=x0+j*size*2.15
            py=y0+size*(.35*j*j+rng.uniform(-.8,.65))
            scale=size*rng.uniform(.45,1.2)
            dist=rng.uniform(0,1.2)*size
            puff(px,py,scale*rng.uniform(1.05,1.8),scale,dist)
            for _ in range(15):
                a=rng.uniform(-np.pi,np.pi)
                dx,dy=np.cos(a)*scale*1.04,np.sin(a)*scale*.78
                t=scale*rng.uniform(.13,.41)
                puff(px+dx,py+dy,t*1.26,t,dist+scale*rng.uniform(-.38,.70))
    # Refine the edges with periodic turbulence, then shade with the
    # directional slope of each puff plus soft, high-frequency scattering.
    out=np.empty((height,width,4),dtype='u1')
    density=ndi.gaussian_filter(d,3,mode=('nearest','wrap'))
    # Each tile needs the support of both the contour warp and blur kernels.
    padding=64
    active=slice(padding,-padding)
    for i in range(0,width,960):
        W=min(960,width-i)
        xx=np.arange(i-padding,i+W+padding,dtype='f')[None,:]
        yy=np.arange(height,dtype='f')[:,None]
        dist=density[:,np.arange(i-padding,i+W+padding)%width]
        n=xx/width
        m=yy/height
        fb=np.random.default_rng(seed+123)
        def noise():
            return sum(k*field((h,w),n,m,fb) for h,w,k in [(12,170,.62),(27,375,.29),(67,910,.16),(122,1964,.073),(281,3801,.035)])
        perturb=noise()
        dx=np.clip(noise()*13.,-45.,45.)
        vertical=top-yy/R
        size=ndi.gaussian_filter(dist,4.)
        gy,gx=np.gradient(size)
        tosun=np.sin(SUN-xx/R)
        L=(-.62*gx*tosun+.98*gy+.31)/(1+gx*gx+gy*gy)**.5
        lit=sat(.358+.345*L+1.26*(vertical-mid)+.088*perturb)
        # Scatter into the thin edge of banks.
        glow=gauss(dist/25.)
        lit+=.32*glow
        col=mix((136.,182.,231.),(255.,255.,255.),sm(-.002,.771,lit))
        col+=brightness
        # Side-light warms the high spots, aerial perspective softens shadows.
        col[:,:,0]+=5*sat(gy)
        uv=np.stack([np.clip(yy+perturb*16.,0.,height-1.),xx+dx])
        view=out[:,i:i+W]
        local=np.stack([uv[0],uv[1]-i+padding])
        for c in range(3):
            # Sample horizontally across the entire period, including the seam.
            view[:,:,c]=np.uint8(np.clip(ndi.map_coordinates(col[:,:,c],local[:,:,active],order=1,mode='nearest'),0,255))
        alpha=ndi.map_coordinates(density,uv[:,:,active],order=1,mode='grid-wrap')
        fade=sm(mid-.125,mid-.025,vertical)*sm(top,top-.012,vertical)
        view[:,:,3]=np.uint8(np.clip(alpha*18.,0,255)*fade)
    return top,out


class Strip:
    """One segment of skyline, with one continuous angular screen transform."""
    def __init__(self,start,end):
        self.x0=start
        self.x1=end
        self.top=TOP
        self.angle=(np.arange(start,end,dtype='f')[None,:]+.5)/R
        self.alt=TOP-(np.arange(int((TOP-LOW)*R),dtype='f')[:,None]+.5)/R
        self.view=np.zeros((len(self.alt),end-start,4),dtype='f')

    def window(self,a,b,lo=.0,hi=.72):
        x=slice(max(0,int(a*R)-self.x0),max(0,math.ceil(b*R)-self.x0))
        y=slice(max(0,int((self.top-hi)*R)),max(0,math.ceil((self.top-lo)*R)))
        return self.view[y,x],self.angle[:,x],self.alt[y,:]

    def paint(self,rgba,color,opacity):
        alpha=sat(opacity)
        final=alpha+(1-alpha)*rgba[...,3]
        lay(rgba[...,:3],color,alpha/np.maximum(final,1.e-6))
        rgba[...,3]=final

    def cloudbank(self,top,bank,opacity=1.):
        i=int(round((self.top-top)*R))
        x=np.arange(self.x0,self.x1)%WIDTH
        start=max(0,-i)
        dst=self.view[max(0,i):max(0,i)+bank.shape[0]-start,:]
        arr=bank[start:start+len(dst),x].astype('f')
        self.paint(dst,arr[:,:,:3],arr[:,:,3]*(opacity/255))

    def bridge(self,x1,x2,y1,y2,bow,width,fog=.0):
        if x1>x2:x1,x2,y1,y2=x2,x1,y2,y1
        view,x,y=self.window(x1,x2,min(y1,y2)-abs(bow)-width*5,max(y1,y2)+abs(bow)+width*5)
        if not view.size:return
        t=(x-x1)/(x2-x1)
        s=t*(1.-t)*4
        elevation=(1-t)*y1+t*y2+s*bow
        depth=width*(1+.25*s)
        q=(elevation-y)/depth
        # The white guide rail, blue glass band, cantilever and underside.
        panels=mix((168,203,231),(246,252,255),sm(.93,.73,q))
        lay(panels,(128.,176.,218.),sm(.06,.14,q)*sm(.37,.23,q))
        lay(panels,(242.,251.,255.),1-sm(.05,.12,q))
        lay(panels,(118.,163.,209.),sm(.76,.86,q))
        lay(panels,(86.,138.,185.),sm(.85,1.23,q))
        seams=np.abs(np.mod((t-.05*s)*30.,1.)-.5)
        lay(panels,(118.,163.,210.),sm(.45,.5,seams)*sm(.1,.45,q)*.53)
        lay(panels,(236.,249.,255.),sm(1.25,1.43,q))
        lay(panels,(225.,242.,255.),fog)
        opacity=sm(-.02,.04,q)*sm(1.68,1.58,q)
        self.paint(view,panels,opacity)
        # Pier shafts taper beneath the beams.
        for f in (.23,.69):
            where=x1+(x2-x1)*f
            h=(1-f)*y1+f*y2+bow*4*f*(1-f)-width*1.42
            w=width*.34
            block,xx,yy=self.window(where-2*w,where+2*w,.05,h+.004)
            if not block.size:continue
            coord=(xx-where)/w
            pillarShade=mix((248.,251.,255.),(160.,203.,234.),sm(-.1,.35,coord))
            shade=sm(h-.012,h,yy)
            paint=mix(pillarShade,(108.,152.,196.),shade*.57)
            lay(paint,(225.,242.,255.),fog+.1)
            use=sm(1.06,.92,np.abs(coord)/(1+sm(h-.023,h,yy)*.88))*(yy<h)
            self.paint(block,paint,use)

    def tower(self,a,w,h,key,fog=0.,lime=False,spire=False):
        rng=np.random.default_rng(key)
        lean=rng.uniform(-.012,.012)
        hi=h+.096
        view,x,y=self.window(a-w*.65,a+w*.65,.05,hi)
        if not view.size:return
        # x increases towards camera right. Two elevations meet at a displaced
        # arris, beveled edges catch separate strips of direct light.
        x=(x-a)/w+.5
        split=rng.uniform(.24,.74)
        left=bool(rng.integers(2))
        u=np.where(x<split,x/split,(x-split)/(1.-split))
        u=sat(u)
        depth=np.where(x<split,u,1.-u)
        top=h+(depth-1.)*w*.19+(x-.5)*lean
        panel=(y-.05)/rng.uniform(.0045,.0085)
        plate=np.mod(panel,1.)
        frame=sm(.22,.04,plate)+sm(.87,1.,plate)
        vertical=np.abs(np.mod(u*int(rng.integers(4,10)),1.)-.5)
        wall=mix((105.,185.,230.),(14.,107.,178.),sm(.162,h+.032,y))
        wall=np.broadcast_to(wall,(*view.shape[:2],3)).copy()
        # Reflected bands, diagonal sky light and opaque side stripes.
        lay(wall,(199.,231.,249.),(x<split)*.31)
        wheel=np.sin(18.*u+key)*.05
        lay(wall,WHITE,.55*gauss((u-.69)/.12)+.07*gauss((u-.18)/.12)+wheel)
        lay(wall,(219.,242.,250.),sm(.41,.5,vertical)*.40)
        lay(wall,(212.,238.,250.),.16*frame)
        reflection=gauss((y-.67*h-(x-.5)*.045)/.003)+.35*gauss((y-.67*h-.009-(x-.5)*.045)/.006)
        lay(wall,(241.,252.,255.),reflection*.8)
        if lime:
            accent=(x<split) if left else (x>split)
            g=mix((180.,229.,29.),(105.,173.,48.),sm(.22,.96,u))
            g=g*(1-(.05*frame)[...,None])
            lay(wall,g,accent*.95)
            lay(wall,(230.,248.,176.),accent*sm(.38,.47,vertical)*.24)
        if key%4==0:
            lay(wall,(241.,249.,255.),sm(.39,.55,frame)*.24)
        if key%3==0:
            mask=(np.mod(panel*.25,1.)<.08)
            lay(wall,(214.,235.,248.),mask*.74)
        trim=(u<.108)|(u>.91)
        if key%5==1:trim |= (u<.48)&(x>split)
        if key%4==2:trim |= (u>.72)&(x<split)
        trim |= (np.abs(x-split)<.064)
        if key%6==0:
            trim |= (x<split)&(u<.71)
        if key%4==0 and not lime:
            trim |= (u>.54)&(x>split)
        face=mix((255.,254.,248.),(182.,214.,240.),sm(split-.02,split+.02,x))
        lay(face,(251.,252.,253.),sm(.02,.0,u)+sm(.970,.99,u))
        lay(wall,face,trim)
        lay(wall,WHITE,sm(top-.0023,top-.0015,y))
        crown=sm(.18,.09,u)+sm(.84,.89,u)
        roof=top+crown*np.minimum(.0029,w*.12)
        shade=sm(-.03,.024,x)*sm(1.03,.976,x)*sm(roof+.00035,roof-.00035,y)
        skyline=sm(h-.01,h+.012,y)*gauss((x-.1)/.09)
        lay(wall,WHITE,skyline)
        # Setbacks and structures on the roof.
        if spire:
            for i,(W,H) in enumerate(((.515,.014),(.31,.039),(.061,.086),(.023,.096))):
                delta=x-.48
                cap=sm(h+H+.0003,h+H-.0003,y)*sm(W*.5+.011,W*.5-.011,np.abs(delta))*sm(h-.005,h+.002,y)
                crest=mix((255.,254.,249.),(184.,214.,244.),sm(.04,.09,delta))
                lay(wall,crest,cap)
                shade=np.maximum(shade,cap)
        elif key%5==0:
            pole=(np.abs(x-.23)<.023)&(y<h+.015)&(y>h-.008)
            lay(wall,WHITE,pole)
            shade=np.maximum(shade,pole)
        # Haze makes lower stories disappear behind cloud.
        air=1-(1.-fog)*(.97-.66*gauss((y-.117)/.115))
        lay(wall,(210.,236.,253.),air)
        self.paint(view,wall,shade*sm(.087,.15,y))

# azimuth, angular width, roof slope, key, haze, garden glass, spire.
# The hero towers flank the two observatories from both primary approaches.
DISTRICT=[
 (-.1,1.3,.24,41,.52,0,0),(-24.8,1.25,.331,44,.3,0,0),
 (-23.1,1.16,.306,11,.35,0,0),(-20.2,.9,.278,93,.59,0,0),
 (-13.6,2.1,.439,16,.20,1,0),(-11.98,1.28,.417,17,.15,0,0),
 (-8.72,.94,.274,31,.61,0,0),(-1.85,.78,.316,18,.5,0,0),
 (25.5,1.81,.386,36,.48,1,0),(27.5,1.26,.307,31,.53,0,0),
 (31.7,1.21,.335,87,.43,0,0),(32.85,1.64,.422,46,.32,0,0),
 (35.4,1.1,.319,61,.64,0,0),(40.3,1.89,.426,76,.18,0,1),
 (41.7,1.03,.371,99,.29,0,0),(45.68,.78,.291,74,.37,0,0),
 (48.95,1.65,.359,71,.34,1,0),(54.6,1.14,.268,33,.43,0,0),
 (59.6,2.14,.328,87,.21,0,0),(61.6,1.41,.379,64,.28,1,0),
 (71.2,1.41,.332,45,.4,0,0),(72.3,1.01,.291,42,.49,0,0),
 (89.2,.81,.252,64,.61,0,0),(95.0,1.4,.318,4,.34,0,0),
 (97.1,2.16,.413,11,.35,0,1),(102.8,1.7,.345,44,.21,0,0),
 (104.7,1.49,.381,71,.24,1,0),(110.3,1.63,.336,64,.4,0,0),
 (112.4,1.39,.357,46,.55,0,0),(123.9,1.31,.282,86,.5,0,0),
 (134.2,1.73,.361,72,.25,0,0),(135.5,1.21,.48,82,.16,0,0),
 (140.7,1.86,.373,51,.34,1,0),(142.6,1.0,.314,55,.52,0,0),
 (149.6,1.11,.272,53,.42,0,0),
]
# start/end azimuth, start/end slope, bow, section thickness, fog
LINKS=[
 (-24.8,-13.6,.245,.321,.032,.011,.24),
 (-23.1,-13.6,.264,.316,.003,.008,.37),
 (-12.,-8.72,.276,.24,.0,.006,.37),
 (25.5,32.85,.302,.34,.017,.009,.39),
 (32.85,40.3,.34,.312,.008,.012,.27),
 (32.85,40.3,.295,.286,-.015,.009,.33),
 (40.3,48.95,.265,.284,.014,.012,.24),
 (61.6,71.2,.295,.234,.031,.011,.32),
 (95.,97.1,.25,.25,.008,.009,.40),
 (97.1,104.7,.284,.319,.025,.013,.21),
 (102.8,112.4,.307,.277,.01,.009,.41),
 (134.2,140.7,.27,.249,-.008,.009,.21),
 (135.5,142.6,.346,.290,.008,.012,.29),
 (140.7,149.6,.245,.216,.018,.009,.45),
]


def panorama():
    banks=[clouds(327,.156,9),clouds(981,.094,2)]
    print('Clouds ready',flush=True)
    master=np.empty((int(TOP*R),WIDTH,4),dtype='u1')
    rng=np.random.default_rng(433)
    distant=[(a,rng.uniform(.52,1.6),rng.uniform(.159,.280),i,.68,0,0)
             for i,a in enumerate(np.arange(.03,360,1.05)+rng.uniform(-.42,.42,343))]
    # A varied counterpart on BLU. The architecture has rotational rhythm,
    # while clouds, background and facade treatments are independently lit.
    buildings=DISTRICT+[(a+180,w,h+(i%5-2)*.012,key+119,f,l,i==4 or sp)
                        for i,(a,w,h,key,f,l,sp) in enumerate(DISTRICT)]
    buildings=[(a,w*(1.55 if a%180<48 else 1.27),h,key,max(.02,f-.08),l,sp)
               for a,w,h,key,f,l,sp in buildings]
    bridges=LINKS+[(a+180,b+180,h,k,bow,th,f) for a,b,h,k,bow,th,f in LINKS]
    for i in range(8):
        strip=Strip(WIDTH*i//8,WIDTH*(i+1)//8)
        low=i*45
        high=low+45
        def towers(seq):
            for a,w,h,key,f,l,sp in seq:
                for offset in (-360,0,360):
                    az=a+offset
                    if az-w<=high and az+w>=low:
                        strip.tower(math.radians(az),math.radians(w),h,key,f,l,sp)
        towers(distant)
        strip.cloudbank(*banks[0],.94)
        for a,b,h,k,bow,th,f in bridges:
            for offset in (-360,0,360):
                if a+offset-3<=high and b+offset+3>=low:
                    strip.bridge(math.radians(a+offset),math.radians(b+offset),h,k,bow,th,f)
        towers(sorted(buildings,key=lambda b:-b[4]))
        strip.cloudbank(*banks[1])
        strip.view[:,:,3]*=255.*sm(0.,.07,strip.alt)
        master[:,strip.x0:strip.x1]=np.uint8(np.clip(strip.view,0.,255.))
    # A subpixel prefilter suppresses thin facade shimmer in camera pans.
    for k in range(4):
        master[:,:,k]=ndi.gaussian_filter(master[:,:,k],.68,mode=('nearest','wrap'))
    return master


def sample(rays,sky):
    x,y,z=rays
    a=np.arctan2(-y,x)
    r=np.sqrt(x*x+y*y)
    skyz=z/np.sqrt(r*r+z*z)
    u=a/TAU
    v=z/np.maximum(.0001,r)
    # Clear azure at the zenith, pale cyan towards the horizon. Keep a
    # smooth band of blue over the skyline to distinguish white structures.
    hi=(15.,87.,177.)
    middle=(51.,145.,230.)
    horizon=(192.,225.,251.)
    color=mix(horizon,middle,sm(.012,.476,skyz))
    lay(color,hi,sm(.416,1.,skyz))
    lay(color,(190.,220.,247.),sm(.14,-.38,skyz))
    rng=np.random.default_rng(782)
    flake=(field((16,42),u,skyz,rng)*.67+
           field((45,86),u,skyz,rng)*.26+
           field((99,172),u,skyz,rng)*.11+
           field((180,321),u,skyz,rng)*.063)
    # Airy streaks of cirrus above the outer buildings.
    wisps=(field((16,18),u,skyz,rng)*.52+field((50,39),u,skyz,rng)*.25+
           field((127,118),u,skyz,rng)*.13+field((242,288),u,skyz,rng)*.068)
    vapor=.04*flake+.48*sm(.73,1.65,flake)+.53*sm(.59,1.38,wisps)
    lay(color,(240.,250.,255.),vapor*sm(.14,.31,skyz)*sm(.78,.45,skyz))
    # Sunward scattering is a directional lobe instead of an overlaid flare.
    light=(-.45*x+.62*y+z)/np.sqrt((.45**2+.62**2+1.)*(r*r+z*z))
    scatter=np.exp((light-1.)*6.)
    lay(color,(238.,248.,255.),scatter*.33)
    lay(color,(252.,251.,245.),np.exp((light-1.)*104.)*.47)
    lay(color,WHITE,sm(.99942,.99995,light))
    if (v<TOP).any() and (v>LOW).any():
        xy=np.stack([(TOP-np.clip(v,LOW+.0004,TOP-.0004))*R-.5,a*R-.5])
        cloud=np.stack([ndi.map_coordinates(sky[:,:,k],xy,order=1,mode='grid-wrap') for k in range(4)],axis=2).astype('f')
        lay(color,cloud[:,:,:3],(cloud[:,:,3]/255.)*sm(LOW,.01,v)*sm(TOP,.71,v))
    return np.uint8(np.clip(color+.5,0,255))


def face_rays(face,u,t):
    # Source sky side order and up/down attachment edge convention.
    o=np.ones_like(u)
    if face=='rt':return o,-u,t
    if face=='ft':return -u,-o,t
    if face=='lf':return -o,u,t
    if face=='bk':return u,o,t
    if face=='up':return -t,-u,o
    if face=='dn':return t,-u,-o
    raise KeyError(face)


def makeface(face,size,sky):
    # Sample endpoints exactly, pairing the same corner and edge ray on
    # adjacent clamped sides of the cube. Tiny quantization differences vanish.
    a=np.linspace(-1.,1.,size,dtype='f')
    pixels=np.empty((size,size,3),dtype='u1')
    for j in range(0,size,160):
        uv=np.meshgrid(a,-a[j:j+160])
        rays=face_rays(face,*uv)
        pixels[j:j+160]=sample(rays,sky)
    return pixels


def preview(sky,w=1672,h=941,az=17.179,el=-6.31):
    # Same horizontal FOV as Process mid's reference camera.
    p=math.radians(-el)
    a=math.radians(az)
    u=(np.arange(w,dtype='f')+.5-w/2.)/(h*2./3)
    v=-(np.arange(h,dtype='f')+.5-h/2.)/(h*2./3)
    u,v=np.meshgrid(u,v)
    f=math.cos(p)+v*math.sin(p)
    x=f*math.cos(a)-u*math.sin(a)
    y=-f*math.sin(a)-u*math.cos(a)
    z=v*math.cos(p)-math.sin(p)
    return Image.fromarray(sample((x,y,z),sky))


def check_edges(edges):
    """Compare corresponding boundary rays, including the half-resolution zenith."""
    for i,side in enumerate(('rt','ft','lf','bk')):
        neighbor=('ft','lf','bk','rt')[i]
        assert np.array_equal(edges[side][1],edges[neighbor][3]),(side,neighbor)
        # Source attaches rt to the lower edge of up, then clockwise around it.
        upper=edges['up'][(2-i)%4]
        if i in (1,2):
            upper=upper[::-1]
        x=np.arange(len(upper))
        y=np.linspace(0,x[-1],len(edges[side][0]))
        linear=np.column_stack([np.interp(y,x,channel) for channel in upper.T])
        assert np.abs(linear-edges[side][0]).max()<=2,(side,'up')
        # The groundward hemisphere has faded to a uniform haze.
        assert np.all(edges[side][2]==edges['dn'][0][0]),(side,'dn')


def bake(sky,size):
    textiles.MATROOT=HERE/'tf/materials'
    edges={}
    for face in ('rt','lf','bk','ft','up','dn'):
        dim={'up':size//2,'dn':32}.get(face,size)
        pixels=makeface(face,dim,sky)
        edges[face]=[e.copy() for e in (pixels[0],pixels[:,-1],pixels[-1],pixels[:,0])]
        tex='skybox/'+SKY+face
        path=textiles.vtf(tex,pixels,clamp=True,mip=False)
        # Match trainyard's $hdrbasetexture fallback to the same RGB image.
        textiles.write_vmt(tex,'sky',{'$basetexture':tex,'$hdrbasetexture':tex,
                                      '$color':'[1.53 1.53 1.53]',
                                      '$nofog':1,'$ignorez':1})
        print(path.name,dim,flush=True)
    check_edges(edges)


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--preview',action='store_true')
    args.add_argument('--size',type=int,default=2048)
    options=args.parse_args()
    start=time.monotonic()
    sky=panorama()
    if options.preview:
        preview(sky).crop((0,0,1672,440)).save(HERE/'preview.png')
    else:
        bake(sky,options.size)
    print(f'Done in {time.monotonic()-start:0.1f}s.')
