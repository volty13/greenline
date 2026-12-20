"""Recesses, glazing and backlit planting in aperture-relative coordinates."""
from math import cos,sin,pi
import random

import numpy as np
from PIL import Image,ImageDraw,ImageFilter

from textiles import uv,sm,mix,color,gauss,fbm,sat,write_model_texture
from passglass.build import panel


def paint(key,rgb,gain='[1.10 1.10 1.08]'):
    write_model_texture('pi_'+key,rgb,clamp=True,plus={'$color2':gain})


def common():
    # Independent material paths for these smaller rooms. Directional
    # blade and culm colours use the same eight rows as the last-point grove.
    u,v=uv(128,512)
    k=np.minimum((v*8).astype(int),7)
    t=(v*8)%1.
    grain=fbm(u,v,38,12,layers=4,seed=51)
    blade=np.array([(20,38,4),(30,55,2),(39,81,3),(58,107,3),
                    (97,135,2),(132,181,4),(173,213,3),(207,235,6)])[k]
    light=.78+.20*gauss((t-.52)/.36)+.18*sm(.47,.53,u)+.04*grain
    light+=.13*gauss((u-.97)/.045)+.07*gauss((u-.044)/.029)
    blade=blade*light[...,None]
    blade+=np.array([63.,65.,13.])*(gauss((u-.5)/.027)+.62*gauss((t-.12)/.12))[...,None]
    paint('reed',blade,'[1.16 1.22 1.03]')
    stalk=np.array([(32,55,4),(45,73,4),(58,94,5),(81,123,6),
                    (107,147,4),(140,176,3),(168,201,3),(195,231,5)])[k]
    light=.55+.47*gauss((u-.38)/.18)+.21*gauss((u-.24)/.04)+.049*grain
    light*=1.-.33*gauss((t-.84)/.022)-.19*gauss((t-.1)/.13)
    glint=.61*gauss((u-.441)/.028)+gauss((t-.885)/.022)
    glint+=.4*gauss((u-.26)/.014)+.39*gauss((u-.543)/.05)
    stalk=stalk*light[...,None]+[98.,96.,38.]*glint[...,None]
    paint('culm',stalk,'[1.14 1.18 1.03]')
    u,v=uv(128,128)
    graphite=color(u,[(0.,[28,35,19]),(.08,[54,60,24]),(.15,[89,96,59]),
        (.23,[44,47,38]),(.29,[58,61,55]),(.41,[74,76,69]),(.7,[66,68,61]),
        (.75,[124,126,108]),(.78,[202,202,176]),(.875,[91,94,52]),(1.,[39,44,28])])
    shine=.13*gauss((v-.14)/.21)+.16*gauss((v-.73)/.15)+.09*gauss((v-.59)/.013)
    edge=.22*gauss(np.minimum(v,1.-v)/.025)
    paint('extrusion',graphite*(1.-edge+shine)[...,None])
    tint=u[...,None]*np.ones(3)*255+(v[...,None]-.5)*[2.,3.,-64.]
    paint('porcelain',tint)


def fittings(m,gl,w,h,high):
    panes=6 if high else 4
    pitch=w/panes
    # The outer 3 units overlap the rectangular alpha edge. Rolled fillets
    # on the mullions and recessed seals match last's dark anodised profiles.
    def rail(center,start,end,vertical,width,front,back):
        x=np.array([-1.,-1.,-.82,-.67,.67,.82,1.,1.])*width*.5+center
        y=np.array([back,front+.51,front+.11,front,front,front+.11,front+.51,back])
        knots=[.001,.145,.225,.309,.691,.767,.855,.999]
        pts=np.array([np.stack([x,y,np.full_like(x,q)],-1) for q in (start,end)])
        if not vertical:
            pts=pts[...,[2,1,0]]
        m.grid('pi_extrusion',pts,np.stack(np.meshgrid(knots,[.998,.002]),-1))
        panel(m,'pi_extrusion',pts[:,[0,-1]],(.012,.036))
        if vertical:
            return
        for line in pts:
            cap=np.stack((line[:4],line[4:][::-1]))
            m.grid('pi_extrusion',cap,np.stack(np.meshgrid([.06,.14,.26,.45],[.25,.68]),-1))
    for z in (0.,h):
        rail(z,-3.,w+3.,False,6.,-1.6,4.4)
    for i in range(panes+1):
        edge=i in (0,panes)
        rail(i*pitch,2.88,h-2.88,True,6. if edge else (2.55 if high else 3.42),
             -1.57 if edge else -1.22,4.4 if edge else 3.8)
    key='pi_upper' if high else 'pi_lower'
    x,y=uv(1024,128) if high else uv(512,512)
    s=x*panes
    seam=(s+.5)%1.-.5
    # The strongest reflected sky is confined to the upper right-hand
    # corner, keeping a clear view of the dark canopy and reflected ledge.
    slope=x+.38*y*h/w
    optic=sm(.3,.96,x)*sm(.91,.03,y)
    facet=sm(.70,.717,slope)*sm(.86,.834,slope)
    etch=gauss((seam-.048)/.009)
    lip=gauss(seam/.072)+gauss(np.minimum(y,1.-y)*h/6.)
    line=gauss((y-.042*x-.11)/(.53/h))
    tint=mix((153,208,64),(251,255,219),sat(.21+.55*optic+facet+etch+line))
    alpha=(26. if high else 16.)+2.9*np.sin(np.floor(s)*4.1)+lip*23.+35.*etch
    alpha+=18.*line+optic*(31.*facet+6.+29.*gauss((slope-.862)/.0027))
    write_model_texture(key,np.dstack([tint,alpha]),clamp=True,
                        plus={'$translucent':1,'$envmap':'greenline/gl_atrium',
                              '$envmaptint':'[.137 .157 .113]'})
    panel(gl,key,[[(x,1.3,z) for x in (0.,w)] for z in (0.,h)])


def ceramic(m,a,b,shade):
    pts=np.array([[x,y,z] for z in (a[2],b[2]) for y in (a[1],b[1]) for x in (a[0],b[0])])
    for face,gain in (([0,1,4,5],1.),([2,0,6,4],.87),([1,3,5,7],1.07),
                      ([3,2,7,6],.84),([2,3,0,1],.62),([4,5,6,7],1.22)):
        u=shade*gain/255.
        panel(m,'pi_porcelain',pts[face].reshape(2,2,3),(u*.967,u),(.78,.32))


class Canopy:
    def __init__(self,m,w,h,depth,high):
        self.m=m
        self.w=w
        self.h=h
        self.depth=depth
        self.high=high
        self.r=random.Random(2749 if high else 4966)
        self.shapes=[]
        self.roots=[]

    def part(self,key,points,tone,s,t,profile=False):
        p=np.asarray(points)
        guard=np.array([self.w-1.,self.depth-1.,self.h+(84. if self.high else 50.)])
        assert np.all(p>=[1.,5.,-30.]) and np.all(p<=guard),(p.min((0,1)),p.max((0,1)))
        if profile:
            self.shapes.append(np.concatenate([p[:,0],p[::-1,p.shape[1]//2]]))
        else:
            self.shapes.append(np.concatenate([p[:,0],p[::-1,-1]]))
        uv=np.stack(np.meshgrid(s,(tone+np.asarray(t))/8.),-1)
        self.m.grid('pi_'+key,p,uv,loop=profile)

    def shoot(self,p,side,scale,tone,fan,rake=0.):
        r=self.r
        span=np.array([r.uniform(11,23)*side,r.uniform(-10,10),
                       r.uniform(3.,11.) if fan else r.uniform(-5.,9.)])*scale
        span[2]+=rake*scale
        bow=r.uniform(2.8,5.6)*scale
        z=np.array([0.,0.,1.])
        t=np.linspace(0,1,5)
        def branch(t):
            return p+span*t+4*t*(1.-t)*bow*z
        twig=np.array([[branch(a)+z*s*(.42-.35*a)*scale for s in (-1,1)] for a in t])
        self.part('culm',twig,max(tone-1,0),[.269,.434],.93-.88*t)
        # Alternate pairs, each folded along its midrib. Distant sprays
        # get narrower tips and a different angle to the light.
        n=r.randint(7,10) if fan else r.randint(6,9)
        phase=r.uniform(-.45,.49)+rake*.025
        for j in range(n):
            a=.21+.79*(j/(n-1))**.81
            start=branch(a)
            tilt=phase+(-1)**j*r.uniform(.58,1.24)-.36*a
            if j==n-1:
                tilt=r.uniform(-.29,.19)
            length=r.uniform(11.9,21.5)*scale*(1.-.17*a)
            tangent=np.array([side*cos(tilt),r.uniform(-.64,.62),sin(tilt)-.43])
            cross=np.array([-sin(tilt),r.uniform(-.62,.68),side*cos(tilt)])
            t=np.array([0.,.26,.62,.86,1.]) if length>14. else np.array([0.,.32,.69,1.])
            arc=4*t*(1.-t)
            spine=start+np.outer(t,tangent*length)+np.outer(arc,[side*1.,0.,r.uniform(2.,4.)*scale])
            width=length*r.uniform(.075,.118)*(.036+np.sin(pi*t)**.86)*(1.23-.45*t)
            leaves=spine[:,None,:]+width[:,None,None]*np.array([-cross,[0.,-.48,0.],cross])
            level=tone+r.choice((-2,-1,-1,0,0,1,1,2))
            if a<.25:
                level-=1
            elif a>.89:
                level+=1
            self.part('reed',leaves,min(7,max(0,level)),[.022,.5,.978],.961-.92*t)

    def grow(self,x,y,top,lean,width,n,tone,scale=1.):
        self.roots.append((x,y))
        r=self.r
        base=-20. if self.high else 8.6
        sweep=r.uniform(-3.,3.)
        drift=r.uniform(-4.,4.)
        def node(a):
            return np.array([x+a*lean+sweep*sin(pi*a),y+drift*a,base+a*(top-base)])
        angles=np.linspace(0.,2*pi,8)+2.3
        turn=np.stack([np.cos(angles),np.sin(angles),np.zeros_like(angles)],axis=1)
        t=np.linspace(0.,1.,n+1)
        t[1:-1]+=[r.uniform(-.12,.12)/n for _ in range(n-1)]
        side=r.choice((-1,1))
        for j,(a,b) in enumerate(zip(t,t[1:])):
            ring=np.stack([node(a+(b-a)*q)+turn*(rad*width*(1.-.54*(a+q*(b-a))**2))
                           for q,rad in ((0.,1.),(.097,1.12),(.168,.976),(1.,1.))])
            lit=max(0,min(7,tone+r.choice((-1,0,0,0,1))))
            self.part('culm',ring,lit,np.linspace(.015,.985,len(turn)),[.975,.834,.712,.032],True)
            if b<.50 or (j<n-2 and r.random()<.54):
                continue
            side*=-1
            crown=j==n-1
            # A tall shoot usually bends away from the crown. Vary the
            # pitch and joint of the upper side sprig on adjacent plants.
            i=len(self.roots)
            rake=(9.,-3.,5.,-7.,2.)[i%5] if crown else 0.
            self.shoot(node(b),side,scale,lit,crown,rake)
            if crown:
                reserve=(.87,.63,.94,.81)[i%4]
                start=node(a if i%4==2 else b)
                self.shoot(start,-side,scale*reserve,min(7,tone+1),True,
                           (-8.,7.,-4.,10.,-5.,-12.)[i%6])

    def plant(self):
        if self.high:
            # With an observer on the lower floor the aperture clips the
            # roots. Continue the canopy above the head for the steeper view.
            rows=[(65,49,66,-8,1.56,5,4),(76,36,39,6,1.37,4,3),
                  (89,64,88,14,1.62,6,3),(98,24,46,8,1.55,4,2),
                  (139,41,53,4,1.44,4,4),(218,54,51,-11,1.16,4,4),
                  (242,43,78,-14,1.79,5,2),(260,21,65,6,1.48,5,4),
                  (284,33,45,11,1.43,4,2),(296,54,86,17,1.68,6,4)]
        else:
            rows=[(64,62,107,-13,1.62,5,3),(80,38,146,-11,1.85,7,3),
                  (91,74,164,5,1.84,8,2),(103,46,112,10,1.32,5,4),
                  (113,62,132,5,1.97,6,3),(120,84,180,17,2.12,8,4),
                  (142,37,156,16,1.87,7,3),(159,50,91,9,1.18,4,4),
                  (208,73,76,-9,1.36,4,3),(221,61,111,12,1.79,5,3),
                  (237,41,63,12,1.21,3,4)]
        for row in rows:
            self.grow(*row,scale=.84 if self.high else 1.)
        if not self.high:
            self.terrace()

    def terrace(self):
        ceramic(self.m,(36.,22.,-28.),(265.,98.,8.15),210)
        ceramic(self.m,(34.8,20.8,6.28),(266.2,99.2,9.),236)
        x,y=uv(512,128)
        px=39.+223.*x
        py=95.-70.*y
        near=np.minimum.reduce([np.hypot(px-i,py-j) for i,j in self.roots])
        ao=.47*gauss(near/5.)+.21*gauss(near/11.)
        edge=np.minimum.reduce([(px-39.),262.-px,95.-py,py-25.])
        lift=.55+.14*fbm(x,y,36,10,layers=4,p=.74)+.12*fbm(x,y,128,32,layers=3)
        lift-=ao+.23*gauss(edge/4.7)
        rich=color(lift,[(-.33,[24,39,9]),(.23,[67,93,15]),(.52,[107,142,25]),
                         (.82,[167,188,42]),(1.3,[209,230,63])])
        paint('moss',rich)
        panel(self.m,'pi_moss',[[(u,v,9.12) for u in (39.,262.)] for v in (25.,95.)])


def silhouette(shapes,size,project):
    outline=Image.new('L',size)
    ink=ImageDraw.Draw(outline)
    for polygon in shapes:
        u,v=project(*polygon.T)
        ink.polygon(list(zip(u*size[0],v*size[1])),fill=255)
    def soft(r):
        return np.asarray(outline.filter(ImageFilter.GaussianBlur(radius=r)),dtype='f')/255.
    return .57*soft(3.1)+.43*soft(12.)


def chamber(m,grove,w,h,d,high):
    # Enclose a wider vertical volume behind the 4-unit-deep reveal. Both
    # roofs continue well above the pane for steep views from the low floor.
    floor,roof=(-20.,145.) if high else (-28.,249.)
    cap='fan_' if high else 'well_'
    panel_size=(1024,512) if high else (512,512)
    def surface(tag,points,rgb,boost='[1.13 1.15 1.03]'):
        mat=cap+tag
        paint(mat,rgb,boost)
        panel(m,'pi_'+mat,points)
    def wall(x0,x1,y,z0,z1):
        return [[(x,y,z) for x in (x0,x1)] for z in (z0,z1)]
    # The opaque chamber stays behind the mouth of the opening. The
    # front returns touch the graphite frame on the garden side.
    for z0,z1 in ((floor,2.),(h-2.,roof)):
        panel(m,'pi_porcelain',wall(0.,w,4.4,z0,z1),(.48,.52))
    for x0,x1 in ((0.,2.),(w-2.,w)):
        panel(m,'pi_porcelain',wall(x0,x1,4.4,2.,h-2.),(.49,.53))

    u,v=uv(*panel_size)
    x=w*u
    z=roof-(roof-floor)*v
    # The planting is silhouetted against the skylit glass. Leaves nearest
    # the light diffuser also scatter a broad lower-contrast shadow on it.
    def diffuse(xs,ys,zs):
        return (xs+.39*(d-ys))/w,(roof-zs+.69*(d-ys))/(roof-floor)
    foliage=silhouette(grove.shapes,panel_size,diffuse)
    side=np.minimum(x,w-x)
    edge=np.minimum(roof-z,z-floor)
    ao=.13*gauss(side/13.)+.22*gauss(edge/12.)+.09*gauss((z-floor)/47.)
    slope=x+.49*z
    shade=sm(110.,119.,slope)*sm(126.,118.,slope)
    shade+=sm(283.,292.,slope)*sm(306.,297.,slope)
    shadow=.205*foliage+.15*shade
    if high:
        # A saturated lime reflector behind the clerestory. Two shafts of
        # raking daylight frame a gap between the asymmetric clumps.
        brightness=.74+.25*gauss((slope-165.)/55.)+.26*gauss((slope-335.)/92.)
        brightness-=.19*gauss((z-133.)/24.)+.09*gauss((slope-33.)/35.)
        brightness+=.07*sm(118.,126.,slope)+.034*fbm(u,v,6,3,layers=4)
        rgb=color(brightness-shadow-ao,[(-.06,[85.,114.,4.]),(.35,[136.,183.,6.]),
                  (.68,[184.,223.,7.]),(.92,[213.,247.,12.]),(1.3,[248.,255.,41.])])
        gain='[1.19 1.25 .95]'
        # A slender highlight beneath the ceiling baffle.
        rgb+=gauss((z-roof+4.)/2.1)[...,None]*[47.,36.,20.]
        for joint in (84.,190.,296.):
            rgb*=1.-.134*gauss((x-joint)/.49)[...,None]
    else:
        # A bright batten-free northlight at the top of the ramp bay;
        # white porcelain becomes yellow-green low on the back wall.
        matte=.55+.19*gauss((x-209.)/67.)+.17*gauss((z-132.)/65.)
        matte+=.13*sm(151.,159.,slope)+.022*fbm(u,v,5,4,layers=4)
        matte-=.20*gauss((z-41.)/77.)+.25*sm(76.,68.,slope)
        rgb=color(matte-ao-shadow,[(0.,[89.,116.,21.]),(.33,[143.,179.,29.]),
                  (.56,[183.,214.,47.]),(.8,[216.,239.,88.]),(1.,[234.,251.,135.])])
        warm=mix((197.,216.,183.),(254.,255.,245.),sm(68.,210.,z))
        warm*=1.-(.83*shadow+ao)[...,None]
        rgb=mix(rgb,warm,sm(76.,220.,z)*.89)
        gain='[1.16 1.19 1.09]'
        # A strip of direct light below the louvred top edge. Keep its
        # raking line continuous onto the left-hand return wall.
        intercept=z-.36*x
        key=sm(106.,110.,intercept)*sm(145.,141.,intercept)
        rgb+=key[...,None]*[28.,24.,16.]
        under=gauss((214.-z)/5.)*.17+gauss((200.-z)/1.8)*.047
        rgb*=1.-under[...,None]
        for joint in (76.,152.,228.):
            rgb*=1.-.14*gauss((x-joint)/.56)[...,None]
            rgb+=gauss((x-joint-.92)/.72)[...,None]*[8.,9.,8.]
        # Physical header and three white roof rafters, high above the
        # leaves. Their long shadows continue onto the backing.
        ceramic(m,(0.,d-8.,214.),(w,d-.2,221.),224)
        for center in (76.,152.,228.):
            ceramic(m,(center-1.6,4.41,240.),(center+1.6,d-.27,roof-.05),222)
            ceramic(m,(center-1.6,d-5.8,220.6),(center+1.6,d-.28,240.2),222)
    rgb+=np.random.default_rng(42).normal(0,.74,size=(*u.shape,1))
    surface('back',wall(0.,w,d,floor,roof),rgb,gain)

    u,v=uv(128,256)
    ao=.21*gauss(v/.074)+.23*gauss((v-1.)/.13)+.18*gauss((u-1.)/.11)+.13*gauss(u/.06)
    bounce=sm(.92,.26,v)*sm(-.33,.81,u)*.82+.14
    for j,x0 in enumerate((0.,w)):
        if high:
            rgb=mix((90.,122.,13.),(193.,232.,35.),bounce+(.16 if j else 0.))
        else:
            rgb=mix((166.,183.,150.),(254.,255.,246.),bounce+(.14 if j else 0.))
            y=4.4+u*(d-4.4)
            z=roof-(roof-floor)*v
            intercept=z-.36*x0+.48*(d-y)
            key=sm(106.,110.,intercept)*sm(145.,141.,intercept)
            rgb+=key[...,None]*[34.,31.,20.]
            rgb*=1.-(.10*gauss((y-86.)/.85)+.09*gauss((z-66.)/.91))[...,None]
            rgb*=1.-(.19*gauss((y-d)/4.2)*gauss((z-216.)/4.))[...,None]
        pos=[[(x0,y,z) for y in (4.4,d)] for z in (floor,roof)]
        surface('side'+str(j),pos,rgb*(1.-ao)[...,None])

    u,v=uv(512,128)
    ao=.23*gauss(np.minimum(u,1.-u)/.063)+.25*gauss(np.minimum(v,1.-v)/.1)
    overhead=gauss((u-.56)/.56)*gauss((v-.43)/.56)
    sky=mix((124.,165.,8.),(226.,251.,24.),overhead) if high else (
        mix((172.,186.,162.),(255.,255.,253.),sat(overhead*1.6)))
    pos=[[(x,y,roof) for x in (0.,w)] for y in (4.4,d)]
    surface('roof',pos,sky*(1.-ao)[...,None],'[1.25 1.31 1.12]')
    ground=mix((112.,136.,67.),(204.,218.,174.),overhead)
    x=u*w
    y=d-v*(d-4.4)
    if not high:
        ao+=.48*gauss(np.maximum(abs(x-150.5)-114.5,0.)/10.)*gauss(np.maximum(abs(y-60.)-38.,0.)/9.)
    else:
        for a,b in grove.roots:
            ao+=.35*gauss(np.hypot(x-a,y-b)/6.)
    pos=[[(x,y,floor) for x in (0.,w)] for y in (4.4,d)]
    surface('base',pos,ground*(1.-ao)[...,None])


def room(m,shell,gl,w,h,depth,high):
    fittings(m,gl,w,h,high)
    grove=Canopy(m,w,h,depth,high)
    grove.plant()
    chamber(shell,grove,w,h,depth,high)
