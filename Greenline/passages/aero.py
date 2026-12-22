"""Original v2.0.0 Frutiger Aero panels. The current build uses bamboo.py.

Screen coordinates are in physical panel heights. Generate at the actual
aspect of the display before fitting Source's power-of-two UV rectangles.
"""
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import gaussian_filter,map_coordinates

WHITE=(255,255,255)
CYAN=(138,252,255)


def fade(lo,hi,x):
    v=np.clip((x-lo)/(hi-lo),0.,1.)
    return v*v*(3.-2.*v)


def glow(t):
    return np.exp(-t*t)


def glaze(a,rgb,w):
    a+=(np.asarray(rgb,'f')-a)*np.asarray(w,'f').clip(0,1)[...,None]


def ramp(t,stops):
    c=np.empty((*t.shape,3),'f')
    c[:]=stops[0][1]
    for (a,_),(b,col) in zip(stops,stops[1:]):
        glaze(c,col,(t-a)/(b-a))
    return c


def bytes_rgb(rgb):
    return np.rint(rgb).clip(0,255).astype('u1')


def coast_mask(w=2048,h=1024):
    from passages.inlays import coastlines
    mask=Image.new('L',(w,h))
    pen=ImageDraw.Draw(mask)
    def land(vertices,fill=255):
        pen.polygon([(round((x+180)*w/360.),round((90-y)*h/180.)) for x,y in vertices],fill)
    for outline in coastlines():land(outline)
    for poly in (
        [(-82,73),(-88,75),(-82,78),(-74,78),(-67,69),(-75,64),(-78,70)],
        [(-92,81),(-74,83),(-68,80),(-73,79),(-86,78)],
        [(-114,73),(-100,74),(-104,68),(-113,70)],[(-24,66),(-16,66),(-13,64),(-22,63)],
        [(-85,23),(-79,22),(-74,20),(-77,20)],[(145,-5),(152,-6),(148,-10),(138,-7),(134,-3)],
        [(120,17),(122,18),(124,11),(126,8),(122,6),(121,13)],
        [(107,-6),(116,-8),(112,-9),(105,-7)],[(173,-35),(178,-38),(176,-41),(172,-38)],
        [(173,-41),(173,-44),(167,-47),(166,-45)]):land(poly)
    for lake in (
        [(47,47),(52,45),(54,37),(50,37),(48,42)],
        [(28,42),(34,46),(41,43),(37,41)],[(-92,47),(-86,49),(-82,46),(-84,42),(-87,45)]):
        land(lake,0)
    return np.asarray(mask,'f')/255.


def earth(lon,lat):
    shape=np.stack([(90.-lat)*(1024/180.),(lon+180.)*(2048/360.)])
    land=map_coordinates(coast_mask(),shape,order=1,mode='nearest')
    meridian=np.abs((lon+7.5)%15.-7.5)*np.maximum(.3,np.cos(np.radians(lat)))
    parallel=np.abs((lat+7.5)%15.-7.5)
    return land,np.minimum(meridian,parallel)


class Glass:
    def __init__(self,width,height,stops):
        self.w,self.h=width,height
        self.x=(np.arange(width,dtype='f')[None,:]+.5)/height
        self.y=(np.arange(height,dtype='f')[:,None]+.5)/height
        self.aspect=width/height
        self.u=self.x/self.aspect
        self.rgb=np.empty((height,width,3),'f')
        self.rgb[:]=ramp(self.y,stops)

    def mist(self,cx,cy,rx,ry,rgb,alpha):
        glaze(self.rgb,rgb,alpha*glow((self.x-cx)/rx)*glow((self.y-cy)/ry))

    def sparkle(self,cx,cy,r,gain=1.):
        x,y=(self.x-cx)/r,(self.y-cy)/r
        rot=x+.18*y
        d=np.hypot(x,y)
        light=(.27*glow(1.7*d)+glow(5.*d)+
               .78*glow(rot*31.)*glow(y*1.3)+.78*glow((y-.18*x)*31.)*glow(x*1.18))
        glaze(self.rgb,WHITE,.69*gain*light)

    def arc(self,a,b,lift,weight,strength=1.,colour=WHITE):
        x0,y0=a
        x1,y1=b
        assert x0<x1
        t=np.clip((self.x-x0)/(x1-x0),0.,1.)
        width=np.sqrt(1.+((y1-y0-4*lift*(1.-2.*t))/(x1-x0))**2)
        d=(self.y-((1-t)*y0+t*y1-4.*lift*t*(1.-t)))/width
        line=glow(d/weight)+.2*glow(d/(weight*4.))
        glaze(self.rgb,colour,line*strength*fade(.003,.09,t)*fade(.997,.91,t))

    def orb(self,cx,cy,r,mode='dew',alpha=1.):
        # A refracted background, Fresnel edge and broad, rounded upper
        # reflection keep the little screens readable from across the room.
        h=self.h
        box=np.s_[max(0,int(h*(cy-r))-2):int(h*(cy+r))+3,max(0,int(h*(cx-r))-2):int(h*(cx+r))+3]
        yy,xx=np.mgrid[box]
        x=((xx.astype('f')+.5)/h-cx)/r
        y=((yy.astype('f')+.5)/h-cy)/r
        d=np.hypot(x,y)
        z=np.sqrt(np.clip(1.-d*d,0.,1.))
        img=self.rgb[box]
        if mode=='dew':
            zoom=.71+.48*(1.-z)**2
            sx=(cx+x*r*zoom)*h
            sy=(cy+y*r*zoom)*h
            body=self.rgb[sy.astype(int).clip(0,self.h-1),sx.astype(int).clip(0,self.w-1)].copy()
            glaze(body,(6,111,155),.12+.32*(1.-z)+.21*glow((y+.48)/.44))
            glaze(body,CYAN,.40*glow((y-.56)/.44))
        elif mode=='world':
            tilt=np.radians(15.)
            lat=np.degrees(np.arcsin(np.clip(-y*np.cos(tilt)+z*np.sin(tilt),-1.,1.)))
            lon=np.degrees(np.arctan2(x,z*np.cos(tilt)+y*np.sin(tilt)))+30.
            land,grid=earth((lon+180.)%360.-180.,lat)
            blurred=gaussian_filter(land,max(.2,r*h*.024))
            body=ramp(y+.12*x,[(-1,(32,181,232)),(-.2,(0,139,200)),(.28,(2,109,186)),(1,(32,234,244))])
            glaze(body,(169,255,248),np.maximum(0.,blurred-land)*1.25)
            leaves=ramp(y+.29*x,[(-.95,(227,255,76)),(-.48,(165,222,21)),(.1,(107,189,12)),(.65,(20,153,84))])
            glaze(body,leaves,gaussian_filter(land,max(.3,r*h*.002)))
            glaze(body,WHITE,glow(grid/.20)*.34)
            glaze(body,(2,71,128),.63*(1.-z)**1.85)
            glaze(body,WHITE,.062*glow((d-.84)/.048))
        else:
            body=ramp(y+.095*x,[(-1,(182,237,14)),(-.15,(111,191,0)),(.37,(82,157,8)),(1,(225,255,26))] if mode=='lime' else
                      [(-1,(122,244,253)),(-.05,(4,163,221)),(.28,(0,110,191)),(.84,(0,202,229)),(1,(81,250,251))])
            glaze(body,(8,71,94),.48*(1.-z)**1.5)
        glaze(body,(7,78,101),.50*glow((d-.945)/.038))
        glaze(body,CYAN if mode!='lime' else (243,255,124),.61*glow((d-.808)/.18)*fade(.17,.87,y))
        # Two-dimensional reflection of a white dome and a curved skylight.
        spec=np.hypot((x+.05)/.91,(y+.56)/.427)
        cap=fade(1.018,.963,spec)*fade(.954,.88,d)
        glaze(body,WHITE,cap*fade(.03,-.94,y)*(.53 if mode=='world' else .81))
        glaze(body,WHITE,.93*glow(np.hypot((x+.36)/.235,(y+.68-.32*x)/.081)))
        glaze(body,WHITE,.98*glow(np.hypot((x+.61)/.068,(y+.54)/.038)))
        glaze(body,WHITE,(.32+.54*glow((y-.34)/.3))*glow((d-.94)/.022))
        glaze(body,WHITE,(.68+.26*glow((y+.4)/.55))*glow((d-.986)/.012))
        glaze(body,WHITE,.46*glow((d-.84)/.04)*glow((x-.48)/.35)*fade(.15,.43,y))
        glaze(img,body,fade(1.+.55/(r*h),1.-.55/(r*h),d)*alpha)

    def leaf(self,a,b,width,hue=0.):
        x0,y0=a
        x1,y1=b
        vx,vy=x1-x0,y1-y0
        length=np.hypot(vx,vy)
        t=((self.x-x0)*vx+(self.y-y0)*vy)/length**2
        u=np.clip(t,.0001,.9999)
        bend=4*u*(1-u)
        normal=((self.y-y0)*vx-(self.x-x0)*vy)/length
        mid=width*bend*(.35-.74*u)
        v=(normal-mid)/(width*(bend**.90)+.0001)
        alpha=fade(1.,.96,abs(v))*fade(0.,.01,t)*fade(1.,.99,t)
        # The two faces of a curled leaf and its fine diagonal veins.
        bright=.21+.57*u+.1*glow((v-.41)/.36)-.115*v*v
        bright+=.23*fade(.02,-.04,v)+hue
        bright+=.048*glow(np.sin((u-.22*abs(v)*bend)*23.)/.23)
        rgb=ramp(bright,[(0.,(10,113,35)),(.48,(110,189,4)),(.8,(184,222,2)),(1.1,(247,255,95))])
        glaze(rgb,(238,255,139),.85*glow(v/.043)+.44*glow((abs(v)-.97)/.05))
        glaze(self.rgb,rgb,alpha)

    def currents(self,phase=0.,sky=False):
        u,v=self.u,self.y
        t=2*np.pi*u+phase
        for k in (0,1,2):
            wave=.62+.16*np.sin(t+1.12-.69*k)+.088*np.sin(1.3*t-.75*k)
            spread=.02+.135*(.5+.5*np.cos(t-.4*k))
            y=(v-wave)/spread
            if (k==2 and sky) or (k==1 and not sky):
                rgb=ramp(y,[(-.3,(224,255,115)),(.45,(164,222,5)),(1.5,(45,182,71))])
            else:
                rgb=ramp(y,[(-.3,(199,255,255)),(.5,(59,221,240)),(2.,(0,127,213))])
            alpha=fade(-.02,.04,y)*fade(1.35,.67,y)
            glaze(self.rgb,rgb,alpha*(.82 if k==1 else .49))
            glaze(self.rgb,WHITE,.6*glow((v-wave)/.005)+.11*glow(y*1.6))
            glaze(self.rgb,WHITE,.2*glow((v-wave+.027+.015*np.cos(t))/.0022))

    def gloss(self,amount=.5):
        edge=np.minimum(np.minimum(self.x,self.aspect-self.x),np.minimum(self.y,1.-self.y))
        seam=.35-.13*self.u+.062*np.sin(4.*self.u+.2)
        glaze(self.rgb,WHITE,amount*fade(seam+.009,seam-.008,self.y)*(.07+.35*glow((self.u-.23)/.33))*(1.-self.y))
        self.rgb*=1.-.23*glow(edge[...,None]/.018)
        glaze(self.rgb,(231,254,255),.28*glow((edge-.008)/.0017))

    def finish(self,w=None,h=None,*,plate='instrument'):
        # The milky laminate on the glazing is the same at every console.
        # Grade in design space before filtering mips, preserving specular
        # whites and dark details. The monochrome service dials are separate.
        out=self.rgb.copy()
        if plate!='mono':
            r,g,b=self.rgb.transpose(2,0,1)
            lagoon=fade(0.,55.,b-r)*fade(-60.,12.,b-g)
            leaf=fade(0.,73.,g-b)
            water=np.dstack((.717*r+.203*g+.08*b,
                             .85*g+.15*b,
                             .09*r+.38*g+.53*b))
            glaze(out,water,lagoon)
            chartreuse=np.dstack((.71*r+.29*g,.1*r+.87*g+.03*b,.94*b+.06*g))
            glaze(out,chartreuse,leaf*.73)
            # Pale reflected clerestory light across the two large boards.
            mist={'wall':.11,'atlas':.18,'instrument':.095}[plate]
            glaze(out,(232,238,226),mist*(.82+.24*self.y)*(1.-.52*leaf))
        art=Image.fromarray(bytes_rgb(out))
        if w and h:art=art.resize((w,h),Image.Resampling.LANCZOS)
        return np.asarray(art)


def island():
    """Sun on a glass globe above rolling grass, at the end of IT."""
    a=Glass(2080,1020,[(0.,(0,125,203)),(.28,(47,197,245)),(.59,(196,248,255)),
                     (.69,(242,255,252)),(.71,(73,198,235)),(1.,(8,151,213))])
    x,y,u=a.x,a.y,a.u
    a.mist(.48,.37,.45,.43,(243,255,255),.99)
    a.mist(1.65,.50,.46,.38,(255,255,255),.7)
    a.mist(.48,.37,.18,.18,(255,255,228),.94)
    # Wisps above the horizon. Two octaves of stretched, band-limited noise.
    rng=np.random.default_rng(411)
    cloud=np.zeros((a.h,a.w),'f')
    for w,h,weight in [(21,26,1.),(46,64,.55),(108,138,.25),(268,320,.1)]:
        layer=rng.normal(size=(h,w)).astype('f')
        cloud+=weight*np.asarray(Image.fromarray(layer).resize((a.w,a.h),Image.Resampling.BICUBIC))
    glaze(a.rgb,WHITE,fade(-.42,1.66,cloud)*.74*glow((y-.42)/.139))
    # Three layers of hills, followed by water with a small reflected caustic.
    # The 208 x 102 board runs from z612 to 714. The first ridge takes
    # off at the top of the return stripe on both jambs (z672). The low
    # ridge follows the bevel at z640. Ease them into the hills inland.
    margin=np.minimum(u,1.-u)
    shore=fade(.0,.32,margin)
    for i,phase in enumerate([.35,1.2,2.4]):
        height=.582+.061*i+.073*np.sin(u*6.-phase)+.076*np.sin(2.6*u+.43*i)
        border_height=(714.-(672.,658.,640.)[i])/102.
        height=border_height+shore*(height-border_height)
        t=y-height
        tone=.17+.47*np.sin(u*7.+phase)+.47*glow((t-.008)/.086)
        tone+=(cloud*.037+rng.normal(0,.026,t.shape)).astype('f')
        green=ramp(tone,[(-.52,(19,145,66)),(.07,(74,177,6)),(.53,(140,206,6)),(1.13,(231,250,57))])
        glaze(green,(205,245,197),(.32,.08,0)[i])
        glaze(green,[(108,178,5),(96,164,1),(102,169,3)][i],.91*(1.-fade(0.,.20,margin)))
        glaze(a.rgb,green,fade(-.004,.003,t))
        glaze(a.rgb,WHITE,(.49 if i!=1 else .27)*glow(t/.0045))
    # Broad ripples mirrored about the lower edge of the globe.
    xx,yy=x-1.10,y-.833
    radius=np.sqrt((xx*1.24)**2+(yy*6.7)**2)
    inside=glow(radius/1.1)*fade(.708,.87,y)
    glaze(a.rgb,(127,235,246),inside*1.32*fade(.01,.22,margin))
    a.mist(1.10,.839,.30,.043,(3,86,111),.87)
    for k in (.207,.372,.61,.931):
        f=glow((radius-k)/.012)
        glaze(a.rgb,WHITE,.82*f*fade(.69,.81,y)*fade(1.05,.74,abs(xx)))
    a.arc((-.13,.59),(2.18,.38),.323,.003,.55)
    a.orb(1.10,.488,.351,'world')
    a.arc((.60,.695),(1.60,.289),-.127,.0034,.93)
    a.arc((.61,.71),(1.60,.326),-.129,.0012,.82)
    a.orb(.501,.471,.091,'dew',.7)
    a.orb(1.551,.226,.052,'dew',.82)
    a.leaf((1.397,.873),(1.733,.570),.102)
    a.leaf((1.42,.870),(1.84,.814),.071,-.06)
    a.orb(1.467,.808,.059,'dew')
    a.orb(.765,.836,.088,'dew')
    a.sparkle(.85,.244,.118)
    a.sparkle(1.4,.638,.059)
    a.gloss(.38)
    return a.finish(2048,1024,plate='wall')
