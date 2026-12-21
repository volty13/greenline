"""Surface art and local light for the rest area beyond the flank glass."""
from math import cos,sin,pi
import numpy as np
from PIL import Image,ImageDraw, ImageFilter
from textiles import MODEL,uv,mix,fbm,sm,gauss,write_model_texture,write_vmt,vtf

# Local directions are right, into the alcove, up. The bright clerestory
# uses the same solar slope as the finite opening in passages/atria.py.
SUN=np.array([.575,.455,1.])
MINT,INK,CHAR,WHITE,COOL,WOOD,LIME,WARM,LAMP,FABRIC,GOLD,PAPER,TEAL,DARK=range(14)


def paint(name,col,gain=None):
    plus={'$noshadow':1}
    if gain:plus['$color2']=gain
    write_model_texture('pf_'+name,col,clamp=True,plus=plus)


def base():
    colors=np.array([[164,206,173],[29,46,49],[69,82,86],[253,252,242],
                     [216,225,230],[226,196,154],[187,220,10],[234,229,206],
                     [255,240,175],[127,145,99],[131,102,66],[248,247,233],
                     [62,97,46],[40,56,60],[0,0,0],[0,0,0]])
    rgb=colors[:,None]*np.linspace(0,1.31,256)[None,:,None]
    key=MODEL+'pf_paints'
    vtf(key,rgb,clamp=True,mip=False)
    write_vmt(key,'UnlitGeneric',{'$basetexture':key,'$model':1,'$nocull':1,'$noshadow':1})

    u,v=uv(256,128)
    paint('strip',np.broadcast_to([255.,244.,216.],(*u.shape,3)),'[1.32 1.24 1.19]')
    paint('frost',mix((108,168,12),(222,244,57),.22+.67*(1-v)+.1*gauss((u-.74)/.12)))
    window=gauss((v-.023)/.127)+.19*gauss((v-.19)/.34)
    recess=.89-.26*gauss(u/.055)-.24*gauss((u-1)/.117)-.2*gauss((1-v)/.18)
    paint('reveal',recess[...,None]*[174.,185.,198.]+window[...,None]*[84.,64.,36.])
    paint('diffuser',mix((205,218,238),(255,253,232),sm(0,.29,np.minimum.reduce([u,v,1-u,1-v]))),
          '[1.16 1.16 1.15]')


def wood(u,v):
    veins=fbm(u,v,8,13,3)
    bands=.064*fbm(u,v+.013*veins,6,56,4)+.034*veins
    return np.array([207.,164.,116.])*(1.+bands[...,None])


def sun(x,y,z):
    # Project the casement from the high reveal down across wall, seat and floor.
    a=x+SUN[0]*(164.-z)
    b=y+SUN[1]*(164.-z)
    w=.94+.011*(164.-z)
    def edge(p):
        return sm(-w,w,p)
    light=edge(a-55.)*edge(212.-a)*edge(b-56.)*edge(190.-b)
    for center in (79.,172.):
        light*=edge(abs(center-a)-1.9)
    return light


def lit(color,x,y,z,ao,gain=1.):
    return color*(np.array([.80,.858,.935])+sun(x,y,z)[...,None]*[.377,.246,.086])*ao[...,None]*gain


def walls():
    u,v=uv(512,512)
    z=168.*(1.-v)
    for mat,lenx in [('rear',272.),('side',194.),('return',194.)]:
        x=u*lenx
        edge=np.minimum(lenx-x,x)
        shade=.94-.24*gauss(edge/14.)-.21*gauss((z-10.)/13.)-.065*gauss((z-168)/18.)
        shade-=.038*gauss(((x+2)%58-2)/.4)
        shade+=.04*fbm(u,v,18,18,4)*.24
        rgb=np.array([215.,219.,219.])*shade[...,None]
        rgb+=gauss((z-146)/14.)[...,None]*[36.,31.,16.]
        if mat=='return':
            rgb*=.86
            rgb*=1.-.2*gauss(np.maximum(0.,104.-x)/12.)[...,None]
        if mat=='side':
            rgb+=sun(-8.,x,z)[...,None]*[56.,35.,12.]
            rgb*=1.-.17*gauss((x-119.)/7.)[...,None]
        if mat=='rear':
            rgb*=1.-.33*gauss((x[...,None]-147)/28)
            rgb*=1.-.2*gauss(np.maximum(0.,abs(x-219)-31)/4.)[...,None]*sm(133.,118.,z[...,None])
        paint(mat,rgb)
    # Continuous limewash finish around a radiused, freestanding wall.
    u,v=uv(1024,512)
    run=u*204.
    theta=np.clip((run-149.)/19.,0.,np.pi/2.)
    x=-8.+np.minimum(run,149.)+19*np.sin(theta)
    y=119.+19.*(1.-np.cos(theta))+np.maximum(run-149.-19*np.pi/2,0.)
    z=10.+132.*(1.-v)
    ao=.977-.26*gauss((z-10.)/12.)-.19*gauss(run/9.)-.25*sm(130.,180.,run)
    ao-=.19*gauss(np.maximum(0,abs(x-103)-37.)/5.5)*gauss(np.maximum(0,abs(z-50.)-14.)/4.5)
    ao-=.12*gauss((z-30.)/14.)
    ao+=.009*fbm(u,v,70,42,4,seed=5)+.015*fbm(u,v,12,8,3,seed=65)
    ao+=.052*gauss((theta-.49)/.29)
    surface=lit([224.,218.,199.],x,y,z,ao)
    surface+=gauss((z-143.)/11.)[...,None]*[25.,27.,10.]
    paint('plaster',surface)
    u,v=uv(512,256)
    x,y=u*272.-8.,(1.-v)*194.
    edge=np.minimum.reduce([x+8.,264.-x,y,194.-y])
    cap=.98-.21*gauss(edge/16.)
    paint('lid',cap[...,None]*[201.,211.,223.])

def shadow(tris,bounds,z,shape,blur):
    # Restrict projectors to furniture above the receiving plane. Two soft
    # penumbras combine local contact and light scattered by the roof diffuser.
    w,h=shape
    a,b,c,d=bounds
    tex=Image.new('L',(2*w,2*h))
    g=ImageDraw.Draw(tex)
    for tri in tris:
        if tri[:,2].max()<=z+.06:continue
        q=tri-np.maximum(0.,tri[:,2:]-z)*SUN/SUN[2]
        x=(q[:,0]-a)*2*w/(b-a)
        y=(d-q[:,1])*2*h/(d-c)
        g.polygon(list(zip(x,y)),fill=255)
    def soft(r):
        q=tex.filter(ImageFilter.GaussianBlur(radius=r))
        return np.asarray(q.resize(shape,Image.Resampling.BOX),float)/255.
    return .69*soft(blur)+.31*soft(blur*3.)


def floor(m):
    u,v=uv(512,512)
    x,y=u*272.-8.,(1.-v)*194.
    d=np.minimum.reduce([x+8.,264.-x,y,194.-y])
    shadows=shadow(m.cast,(-8.,264.,0.,194.),10.,(512,512),2.15)
    ao=.96-.25*gauss(d/14.)
    ao-=.094*gauss(((x+6)%36-2.)/.42)+.085*gauss(((y+6)%36-2.)/.42)
    ao-=.31*gauss((x-42.)/21.)*gauss((y-60.)/21.)
    ao-=.35*gauss(np.maximum(abs(x-96)-54.,0.)/8.)*gauss((y-100.)/22.)
    ao-=.21*gauss(np.maximum(x-160,0.)/11.)*gauss((y-120.)/11.)
    color=lit([219.,216.,204.],x,y,10.,ao)
    color*=1.-.29*shadows[...,None]
    color+=gauss((y-87)/5.)[...,None]*gauss(np.maximum(abs(x-101.)-45.,0.)/12.)[...,None]*[61.,44.,19.]
    paint('tile',color)
    m.surface('tile',(-8.,264.),(0.,194.),10.)


def bench():
    u,v=uv(512,128)
    p=wood(u,v)
    x=50.+u*111.
    y=119.-v*32.
    ao=.96-.24*gauss(np.maximum(abs(x-103.)-36.,0.)/5.)*gauss((y-113)/4.)
    ao-=.27*gauss((y-120)/5.)
    paint('seat',lit(p,x,y,34.,ao))
    z=15.+v*20.
    relief=.59+.36*v+.117*gauss(((z-25.24+.52)%4.18-.52)/.38)
    paint('edge',lit(p,x,87.,z,relief))
    x=65.+u*75.
    z=65.8-v*31.8
    weave=.029*fbm(u,v,66,34,4)+.012*np.sin(u*671.)
    edge=np.minimum.reduce([u,1.-u,abs(u-.55)])
    ao=.93-.23*gauss((v-1)/.14)+.087*gauss((v-.09)/.062)
    ao-=.24*gauss(edge/.012)+.063*gauss(edge/.061)
    ao+=.039*gauss((edge-.018)/.004)
    ao+=.043*gauss((v-.035)/.01)-.061*gauss(v/.025)
    paint('pad',lit([141.,151.,101.],x,108.+4.*(1.-v),z,ao+weave))
    x=185.+u*54.
    z=119.-v*109
    ao=.86-.24*gauss((x-185.)/4)-.19*gauss((z-119.)/7.)
    ao-=.23*gauss((z-9.)/8.)+.16*gauss((x-233.)/8.)
    ao+=.11*sm(232.,234.,x+.32*z)
    grain=.66*wood(v,u)+.34*np.array([215.,202.,175.])
    paint('door',grain*ao[...,None])
