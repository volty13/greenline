"""Layered broadleaf planting on the fenced shelf and high terrace."""
import math
import random

import numpy as np
from scipy import ndimage

from mesh import U,unit,horiz,vertex
from mid.daylight import SUN
from secondground.ground import field_at
from stone import outcrop,piece


# x y, height, spread, seed. The two sides share a silhouette, not baked light.
TREES=[
    (-293,2444,446,83,56),
    (390,2882,414,118,219),
    (482,3196,309,94,384),
    (342,3297,249,84,290),
    (1166,2697,141,54,332),
    (68,3784,377,169,86),
    (282,3760,272,153,82),
    (513,3714,333,158,22),
    (935,3478,274,127,162),
    (1121,3412,393,173,157),
    (1337,3307,263,131,231),
    (1741,3324,376,160,119),
    (1932,3478,291,127,55),
    (2299,3514,195,108,115),
]

# x y z, radii, eastward lean. Divided into sections for visibility from
# the bridge and the two approaches. No new solid props or playable steps.
BENCHES=[
    ((416,3404,1034),[
        (155,3620,1032,208,109,265,-.24),
        (325,3657,1009,231,173,373,.18),
        (570,3620,1088,169,176,308,-.11),
        (685,3569,1020,136,147,225,.09),
        (432,3541,978,132,142,217,-.18),
        (309,3456,828,83,87,193,.15),
        (543,3415,762,129,134,168,.19),
        (462,3482,735,83,109,97,-.11),
        (606,3301,684,42,52,54,.11),
        (612,3452,862,120,115,146,-.13),
        (546,3472,992,93,76,108,.21),
        (215,3504,947,109,91,111,-.22)]),
    ((1018,3294,1136),[
        (794,3497,1089,174,157,273,.11),
        (974,3354,1024,133,144,260,.16),
        (1037,3280,1166,157,123,277,.25),
        (1160,3286,1339,96,113,113,-.23),
        (1248,3207,1093,142,120,238,-.05),
        (1294,3189,1358,79,69,106,.22),
        (774,3435,861,167,134,182,-.22),
        (937,3329,904,165,146,197,-.03),
        (1076,3259,807,120,111,134,.13),
        (1182,3203,901,161,111,188,.08),
        (1204,3165,1072,86,79,109,-.13),
        (1171,3222,1269,111,71,81,.22)]),
    ((1765,3300,1430),[
        (1615,3261,1471,157,129,134,.13),
        (1822,3334,1478,198,154,168,.15),
        (1910,3318,1421,146,132,114,.16),
        (2192,3388,1401,134,126,126,.19)]),
    ((391,2779,690),[
        (348,2839,690,59,46,54,-.22),
        (287,2814,670,36,32,28,-.14),
        (323,2778,665,18,19,17,.03),
        (474,2924,666,25,29,18,.20),
        (412,2960,686,39,22,44,.12)]),
]


def top_of(scene,xy):
    support=scene.heights(xy)
    if not len(support):raise ValueError(('No terrain under tree',xy))
    top=max(support)
    for _,tri,_,playable in scene.rocks:
        if playable:continue
        a,b,c=np.moveaxis(tri,1,0)
        q=xy-a[:,:2]
        b=b-a
        c=c-a
        det=b[:,0]*c[:,1]-b[:,1]*c[:,0]
        inv=1./np.where(abs(det)<1.e-7,np.inf,det)
        u=(q[:,0]*c[:,1]-q[:,1]*c[:,0])*inv
        v=(b[:,0]*q[:,1]-b[:,1]*q[:,0])*inv
        inside=(u>=0.)&(v>=0.)&(u+v<=1.)&(inv!=0.)
        if inside.any():
            top=max(top,np.max((a[:,2]+u*b[:,2]+v*c[:,2])[inside]))
    return top


def canopy_shadow(scene,base,radius,height):
    # A tapered core, leaving light between the tips of the lateral sprays.
    theta=np.arange(8)*math.pi*.25
    loop=np.stack([np.cos(theta),np.sin(theta),np.zeros_like(theta)],1)
    ring=base+loop*radius
    tip=np.tile(base+height*U,(8,1))
    low=np.tile(base-height*U,(8,1))
    for cap in (tip,low):
        scene.shadows.append(np.stack([ring,np.roll(ring,1,axis=0),cap],1))


def tree(scene,sign,index,item):
    x,y,H,R,seed=item
    xy=sign*np.array([x,y],float)
    base=np.array([*xy,top_of(scene,xy)])
    m=piece(scene,'crown_%02d%s'%(index,'e' if sign==1 else 'w'),base)
    rng=random.Random(seed)
    r=rng.uniform
    def direction(a):
        return horiz(a)*sign
    def bark(chain,width,sides):
        m.tube('mf_wood',chain,width,n=sides,s=.065)
    # Fine forks and an asymmetrical silhouette grow from a real root ball.
    tilt=direction(r(0.,2*math.pi))
    tangent=direction(r(0.,2*math.pi))
    levels=[-.102,.06,.22,.35,.47,.59,.78,.9]
    points=[U*H*t+tilt*R*(.17*t+.108*math.sin(5.2*t))
            +tangent*R*.075*math.sin(t*7.9) for t in levels]
    radius=r(.022,.032)*H
    bark(points,radius*np.array([1.98,1.22,.93,.76,.62,.49,.30,.15]),9)
    for j in range(6):
        d=direction(j*math.pi/3.+r(-.3,.24))
        bark([points[1],d*radius*2.35+U*radius*.35,d*radius*4.44-U*H*.097],
             radius*np.array([.78,.44,.17]),5)
    for j in range(9):
        phase=j/8.
        a=j*2.39996+r(-.42,.51)
        d=direction(a)
        origin=points[2+int(3.77*phase)]
        reach=R*(.755-.46*phase)*r(.78,1.15)
        end=d*reach+U*(.56+.35*phase+r(-.048,.05))*H
        joint=origin*.52+end*.48+direction(a+1.57)*R*r(-.18,.18)
        wrist=joint*.34+end*.66-U*.032*H
        thick=radius*(1.-phase*.46)
        bark([origin,joint,wrist,end],thick*np.array([.62,.49,.28,.09]),6)
        for side in (-1,0,1):
            spray=end
            if side:
                spray=end+direction(a+side*1.72)*r(.17,.33)*R+U*H*r(-.045,.055)
                bark([wrist,.41*wrist+.59*spray+U*H*.03,spray],thick*np.array([.28,.13,.048]),4)
            shade=.22+.29*phase+.28*(d@SUN)+r(-.08,.12)
            scene.canopy.append((m,spray,R*r(.45,.71),shade,rng.randrange(1<<24),sign))
    scene.canopy.append((m,points[-1],R*.73,.67,rng.randrange(1<<24),sign))
    canopy_shadow(scene,base+U*.732*H,R*.79,H*.261)
    # Ground cover at the base is deliberately absent in the sight gap
    # beside the little observatory in the middle of the low garden.
    if index not in (0,4):
        for k in range(10):
            a=k*2.39996
            c=direction(a)*r(.1,.45)*R+U*R*r(.06,.32)
            scene.canopy.append((m,c,R*r(.28,.55),r(.15,.43),rng.randrange(1<<24),sign))
        canopy_shadow(scene,base+U*.135*R,R*.48,R*.19)


def plan(scene):
    for sign,label in ((1,'e'),(-1,'w')):
        for i,(center,block) in enumerate(BENCHES):
            m=piece(scene,'bench_'+str(i)+label,np.array(center)*[sign,sign,1])
            outcrop(scene,m,sign,block,3537+i)
            # Trailing foliage grows out of small shaded fissures, wrapping
            # over the ledges. Keep the exposed stone faces easy to read.
            if i==1:
                shrubs=((727,3507,1012,63),(779,3458,1012,96),(838,3395,1034,76),
                        (1158,3154,1189,74),(1208,3122,1176,48))
                rng=random.Random(63214)
                for x,y,z,r in shrubs:
                    root=np.array([sign*x,sign*y,z],float)-m.origin
                    for j in range(10):
                        u=rng.uniform(-.45,.46)
                        v=rng.uniform(-.36,.27)-abs(u)*.18
                        q=root+r*np.array([u*sign,-.21*sign,v])
                        scene.canopy.append((m,q,r*rng.uniform(.39,.68),
                                .19+.51*v+abs(u)*.28,rng.randrange(1<<24),sign))
                    canopy_shadow(scene,m.origin+root,r*.45,r*.23)
        for i,item in enumerate(TREES):
            tree(scene,sign,i,item)


def spray(m,center,width,tone,seed,sign,exposure):
    """Bent sprays, individually shaded. Additional top-facing leaves
    keep the canopy dense when flying over it with a free camera.
    """
    rng=random.Random(seed)
    r=rng.uniform
    for j in range(15):
        a=j*2.39996+r(-.19,.25)
        h=r(-.88,.94)
        direction=horiz(a)*sign
        normal=direction*math.sqrt(1.-h*h)+U*h
        origin=center+normal*[1.,1.,.65]*width*r(.17,.39)
        side=horiz(a+math.pi*.5)*width*r(.36,.57)*sign
        rise=unit(U*r(.5,1.3)+direction*r(-.91,.90))
        if j%5==1:rise=unit(direction+U*.13)
        up=rise*width*r(.24,.41)
        shade=tone+.29*(normal@SUN)+r(-.11,.13)+.18*(exposure-.4)
        grade=int(np.clip(shade*4.,0,3))
        pattern=rng.randrange(4)
        points=np.array([[origin+side*k+up*t+(.17*width*normal if not k else 0.)
                          for k in (-1.,0.,1.)] for t in (1.,-1.)])
        uv=np.stack(np.meshgrid((pattern+np.array([.012,.5,.988]))*.25,
                                (grade+np.array([.012,.988]))*.25),-1)
        m.grid('mf_crown',points,uv)


def fern(m,root,scale,rng,light):
    # A curved rachis with paired lanceolate leaflets in alternating lengths.
    for j in range(7):
        a=j*2.39996+rng.uniform(-.17,.23)
        run=horiz(a)
        sideways=horiz(a+1.57)
        length=rng.uniform(.78,1.25)*scale
        ht=rng.uniform(.46,.93)*length
        def segment(t):
            return root+run*length*t+U*ht*(2.5*t-1.6*t*t)
        t=np.linspace(0,1,6)
        stem=np.array([[segment(v)+sideways*off*(1.2-v)*.01*length for off in (-1,1)] for v in t])
        m.grid('mg_fescue',stem,np.stack(np.meshgrid([.31,.47],t),-1))
        for k in range(6):
            for side in (-1.,1.):
                t=.23+k*.126+side*.014
                p=segment(t)
                edge=side*sideways*length*(.23-.13*t)+run*length*.13
                span=run*length*.056*(1.-.4*t)
                knee=p+edge*.43+U*.059*length
                tip=p+edge+U*length*(.16-.17*t)
                color=np.clip(light+rng.uniform(-.13,.13),.04,.92)
                m.grid('mg_fescue',np.array([[p-span*.12,p+span*.12],[knee-span,knee+span],
                        [tip-span*.022,tip+span*.022]]),
                       np.stack(np.meshgrid([color-.04,color+.07],[.42,.72,.95]),-1))


def low_garden(scene):
    # Low, uneven fronds outside the high traffic areas. Each center is
    # within the enclosed planting strip beyond the non-walkable fence.
    positions=[(327,2709,32),(355,2719,26),(367,2699,21),(477,2808,26),
               (461,2820,41),(468,2874,28),(483,2958,29),(278,2855,34),
               (266,2888,29),(549,2681,19),(1128,2678,29),(1184,2644,30)]
    for sign,label in ((1,'e'),(-1,'w')):
        m=piece(scene,'ferns_'+label,[sign*746.,sign*2740.,664.])
        points=np.array([[sign*x,sign*y,662.] for x,y,_ in positions])
        day=scene.sun(points+U*35.)
        rng=random.Random(938)
        for p,(_,_,height),tone in zip(points,positions,day):
            fern(m,p-m.origin,height,rng,.174+tone*.62)


def raster(tri,lo,span,top=True):
    z=np.full((span,span),-np.inf if top else np.inf,'f')
    local=np.array(tri,float)
    local[:,:,:2]=(local[:,:,:2]-lo)*.5
    ok=((local[:,:,:2].max(1)>=0)&(local[:,:,:2].min(1)<span)).all(1)
    for cell in local[ok]:
        a,b,c=cell
        b,c=b-a,c-a
        det=b[0]*c[1]-c[0]*b[1]
        if abs(det)<.001:continue
        x,y=np.maximum(0,np.floor(cell[:,:2].min(0)).astype(int))
        w,h=np.minimum(span,np.ceil(cell[:,:2].max(0)).astype(int)+1)
        dx=np.arange(x,w)[None,:]-a[0]
        dy=np.arange(y,h)[:,None]-a[1]
        u=(dx*c[1]-dy*c[0])/det
        v=(dy*b[0]-dx*b[1])/det
        inside=(u>=-1.e-5)&(v>=-1.e-5)&(u+v<=1.00001)
        patch=z[y:h,x:w]
        q=a[2]+b[2]*u+c[2]*v
        reduce=np.maximum if top else np.minimum
        patch[inside]=reduce(patch[inside],q[inside])
    return z


def grass(scene,m,rock,sign,idx):
    # Only grow ankle-height tufts at the foot of the five boulders.
    # Keep both Source's tessellations and the field's winding edge clear.
    rng=np.random.default_rng(idx)
    span=230
    lo=m.origin[:2]-span
    ground=raster(scene.land,lo,span,False)
    ceiling=raster(scene.land,lo,span,True)
    stone=raster(rock,lo,span)
    d=2.*ndimage.distance_transform_edt(stone<ground)
    y,x=np.indices(d.shape,dtype=float)*2.
    x+=lo[0]
    y+=lo[1]
    lawn=field_at(x*sign,y*sign)>10.
    lawn&=(y*sign>1604)&(y*sign<2260)&(x*sign<2374.)
    good=lawn&np.isfinite(ground)&(ceiling-ground<3.1)&(d>=3.)&(d<=28.)
    variation=.54+.24*np.sin(y*.056+x*.091)+.22*np.sin(y*.144-x*.063)
    chance=np.exp(-d/11.)*variation*good
    amount=min(106,int(chance.sum()*.48))
    if not amount:return
    slots=rng.choice(d.size,size=amount,replace=False,p=chance.ravel()/chance.sum())
    xyz=np.column_stack([x.ravel()[slots],y.ravel()[slots],ground.ravel()[slots]])
    exposure=scene.sun(xyz+U*6.)
    for p,sun,dist in zip(xyz-m.origin,exposure,d.ravel()[slots]):
        base=.12+.71*sun-.078*np.exp(-dist/12.)
        height=rng.uniform(5.,10.)*(.54+.77*np.exp(-dist/17.))
        for i in range(rng.integers(7,11)):
            a=i*2.39996+rng.uniform(-.45,.42)
            t=horiz(a)
            cross=horiz(a+1.57+rng.uniform(-1.1,1.1))*rng.uniform(.43,.71)
            root=p+t*rng.uniform(0.,2.)-U*2.62
            top=root+t*rng.uniform(2.4,4.4)+U*(height*rng.uniform(.70,1.19)+2.62)
            knee=.53*root+.47*top-t*rng.uniform(.42,1.33)
            leaf=[root-cross,root+cross,knee-.63*cross,knee+.63*cross,top]
            color=np.clip(base+rng.uniform(-.15,.17),.025,.94)
            m.pos.extend(leaf)
            verts=[vertex(q,U,[color,b]) for q,b in zip(leaf,[0.,0.,.48,.48,rng.uniform(.73,.98)])]
            for a,b,c in ((0,1,2),(2,1,3),(2,3,4)):
                m.tri.append('mg_fescue\n'+verts[a]+verts[b]+verts[c])
    print('tufts',idx,amount,flush=True)


def leaf(scene):
    positions=[m.origin+center+SUN*width*.55 for m,center,width,_,_,_ in scene.canopy]
    for item,sun in zip(scene.canopy,scene.sun(positions)):
        spray(*item,sun)
    low_garden(scene)
    for args in scene.fescue:
        grass(scene,*args)
