"""Bamboo Glass artwork for the Process F12 console inserts.

The art is drawn in the physical aspect ratio of each face. Source stretches
the resulting power-of-two texture back onto the glass. All colour and depth
are baked into the existing materials, including the shading at the bezel.
"""
from math import cos, sin, sqrt, radians, pi
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

# Heights of the green course and the recessed joint in the wall beside IT.
RIM = (714. - 672.) / 102.
SEAM = (714. - 640.) / 102.
WALL_POWER = '[1.035 1.035 1.035]'
DESK_POWER = '[1 1 1]'


def smooth(x):
    p = np.clip(x, 0, 1)
    return p * p * (3 - 2 * p)


def rgb(c):
    return np.asarray(c, dtype='float32')


def mix(a, b, t):
    return rgb(a) + (rgb(b) - rgb(a)) * rgb(t)[..., None]


def ramp(a, b, t):
    return mix(a, b, np.clip(t, 0, 1))


def curve(a, b, c, d, steps=80):
    return [tuple((1-t)**3*u + 3*t*(1-t)**2*v + 3*t*t*(1-t)*w + t**3*z
                  for u,v,w,z in zip(a,b,c,d)) for t in np.linspace(0, 1, steps)]


class Panel:
    """Normalised layout on a glass face, with pen widths in units of its height."""

    def __init__(self, w, h, aspect, index=0):
        self.w, self.h, self.a, self.index = w, h, aspect, index
        self.ss = max(2, min(6, 1536 // h))
        self.ww, self.hh = w*self.ss, h*self.ss
        self.x = (np.arange(w,dtype=np.float32)[None,:] + .5)/w
        self.y = (np.arange(h,dtype=np.float32)[:,None] + .5)/h
        self.d = np.minimum(np.minimum(self.x, 1-self.x)*aspect, np.minimum(self.y, 1-self.y))
        self.field((205,209,198), (231,232,224))
        self.reset()

    def reset(self):
        self.mask = Image.new('L', (self.ww, self.hh))
        self.draw = ImageDraw.Draw(self.mask)

    def points(self, pts):
        return [(round(x*self.ww), round(y*self.hh)) for x,y in pts]

    def path(self, pts, width=.004, ink=1.):
        self.draw.line(self.points(pts), fill=round(ink*255),
                       width=max(1, round(width*self.hh)), joint='curve')

    def poly(self, pts, ink=1.):
        self.draw.polygon(self.points(pts), fill=round(ink*255))

    def dot(self, x, y, radius):
        rx = radius/self.a
        self.draw.ellipse(self.points(((x-rx, y-radius), (x+rx, y+radius))), fill=255)

    def stamp(self, colour, opacity=1., blur=0.):
        layer = self.mask.resize((self.w,self.h), Image.Resampling.LANCZOS)
        mask = np.array(layer,np.float32) * (opacity/255.)
        if blur:
            mask = gaussian_filter(mask, (blur*self.h, blur*self.w/self.a))
        self.paint(colour, mask)
        self.reset()

    def paint(self, colour, alpha):
        self.c = mix(self.c, colour, alpha)

    def at(self, x, y, rx, ry):
        return np.exp(-((self.x-x)/rx)**2 - ((self.y-y)/ry)**2)

    def field(self, top, bottom):
        self.c = np.broadcast_to(ramp(top,bottom,self.y), (self.h,self.w,3)).copy()

    def finish(self):
        x,y,d = self.x, self.y, self.d
        large = self.h >= 1024
        self.c *= 1 - (.128*np.exp(-d/(.017 if large else .03)) + .029*np.exp(-d/.11))[...,None]
        self.paint((249,249,245), (.05 if large else .07)*self.at(.23,-.08,.46,.39))
        ridge = (d - (.009 if large else .024))/(.0018 if large else .005)
        self.paint((248,248,241), .15*np.exp(-ridge**2))
        if large:
            self.paint((247,247,241), .026*smooth((.165-x-y*.285)/.035))
        else:
            self.paint((248,248,245), .041*smooth((.38-y-.14*x)/.05))
        # One low-amplitude dither shared by all three channels.
        rng = np.random.default_rng(1160+self.index)
        self.c += rng.uniform(-.68,.68,(self.h,self.w,1)).astype('float32')
        if not np.isfinite(self.c).all():
            raise ValueError('Non-finite glass colour')
        return np.uint8(np.clip(self.c+.5, 0, 255))


def shoot(p,bx,by,height,tilt,side,scale,colour,opacity=1,leaves=True,blur=0.):
    """Single bent culm with raised joints and lanceolate leaves shown in profile."""
    def q(u,v):
        return bx+(side*u+v*tilt+.026*v*(v-1))*height/p.a,by-v*height
    for i in range(5):
        thick=scale*height*(.024-.0028*i)
        t0=.238*i
        p.path([q(0,t0),q(0,t0+.232)],thick)
        p.path([q(0,t0+.223),q(0,t0+.233)],thick*1.35)
    p.stamp(colour,opacity,blur)
    for i in range(5):
        t0=.238*i
        p.path([q(.005,t0+.012),q(.002,t0+.205)],scale*height*.002)
    p.stamp((244,245,226),.38*opacity,blur)
    if not leaves:return
    def leaf(u,v,length,angle,width,bow,ink):
        dx=cos(radians(angle))*length;dy=sin(radians(angle))*length
        nx=-dy;ny=dx
        def pos(t,z):return q(u+t*dx+z*nx,v+t*dy+z*ny)
        a=curve(pos(0,0),pos(.24,bow*.7+width),pos(.56,bow+width*.62),pos(1,0),34)
        b=curve(pos(1,0),pos(.59,bow-width*.5),pos(.33,bow*.62-width),pos(0,0),34)
        # Always seat the leaf stalk on its nearest branch, even where an
        # inclined culm changes the curve by a few pixels.
        base = pos(0,0)
        anchor = min(branches, key=lambda pt: ((pt[0]-base[0])*p.a)**2+(pt[1]-base[1])**2)
        p.path([anchor,base],.004*height,ink)
        p.poly(a+b,ink)
        mid=curve(pos(0,0),pos(.24,bow*.7),pos(.53,bow),pos(1,0),34)
        p.poly(a+mid[::-1],ink*.68)
    branches = []
    def sprig(points):
        b = curve(*[q(*c) for c in points])
        branches.extend(b)
        p.path(b,.005*height)
    sprig([(0,.47),(.119,.58),(.288,.75),(.623,.648)])
    sprig([(.179,.601),(.223,.649),(.245,.701),(.289,.761)])
    sprig([(.352,.673),(.396,.653),(.441,.591),(.465,.534)])
    sprig([(0,.71),(-.079,.795),(-.182,.831),(-.326,.755)])
    sprig([(0,.233),(-.148,.357),(-.229,.394),(-.475,.341)])
    for coords in [
       (.257,.719,.229,70,.078,-.116,.96),(.265,.731,.218,38,.079,.094,.92),
       (.278,.749,.207,8,.073,.105,.76),(.496,.677,.23,24,.08,.102,.91),
       (.551,.665,.298,-8,.061,.118,.98),(.573,.663,.269,-37,.075,.19,.91),
       (.603,.652,.237,-57,.086,.14,.95),(.458,.552,.292,-47,.081,.086,.91),
       (.444,.567,.251,-77,.068,.103,.98),(.429,.595,.209,-103,.082,-.081,.77),
       (.201,.626,.223,-60,.082,.084,.79),(.199,.626,.198,-92,.073,.154,.88),
       (-.185,.795,.198,137,.09,-.118,.83),(-.257,.784,.231,173,.083,-.103,.98),
       (-.256,.786,.209,-144,.087,-.106,.84),(-.262,.78,.235,-111,.076,-.131,.98),
       (-.123,.322,.265,111,.077,-.097,.84),(-.209,.361,.255,148,.066,-.078,.89),
       (-.207,.363,.217,-135,.084,-.12,.93),(-.204,.364,.236,-102,.07,-.04,.97),
       (-.37,.359,.295,179,.083,-.103,.82),(-.432,.349,.256,-148,.09,-.156,.92)]:
        leaf(*coords)
    p.stamp(colour,opacity,blur)


def it_glass():
    """The IT wall, including the bevel through the stripe at both ends."""
    p = Panel(2048,1024,208/102)
    x,y = p.x,p.y
    p.field((209,213,204), (227,229,219))
    p.c += (11*p.at(.56,.33,.32,.6) + (.44-x)*15)[...,None]

    # Let the stripe run straight under each frame first, then ease into
    # the curved lower edge of the frosted pane. The joint fades under it.
    edge = np.minimum(x,1-x)
    wing = smooth((edge-.022)/.34)
    u = np.clip((x-.022)/.956, 0, 1)
    h = RIM + (.38+.046*np.sin(2*pi*u))*np.maximum(0.,np.sin(pi*u))**1.39
    green = ramp((160,212,37),(145,191,34),smooth((y-RIM)/.62)) - x[...,None]*rgb((19,22,6))
    p.paint(green, smooth((y-h)/(.003+.061*wing))*(1-.55*wing))
    p.paint((248,249,230), .52*np.exp(-((y-h+.003)/(.003+.029*wing))**2))
    p.paint((245,246,225), .45*np.exp(-((y-h-.016*wing-.002)/.0027)**2)*wing)
    for z,colour,opacity,width in [(SEAM-.003,(73,94,29),.56,.005),
                                   (SEAM+.00075,(241,243,216),.66,.003)]:
        p.paint(colour, opacity*np.exp(-((y-z)/width)**2)*(1-wing))

    # Two depth planes on the back of the glass, then the foreground spray.
    shoot(p,.72,1.08,1.06,.094,-1,.91,(129,161,67),.23,blur=.005)
    shoot(p,.876,1.04,1.38,-.049,-1,1.03,(148,172,80),.18,False,.005)
    shoot(p,.169,1.04,1.23,.094,1,1.08,(131,156,56),.20,False,.003)
    shoot(p,.093,1.09,1.09,-.063,1,1.08,(128,149,50),.45,blur=.0025)
    shoot(p,.248,1.061,1.071,.144,1,1.08,(108,143,32),.86)
    return p.finish()


def desk(name):
    """Individual crops for the opposing consoles, centre desk, boiler and lockers."""
    # Width, height, physical aspect, stem root, base line, height and tilt.
    w,h,a,u,v,scale,tilt = {
        'pc_scope_0':(1024,512,2.,.249,1.12,1.16,.19),
        'pc_scope_2':(1024,512,2.,.796,1.055,1.34,-.16),
        'psd_meter':(1024,512,32.04/16.04,.398,1.17,1.32,-.098),
        'pc_water':(512,256,1.735,.735,1.13,1.14,-.146),
        'psx_standby':(512,128,4.,.285,1.13,1.36,.123),
    }[name]
    p = Panel(w,h,a)
    x,y = p.x,p.y
    side = 1 if u<.5 else -1
    wing = smooth(np.minimum(x,1-x)/.37)
    curve_y = .46+.361*np.sin(pi*x)**.92+.072*side*np.sin(2*pi*x)
    p.paint(ramp((162,207,42),(134,172,25),y), smooth((y-curve_y)/(.018+.072*wing))*(1-.44*wing))
    p.paint((246,247,233), .73*np.exp(-((y-curve_y+.008)/(.016+.026*wing))**2))
    shoot(p,u+side*.20,1.09,1.22,-.15*side,-side,1.13,(119,151,35),.30,blur=.006)
    shoot(p,u,v,scale,tilt,side,1.5,(106,138,33),.94)
    return p.finish()


def observation():
    """Four atlas strips read left to right, like a continuous band of opaque glass."""
    def strip(i):
        p = Panel(1024,256,73.36/22.56,i)
        # Each workstation is separated by a narrow bezel and a small gap.
        x,y = (i+.04+.92*p.x)/4,p.y
        lip = .646+.073*np.sin(2*pi*x-.78)+.091*np.sin(4*pi*x-.35)
        p.paint(ramp((169,199,76),(130,166,35),y), .86*smooth((y-lip+.01)/.112))
        p.paint((248,249,233), .71*np.exp(-((y-lip)/.038)**2))
        u,v,scale,tilt,side = [(.264,1.17,1.28,.19,1),(.746,1.15,1.49,-.13,-1),
                               (.435,1.09,1.14,-.121,1),(.618,1.19,1.34,.075,-1)][i]
        shoot(p,u+.241*side,1.04,1.13,-.17*side,-side,1.16,(135,160,52),.31,blur=.01)
        shoot(p,u,v,scale,tilt,side,1.43,(113,143,40),.88)
        return p.finish()
    return np.concatenate([strip(i) for i in range(4)])


def fluid_level():
    """Keep the boiler gauge functional in appearance, with its own curved meniscus."""
    p = Panel(256,256,1.)
    x,y = p.x,p.y
    p.field((148,159,133),(202,207,190))
    level = .48+.032*np.sin(x*5+.4)
    p.paint(ramp((167,198,62),(107,135,27),2*y-1),smooth((y-level)/.018))
    p.paint((231,236,206),.8*np.exp(-((y-level)/.019)**2))
    for j in range(5):
        p.path([(.44,.26+j*.12),(.56 if j%2==0 else .507,.26+j*.12)],.018)
    p.stamp((233,236,218),.74)
    rim = np.hypot(x-.5,y-.5)
    p.paint((77,87,63),.65*smooth((.021-np.abs(rim-.435))/.01))
    return p.finish()
