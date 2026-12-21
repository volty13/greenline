"""Forward spawn supply room, measured from the inner sill of the IT sash.

The cabinets are built into the back wall. A frosted roof well throws a
diagonal band of sunlight across the worktop and the pale ceramic return.
"""
import numpy as np
from passvista.interior import Room,rect,Z,PEARL,LAMP,SLATE,WHITE

LEFT,RIGHT,BACK,TOP,FLOOR=-105.,105.,126.,132.,-19.
ASH=(198,161,119)
EDGING=(223,189,145)
SAGE=(134,159,147)
LINEN=(230,222,199)
CLOUD=(204,217,212)
SUN=(-.62,-.54,.87)


def grain(g,p):
    x,y,z=np.moveaxis(p,-1,0)
    # Quarter sawn timber with a slight warp where the saw crossed a knot.
    u=(x+.7*y)*.14
    v=z+.26*np.sin(.8*u+.3*z)+.115*np.sin(2.1*u+.42*z)
    d=.025*np.sin(5.23*v+.35*u)+.021*np.sin(2.72*v-.13*u)+.012*np.cos(8.42*v)
    return (.86*g+.14)*(1.+d[...,None])


def upright(g,p):
    return grain(g,p[...,[2,1,0]])


def tiles(g,p):
    x,y,z=np.moveaxis(p,-1,0)
    d=np.minimum(abs((x+15.)%48.-24.),abs((z+35.)%48.-24.))
    return g*(1.-.142*np.exp(-(d/.42)**2))[...,None]


def shell(r):
    # Plain plaster returns. The only bright opening is overhead.
    r.quad(rect((LEFT,BACK,FLOOR),(RIGHT,BACK,FLOOR),(RIGHT,BACK,TOP),(LEFT,BACK,TOP)),
           (222,226,217),(0,-1,0),pitch=1.85,detail=tiles)
    for x,n in ((LEFT,1),(RIGHT,-1)):
        r.quad(rect((x,6,FLOOR),(x,BACK,FLOOR),(x,BACK,TOP),(x,6,TOP)),
               (205,216,215),(n,0,0),pitch=1.25)
        # A painted band wraps from the plaster around to the end of the run.
        u=x+.19*n
        r.quad(rect((u,6,92),(u,BACK,92),(u,BACK,113),(u,6,113)),
               (159,193,43),(n,0,0),emit=.15)
    r.quad(rect((LEFT,BACK-.18,92),(RIGHT,BACK-.18,92),
                (RIGHT,BACK-.18,113),(LEFT,BACK-.18,113)),
           (159,193,43),(0,-1,0),emit=.15)
    r.quad(rect((LEFT,6,FLOOR),(RIGHT,6,FLOOR),(RIGHT,BACK,FLOOR),(LEFT,BACK,FLOOR)),
           PEARL,Z,pitch=.89)
    for a,b,lo,hi in ((LEFT,-53.2,FLOOR,TOP),(53.2,RIGHT,FLOOR,TOP),
                      (-53.2,53.2,FLOOR,2.7),(-53.2,53.2,101.3,TOP)):
        r.quad(rect((a,6.1,lo),(b,6.1,lo),(b,6.1,hi),(a,6.1,hi)),PEARL,(0,1,0))
    def deck(x1,x2,y1,y2):
        r.quad(rect((x1,y1,TOP),(x2,y1,TOP),(x2,y2,TOP),(x1,y2,TOP)),
               (223,230,224),-Z,pitch=.85,emit=.1)
    a,b,c,d=-84.,18.,15.,89.
    deck(LEFT,RIGHT,6,c)
    deck(LEFT,RIGHT,d,BACK)
    deck(LEFT,a,c,d)
    deck(b,RIGHT,c,d)
    # A deep splayed reveal, a single white mullion, then opal glazing.
    r.box((a,c,TOP),(a+3,d,TOP+8),WHITE)
    r.box((b-3,c,TOP),(b,d,TOP+8),WHITE)
    r.box((a,c,TOP),(b,c+3,TOP+8),WHITE)
    r.box((a,d-3,TOP),(b,d,TOP+8),WHITE)
    r.box((-37,c+3,TOP+.3),(-33,d-3,TOP+8),PEARL)
    r.quad(rect((a,c,TOP+8),(b,c,TOP+8),(b,d,TOP+8),(a,d,TOP+8)),
           (245,250,247),-Z,pitch=.5,shadow=False,emit=1.)
    r.cool.append([-33.,54.,TOP-1.,42.,0.,0.,.66,124.])
    r.cool.append([23.,18.,89.,28.,0.,0.,.36,134.])
    r.warm.append([61.,91.,66.,24.,0.,0.,.14,78.])


def casework(r):
    # The base units share a continuous recessed toe kick. The overhanging
    # ash edge catches the light, with a shadow gap above each drawer.
    r.box((LEFT+1,96,FLOOR),(RIGHT-1,BACK-1,18),SLATE,pitch=.42)
    for x1,x2 in ((-104.,-66.),(-66.,-16.),(-16.,22.),(22.,60.),(60.,104.)):
        for b,t in ((FLOOR+4,7.8),(8.5,17.1)):
            r.box((x1+.31,91,b),(x2-.31,96,t),CLOUD,pitch=.9)
            ctr=(x1+x2)/2.
            r.box((ctr-6.2,90.68,t-2.8),(ctr+6.2,91.1,t-1.6),(93,114,109))
    r.box((LEFT,89.3,18),(RIGHT,BACK,21.),EDGING,pitch=1.74,detail=grain)
    # Tall closed bays on the left and a pair of open shelves in shadow.
    r.box((LEFT,90.,21.),(-67.,125.5,TOP),ASH,detail=upright,pitch=2.1)
    r.box((-73.,89.4,43.),(-71.6,90.,64.),(91,75,60))
    r.box((-67.,121.,21.),(-13.,125.5,TOP),(148,122,91),detail=grain)
    for x in (-67.,-15.):
        r.box((x,91.,21.),(x+2.,124.,TOP),ASH,detail=upright,pitch=1.45)
    for z in (44.,68.,92.):
        r.box((-65.,91.,z),(-15.,122.,z+1.85),EDGING,detail=grain,pitch=1.45)
    r.box((-65.,90.95,94.),(-15.,123.,TOP-.3),ASH,detail=upright,pitch=1.7)
    r.box((-47.,90.56,97.),(-33.,91.,98.45),(112,87,64))
    # The right-hand stock cupboard is set back behind the worktop.
    r.box((78.,98.,21.),(RIGHT,125.5,TOP),ASH,detail=upright,pitch=1.52)
    r.box((82.,97.4,45.),(83.4,98.,66.),(92,75,60))


def bin_on_shelf(r,x,y,z,width,height,finish):
    a,b=x-.5*width,x+.5*width
    r.box((a,y,z),(b,y+18.,z+height-1.6),finish)
    r.box((a-.18,y-.17,z+height-1.6),(b+.18,y+18.2,z+height-1.22),(129,147,145))
    r.box((a-.37,y-.38,z+height-1.22),(b+.37,y+18.4,z+height),LINEN)
    r.box((x-3.85,y-.27,z+height-6.8),(x+3.85,y+.16,z+height-4.),(76,92,86))
    r.box((x-3.12,y-.32,z+height-6.3),(x+3.12,y-.25,z+height-4.45),(115,138,130))


def stock(r):
    bin_on_shelf(r,-52.5,96.,21.,19.,16.,SAGE)
    bin_on_shelf(r,-30.5,96.4,21.,20.,16.,CLOUD)
    bin_on_shelf(r,-47.,97.,69.85,29.,14.,LINEN)
    # A shallow tray holds flat seed packets with two folded canvas covers
    # underneath. Two tall folios just catch a little light at the spine.
    for i,cloth in enumerate(((121,139,134),(172,178,155),(216,207,179))):
        x=-47.+(i%2)*.94
        z=45.85+3.45*i
        r.box((x-13.,96.,z),(x+13.,114.,z+3.45),cloth)
        r.rod((x-13.,96.,z+1.725),(x+13.,96.,z+1.725),1.72,cloth,steps=10)
    r.box((-60.,96.,56.2),(-34.,114.,58.45),(181,146,101),detail=grain)
    r.box((-58.,96.5,58.45),(-37.,113.,59.8),LINEN)
    for i,color in enumerate(((73,108,99),(186,161,120))):
        x=-29.+i*5.2
        y=96.-i*1.35
        r.box((x,y,45.85),(x+4.85,y+17.,64.-i),color)
        r.box((x+.85,y-.07,57.65-i),(x+4.05,y+.15,61.55-i),LINEN)
        r.box((x+1.72,y-.1,49.),(x+3.1,y+.04,50.4),SLATE)
    # A small offset stack of sample folders on the near end of the counter.
    for i,(angle,color) in enumerate(((-4.,SAGE),(0.,LINEN),(5.,(189,131,75)))):
        r.pose((54.+i,104.,21.+i*2.22),angle)
        r.box((-10,-7.8,0.),(10,8,2.22),color)
        r.box((-9.4,-7.88,.5),(9.4,-7.75,1.98),(222,219,198))
    r.pose()

def houseplant(r):
    # A single broad-leaf plant to the right of the mullion. The leaf blades
    # are folded over their midribs and shadow the actual wall and counter.
    base=np.array([21.,104.,21.])
    r.rod(base,base+17*Z,8.35,(214,204,179),top=10.4,steps=24)
    r.rod(base+16.3*Z,base+18.*Z,10.8,(229,218,191),steps=24)
    r.rod(base+18.02*Z,base+18.12*Z,9.42,(79,59,39),steps=20)
    rng=np.random.default_rng(42)
    for i in range(13):
        theta=2.4*i+.71
        f=np.array([np.cos(theta),np.sin(theta),0.])
        cross=np.cross(Z,f)
        reach=8.+i*.93
        height=34.-1.82*i+rng.uniform(-2.2,3.)
        a=base+17.9*Z+f*rng.uniform(1.,5.)
        b=base+f*(.57*reach)+(18.+height*.64)*Z
        r.rod(a,b,.38,(68,111,52),top=.28,steps=6)
        start=b
        tilt=height*.55
        length=reach*(1.105 if i%3==0 else .87)
        width=rng.uniform(2.4,5.35)
        shade=rng.uniform(.78,1.08)
        def leaf(s,side):
            mid=start+f*length*s+Z*(tilt*s+.60*length*np.sin(np.pi*s)-length*.49*s*s)
            spread=.025+width*np.sin(s*np.pi)**.78*(1.-s*.37)
            return mid+(side*cross+.21*Z*abs(side))*spread
        for sign,tint in ((-1,(68,122,44)),(1,(87,143,58))):
            for j in range(5):
                s,t=j/5.,(j+1)/5.
                p=rect(leaf(s,0),leaf(t,0),leaf(t,sign),leaf(s,sign))
                n=np.cross(p[0,1]-p[0,0],p[1,1]-p[0,0])
                n=n/np.linalg.norm(n)*sign
                if n[1]>.10:n=-n
                r.quad(p,np.array(tint)*shade*(1.+j*.07),n,pitch=.65,emit=.27)


def receiving(m):
    r=Room(m,'pv_stock')
    shell(r)
    casework(r)
    stock(r)
    houseplant(r)
    r.finish(sun=SUN)
