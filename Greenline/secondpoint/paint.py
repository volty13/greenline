"""Rebuild the Greenline second-point finishes in physical Source units."""
from pathlib import Path
import os
import sys

for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
import textiles
from textiles import mix,sm,gauss
from midcargo.livery import Paint
from secondpoint import point
from validation.assets import check_vtf

WHITE=(227,231,228)
IVORY=(239,240,229)
PEARL=(205,216,218)
ALLOY=(133,153,154)
SLATE=(62,83,83)
LIME=(152,198,13)
LEAF=(107,156,20)


def spec(k):
    return point.specs()[k]


def save(k,data,ink=False):
    mat,w,h,_,_=spec(k)
    if not isinstance(data,Image.Image):data=Image.fromarray(np.uint8(np.clip(data,0,255)))
    assert data.size==(w,h),(k,data.size)
    f=textiles.vtf(mat,data,clamp=ink or k not in ('sq_shell','sq_edge','sq_under'))
    kv={'$basetexture':mat}
    if ink:
        kv.update({'$translucent':1,'$decal':1,'$vertexcolor':1,'$vertexalpha':1})
    else:
        kv.update({'$surfaceprop':'metal','$envmap':'greenline/gl_atrium',
                   '$envmaptint':'[.0034 .0034 .0031]'})
    textiles.write_vmt(mat,'LightmappedGeneric',kv)
    check_vtf(f.read_bytes(),f.name)


def digit(text,width,height,bold=True,stroke=0):
    # Tower and gate silhouettes match mid. Use medium weight on the deck.
    face='arialbd.ttf' if bold else 'arial.ttf'
    font=ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts'/face),1056)
    plane=Image.new('L',(1800,1500))
    ImageDraw.Draw(plane).text((65,15),text,font=font,fill=255,stroke_width=stroke)
    return plane.crop(plane.getbbox()).resize((width,height),Image.Resampling.LANCZOS)


def graphics():
    for k in ('1','2','8','9'):
        mask=Image.new('L',(512,512))
        ink=digit(k,296 if k=='1' else 422,427)
        mask.paste(ink,((512-ink.width)//2,(512-ink.height)//2))
        plate=Image.new('RGBA',(512,512),(112,163,11,0))
        plate.putalpha(mask)
        save('sq_'+k,plate,True)


def seam(x,width=.34):
    return -40.*gauss(x/width)+10.*gauss((x-.51)/.32)-7.*gauss(x/1.26)


def between(x,a,b):
    return sm(a-.18,a+.18,x)*sm(b+.18,b-.18,x)


def field(k,fn):
    _,w,h,sw,sh=spec(k)
    x=(np.arange(w,dtype='f')+.5-w*.5)[None,:]/sw
    dst=np.empty((h,w,3),'u1')
    rng=np.random.default_rng(42)
    for i in range(0,h,128):
        y=(h*.5-.5-np.arange(i,i+128,dtype='f'))[:,None]/sh
        out=fn(x,y)+rng.standard_normal((128,w,1),dtype='f')*.76
        dst[i:i+128]=np.clip(np.rint(out),0,255)
    return Image.fromarray(dst)


def pad(x,y):
    # Unbroken station lines on the two access ramps. The green trace follows
    # the exact capture volume: |Y| <= 120 and |X| + |Y| <= 248.
    a,b=abs(x),abs(y)
    edge=np.minimum(120.-b,(248.-a-b)*.70710678)
    r=np.hypot(x,y)
    base=mix(PEARL,WHITE,sm(-1.,1.,edge))
    u=(x+96)%96.-48
    v=(y+96)%96.-48
    base+=(seam(u,.27)+seam(v,.27))[...,None]*.56
    base=mix(base,SLATE,between(edge,-.84,10.))
    base=mix(base,LIME,between(edge,.05,8.35))
    # A quiet graphite channel and a recessed white annulus sit outside
    # the dynamic control point base, which retains its stock ownership skin.
    base=mix(base,ALLOY,sm(87.8,87.1,r))
    base=mix(base,IVORY,sm(85.2,84.8,r))
    base=mix(base,SLATE,sm(78.1,77.7,r))
    base=mix(base,LIME,between(r,70.,76.8))
    base=mix(base,WHITE,sm(67.2,66.8,r))
    base=mix(base,PEARL,sm(60.2,59.8,r))
    ticks=sm(1.5,1.15,np.minimum(a,b))*between(r,69.,86.)
    base=mix(base,WHITE,ticks)
    # A fine leading edge where the two raised catwalks meet the cap.
    base=mix(base,WHITE,between(b,190.,201.))
    base+=(seam(r-87.,.44)+seam(r-66.5,.4)+.48*seam(r-59.8,.29))[...,None]
    return base


def deck():
    image=field('sq_pad',pad)
    icon=Paint(256,256,(-32,-32,32,32))
    icon.leaf(-26,-25,52,1,2)
    colors=np.array([(*PEARL,0),(*LEAF,255),(*LIME,255)],'u1')
    ink=Image.fromarray(colors[np.asarray(icon.mask)]).resize((256,256),Image.Resampling.LANCZOS)
    image.paste(ink,(896,896),ink)
    save('sq_pad',image)


def wall(x,y):
    z=y+576.
    # Continue the datum unbroken across all six wall planes. The first
    # horizontal seam also straddles the original split at z=576.
    a=mix(WHITE,ALLOY,sm(476.,475.6,z))
    a=mix(a,LIME,between(z,720.,744.))
    return a+(seam((x+64)%128-64,.24)*.73+seam(z-576.,.26)*.55+
              seam(z-744.,.23)*.46+seam(z-720.,.23)*.46-
              48.*gauss((z-760.)/4.))[...,None]


def blade(x,z,front=False):
    border=np.minimum(80.6-abs(x),64.97-abs(z))
    a=mix(ALLOY,WHITE,sm(1.,3.,border))
    if not front:
        a+=(seam((z+6)%12-6,.33)*sm(3.2,3.8,border))[...,None]*.70
    return a+(seam(border-3.)*.84)[...,None]


def barriers():
    # 84 x 60 units of olive lettering and a short team colour rule. Raise the
    # stencil four units to balance the whitespace above and below the pair.
    ink=digit('02',336,240,bold=False,stroke=16)
    for team,c in (('red',(193,78,54)),('blu',(51,125,166))):
        k='sq_front_'+team
        image=field(k,lambda x,y:blade(x,y,front=True))
        image.paste((106,143,54),(344,376),ink)
        image.paste(c,(408,658,616,665))
        save(k,image)
    save('sq_back',field('sq_back',blade))


def panels():
    barriers()
    save('sq_shell',field('sq_shell',wall))
    for k,c in (('sq_under',(167,182,183)),('sq_edge',WHITE)):
        save(k,field(k,lambda x,y:np.asarray(c)+.9*np.sin(x*.15+y*.33)[...,None]))

    def panel(x,z):
        # Pale enamel service panels replace the stock computer banks. Align
        # the vertical returns with the actual one-unit-deep brush door.
        q=np.minimum(96.-abs(x),68.-abs(z))
        a=mix(ALLOY,PEARL,sm(.1,2.1,q))
        vertical=np.minimum(abs(x+32.),abs(x-24.))
        vents=between(x,-77.,-44.)+between(x,-21.,13.)
        slots=between(z,-43.,-29.)*between((z+44.)%3.,.6,1.65)
        a=mix(a,(105,122,127),slots*vents)
        return a+(seam(vertical,.45)+seam(z-44.)+seam(q-2.)*.54)[...,None]
    save('sq_panel',field('sq_panel',panel))

    def service(x,z):
        q=np.minimum(28.-abs(x),56.-abs(z))
        a=mix(SLATE,WHITE,sm(.49,.95,q))
        a=mix(a,(75,97,96),between(x,20.,22.65)*between(z,-23.,-9.))
        return a+seam(q-1.6,.24)[...,None]
    save('sq_service',field('sq_service',service))


if __name__=='__main__':
    textiles.MATROOT=HERE/'tf/materials'
    graphics()
    panels()
    deck()
