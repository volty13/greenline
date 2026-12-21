r"""Low courtyard and pine for the lower IT passage of Process F12.

From Greenline, run kit\python-portable\python.exe -B passbrook\build.py.
The selected faces are retained and only their panes.json rectangles masked.
"""
from pathlib import Path
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.spatial import ConvexHull

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
TEMP = BASE/'build/passages/brook/indoor'
sys.path[:0] = [str(HERE),str(BASE),str(BASE/'kit')]
from room import Atlas, TF, VMap
from props import prop_leaves
from validation.assets import check_mdl, check_vtf
from occlusion.fittings import model, place
from passflank.build import panel, solid, swatch
from passit.build import cluster

# Local right, depth, up correspond to world -Y, +X, +Z on RED.
PIVOT = [1659.,1440.,555.]
ANGLES = [0,180,0]
BLU = np.array([-1.,-1.,1.])
LEFT, RIGHT, FAR, HIGH = -14.,254.,204.,108.
# One uninterrupted central pane with slim returns at either end.
DIVIDERS = (32.,208.)
SUN = np.array([-.53,.74,1.])
FLOOR = -3.
ISLANDS = ((63.,92.,48.,34.,9.),(192.,132.,37.,24.,6.))
STONES = ((38,89,6,13,12,16),(52,72,5,8,7,9),(83,96,6,10,9,10),
          (93,76,1,7,6,7),(15,77,-3,8,7,5),(21,68,-3,5,5,4),
          (188,133,2,17,14,27),(206,127,3,14,12,15),(173,128,1,9,9,10),
          (160,110,-3,11,8,8),(152,101,-3,5,4,4),
          (126,65,-3,9,8,5),(116,63,-3,5,3,3),(133,55,-3,3,2,2),
          (89,57,-3,5,4,3.8),(95,59,-3,2.4,2.,2.8),(78,54,-3,2.,1.4,1.3),
          (136,63,-3,2.2,2.,2.4),(108,59,-3,2.2,1.6,1.5),
          (172,105,-3,4.,4.,4.),(179,103,-3,2.,2.,2.),(147,114,-3,3.,2.,2.4),
          (226,115,-3,6.,5.,4.5),(233,119,-3,2.,2.,2.6))


def finishes():
    from textiles import write_model_texture,uv,mix,gauss,sm,sat
    x,y = uv(256,64)
    tones = [[.985,1.,1.025],[.90,1.,1.065],[1.035,1.,.945],[.736,1.,.035],
             [.662,.838,.193],[.408,.531,.149],[.865,.946,1.],[.95,.969,1.]]
    write_model_texture('pb_enamel',255*x[...,None]*np.asarray(tones)[np.int32(y*8)],
                        clamp=True,plus={'$color2':'[1.23 1.24 1.25]'})
    x,y = uv(512,256)
    gap = np.minimum.reduce([240*x,240*(1-x),94*y,94*(1-y),*(abs(240*x-v) for v in DIVIDERS)])
    rim = gauss(gap/3.5)
    ray = x+.31*y
    flash = sm(.62,.632,ray)*sm(.81,.645,ray)*sm(.86,.06,y)
    tint = mix((179,202,199),(250,255,255),sat(.23+flash+.6*rim))
    alpha = 9.+40.*rim+24.*flash
    write_model_texture('pb_optic',np.dstack((tint,alpha)),clamp=True,plus={
        '$translucent':1,'$envmap':'greenline/gl_atrium','$envmaptint':'[.052 .057 .055]'})


def framing(sash,pane):
    def ring(inset,d):
        return np.array([[x,d,z] for x,z in (
            (inset,inset),(240-inset,inset),(240-inset,94-inset),(inset,94-inset))])
    edges = [(-2.2,-.04),(-1.6,-.36),(-.6,-.36),(.1,-.28),(.1,-.19),
             (.7,-.22),(1.6,-.22),(1.6,1.32),(2.14,1.32),(2.14,4.9)]
    for j,value in enumerate((154,219,192,132,88,48,59,39,65)):
        a,b = ring(*edges[j]),ring(*edges[j+1])
        for k,g in enumerate((1.1,.95,.79,1.02)):
            line = [k,(k+1)%4]
            swatch(sash,[a[line],b[line]],value*g,1 if j>=4 else 0)
    for cx in DIVIDERS:
        solid(sash,(cx-.9,-.1,1.64),(cx+.9,4.7,92.36),46,1)
        solid(sash,(cx-.71,-.22,1.66),(cx+.71,-.08,92.34),59,1)
        solid(sash,(cx-.70,-.235,1.66),(cx-.55,-.21,92.34),98,1)
    panel(pane,'pb_optic',[[(x,2.,z) for x in (2.,238.)] for z in (2.,92.)])


def reveal(x, pitch, offset=0.):
    """Thin panel reveal with a light bevel."""
    from textiles import gauss
    gap = (x-offset+pitch*.5)%pitch-pitch*.5
    return 1.-.145*gauss(gap/.34)+.037*gauss((gap-.51)/.28)


def oak(m):
    """Individual upright fins over a recessed charcoal substrate."""
    from textiles import uv,sm,fbm,gauss,mix,write_model_texture
    u,v = uv(256,512)
    # Eight different boards, front and narrow shaded return of each fin.
    a = (u*8)%1.
    z = 94.-v*88.
    curve = .038*fbm(u,v,n=14,m=5,layers=4,p=.42,seed=431)
    grain = fbm(u+curve,v,n=170,m=6,layers=3,p=.55,seed=419)
    timber = mix((112,74,43),(192,144,90),.43+.23*grain+.07*np.sin(107*u))
    # A broad angled cut of light crosses the grain. The oak meets the
    # charcoal rail above and below with a narrow, dark contact shadow.
    diffuse = .78+.18*sm(49.,74.,z)+.12*gauss((z-87.)/6.)
    diffuse *= 1.-.36*gauss((z-6.)/6.)-.26*gauss((z-94.)/2.)
    diffuse *= 1.-.15*gauss((a-.06)/.09)+.10*gauss((a-.95)/.08)
    write_model_texture('pb_oak',timber*diffuse[...,None],clamp=True,plus={'$color2':'[1.23 1.20 1.15]'})
    lo,hi = 154.,226.
    solid(m,(lo,200.3,4.),(hi,203.5,97.),54,1)
    solid(m,(lo-1,194.,4.),(hi+1,202.,6.),66,1)
    solid(m,(lo-1,194.,94.),(hi+1,202.,96.),67,1)
    for j in range(14):
        left = lo+2.+j*5.
        right = left+2.72
        n = (j*5)%8
        panel(m,'pb_oak',[[(x,194.65,z) for x in (left,right)] for z in (6.,94.)],
              ((n+.065)/8.,(n+.94)/8.))
        for x,g in ((left,104.),(right,70.)):
            swatch(m,[[(x,y,z) for y in (194.65,200.4)] for z in (6.,94.)],g,2)
        swatch(m,[[(x,194.58,z) for x in (left,left+.16)] for z in (6.,94.)],174,2)


def enclosure(m):
    from textiles import uv,sm,mix,gauss,fbm,write_model_texture
    # One opaque continuous shell occupies the former recess. The bright
    # ceiling well is above the normal line of sight, behind the soffit.
    for a,b,l,h in ((LEFT,0.,-14,HIGH),(240.,RIGHT,-14,HIGH),
                    (0.,240.,94.,HIGH),(0.,240.,-14.,0.)):
        swatch(m,[[(x,.35,z) for x in (a,b)] for z in (l,h)],175)
    swatch(m,[[(x,y,-14.) for x in (LEFT,RIGHT)] for y in (.35,FAR)],112,6)
    for i,(a,b) in enumerate(((LEFT,RIGHT),(.35,FAR),(.35,FAR))):
        u,v = uv(512,256)
        x,z = a+(b-a)*u,HIGH-(HIGH+6.)*v
        # The long limestone courses share a datum on all three returns.
        grit = fbm(u,v,n=16,m=9,layers=5,p=.64,seed=18+i)
        speck = np.random.default_rng(216+i).standard_normal(grit.shape)
        grain = 1.+.014*grit+.011*speck
        grain *= reveal(x,61.,-4.)*reveal(z,48.,9.)
        ao = 1.-.30*gauss((z+2)/12.)-.22*gauss((z-HIGH)/7.)
        ao -= .21*gauss((x-a)/11.)+.18*gauss((x-b)/10.)
        if i==0:
            pts = [[(x,FAR,h) for x in (a,b)] for h in (-6.,HIGH)]
            # Diffuse wash from the cove with two oblique bands of
            # daylight. Less exposure behind the recessed oak screen.
            t = x+.74*z
            field = sm(38.,43.,t)*sm(151.,146.,t)
            field *= 1.-.73*sm(83.,87.,t)*sm(99.,95.,t)
            light = .12+.17*gauss((x-82.)/104.)+.67*field*sm(2.,40.,z)
            ao *= 1.-.34*gauss(np.maximum(0.,abs(x-190.)-36.)/7.)
            warm = .36*gauss((z-90.)/14.)+.26*gauss((z-92.)/4.)
            warm *= sm(-8.,12.,x)*sm(154.,139.,x)
        else:
            cx = LEFT if i==1 else RIGHT
            pts = [[(cx,y,h) for y in (a,b)] for h in (-6.,HIGH)]
            t = x+.91*z
            field = sm(83.,90.,t)*sm(186.,179.,t)
            field *= 1.-.84*sm(121.,124.,t)*sm(138.,134.,t)
            light = .11+.23*gauss((x-145.)/83.)+field*(.09 if i==1 else .66)
            warm = .37*gauss((z-97.)/11.)*sm(18.,53.,x)*sm(190.,170.,x)
            ao *= 1.-.21*gauss((x-182.)/6.)-.18*gauss((x-130.)/9.)*sm(76.,98.,z)
        wall = mix((150,159,165),(249,238,211),light)
        wall = wall*ao[...,None]*grain[...,None]+warm[...,None]*[143,101,47]
        # Dark stone plinth with a very thin anodised reveal just above.
        wall = mix(wall,np.array((67,76,77))*ao[...,None],sm(4.2,3.8,z))
        wall = mix(wall,(143,180,52),.76*gauss((z-3.85)/.48))
        wall *= 1.-.3*gauss((z-5.8)/.68)[...,None]
        key = 'pb_lining'+str(i)
        write_model_texture(key,wall,clamp=True,plus={'$color2':'[1.18 1.19 1.20]'})
        panel(m,key,pts)

    u,v = uv(512,256)
    x,y = LEFT+(RIGHT-LEFT)*u,(1-v)*FAR
    edge = np.minimum(x-LEFT,RIGHT-x)
    cap = .94-.22*gauss(edge/12.)-.25*gauss((y-127.)/8.)-.24*gauss(y/14.)
    cap *= reveal(x,61.,-4.)*reveal(y,59.,9.)
    upper = mix((171,179,187),(220,221,214),sm(25.,136.,y))*cap[...,None]
    well = sm(131.,137.,y)*sm(93.,62.,x-128.)*sm(6.,16.,edge)
    ceiling = mix(upper,(255,251,232),well)
    write_model_texture('pb_soffit',ceiling,clamp=True,plus={'$color2':'[1.17 1.18 1.19]'})
    panel(m,'pb_soffit',[[(x,y,HIGH) for x in (LEFT,RIGHT)] for y in (.35,FAR)])
    # The folded lip of the cove clears the pine by ten units in plan.
    # Its front face has a shadow gap against the soffit and two returns.
    u,v = uv(512,32)
    x,z = LEFT+(RIGHT-LEFT)*u,107.9-v*12.7
    paint = mix((137,146,153),(207,213,218),sm(108.,98.,z))
    paint *= (reveal(x,61.,-4.)*(1.-.22*gauss((107.9-z)/1.4)
              -.20*gauss(np.minimum(x-LEFT,RIGHT-x)/14.)))[...,None]
    write_model_texture('pb_lintel',paint,clamp=True,plus={'$color2':'[1.16 1.17 1.18]'})
    panel(m,'pb_lintel',[[(x,127.,z) for x in (LEFT,RIGHT)] for z in (95.2,107.9)])
    solid(m,(LEFT,128.,94.),(RIGHT,137.,107.9),162)
    swatch(m,[[(x,y,z) for x in (LEFT,RIGHT)] for y,z in ((127.,95.2),(128.,94.))],222,2)
    solid(m,(LEFT,128.,93.75),(RIGHT,129.1,94.1),71,1)
    solid(m,(LEFT,134.,93.66),(RIGHT,136.,94.1),240,2)
    solid(m,(LEFT,182.,95.),(RIGHT,203.9,107.8),182)
    solid(m,(LEFT,182.4,94.8),(RIGHT,184.,95.2),56,1)
    solid(m,(LEFT+5.,199.,93.35),(151.,200.7,95.3),241,2)
    for cx in (LEFT+2.6,RIGHT-2.6):
        solid(m,(cx-2.6,1.,99.),(cx+2.6,127.,107.7),185)
        solid(m,(cx-1.6,27.,98.57),(cx+1.6,126.,99.2),242,2)
        solid(m,(cx-2.6,137.,99.),(cx+2.6,182.,107.7),187)
        solid(m,(cx-1.7,179.,-3.),(cx+1.7,182.,99.),86,1)
    oak(m)


def stone(m,casts,row,seed):
    # Rounded basalt. The upper facets face the light. The darker lower
    # faces meet the contact shadow cast onto the moss and gravel.
    x,y,z,rx,ry,h = row
    rng = np.random.default_rng(seed)
    points = []
    for t,r,n in ((-.4,.80,7),(.16,1.,8),(.74,.8,6),(1.,.46,5)):
        for angle in np.arange(n)*math.tau/n+t*.52:
            gain = r*rng.uniform(.85,1.11)
            points.append((x+rx*(gain*math.cos(angle)-.26*t),
                           y+ry*(gain*math.sin(angle)+.14*t),
                           z+h*(t+rng.uniform(-.11,.07))))
    points = np.asarray(points)
    hull = ConvexHull(points)
    for ids,eq in zip(hull.simplices,hull.equations):
        a,b,c = points[ids]
        value = 96.+max(0.,np.dot(eq[:3],SUN))*71.+eq[2]*21.
        value += rng.uniform(-9.,9.)
        value *= .76+.28*np.clip((np.mean([a[2],b[2],c[2]])-z)/h,0.,1.)
        swatch(m,[[a,b],[(a+c)*.5,c]],value,2 if value>135 else 6)
        casts.append(points[ids])


def mask(casts,bounds,shape,height,blur=2.):
    # Project actual pine, fern, stone and terrain silhouettes into receivers.
    a,b,c,d = bounds
    h,w = shape
    image = Image.new('L',(w,h))
    dr = ImageDraw.Draw(image)
    for tri in casts:
        v = np.asarray(tri)
        if np.max(v[:,2])<=height:
            continue
        p = v - SUN*np.maximum(0.,v[:,2:]-height)/SUN[2]
        x = w*(p[:,0]-a)/(b-a)
        y = h*(d-p[:,1])/(d-c)
        dr.polygon(list(zip(x,y)),fill=255)
    return np.asarray(image.filter(ImageFilter.GaussianBlur(blur)),float)/255.


def island(m,casts,row,index):
    from textiles import uv,sm,mix,fbm,gauss,sat,write_model_texture
    x,y,rx,ry,h = row
    u,v = uv(256,256)
    box = (x-1.25*rx,x+1.25*rx,y-1.25*ry,y+1.25*ry)
    xx = box[0]+u*2.5*rx
    yy = box[3]-v*2.5*ry
    flecks = fbm(u,v,n=17,m=14,layers=4,p=.71,seed=68+index)
    tex = mix((46,78,11),(162,192,42),sat(.50+flecks*.39))
    shade = mask(casts,box,u.shape,h,blur=2.2)
    q = np.hypot((xx-x)/rx,(yy-y)/ry)
    ao = (.97-.39*shade)*(1.-.39*sm(.69,1.08,q))
    if index==0:
        ao -= .45*gauss(np.hypot(xx-x,yy-y)/6.)
    for sx,sy,sz,a,b,_ in STONES:
        ao *= 1.-.63*gauss((xx-sx)/a)*gauss((yy-sy)/b)
    key = 'pb_moss'+str(index)
    write_model_texture(key,tex*ao[...,None],clamp=True,plus={'$color2':'[1.22 1.24 1.08]'})
    t = np.linspace(0,math.tau,41)
    edge = 1.+.093*np.sin(t*3)+.052*np.sin(t*7+1.35)+.035*np.cos(t*11)
    rows = []
    for frac,dz in ((.001,0),(.28,0),(.51,-.85),(.69,-2.),(.83,-4.),(1.,-7.),(1.13,-11.),(1.21,-14.)):
        r = frac*(1.+(edge-1.)*frac)
        zz = h+dz+.85*frac*np.sin(6*t+1.)
        rows.append(np.column_stack([x+rx*r*np.cos(t),y+ry*r*np.sin(t),zz]))
    p = np.asarray(rows)
    uv = np.stack([(p[...,0]-box[0])/(rx*2.5),(box[3]-p[...,1])/(ry*2.5)],-1)
    m.grid(key,p,uv,loop=True)
    for a,b in zip(p,p[1:]):
        for j in range(len(t)-1):
            casts.extend(([a[j],a[j+1],b[j+1]],[a[j],b[j+1],b[j]]))


def rushes(m):
    from textiles import uv,mix,write_model_texture
    u,v = uv(64,128)
    grass = mix((50,96,10),(207,230,51),1.-v)
    grass *= (1.-.25*u)[...,None]
    write_model_texture('pb_rush',grass,clamp=True,plus={'$color2':'[1.13 1.16 1.07]'})
    rng = random.Random(648)
    for x,y,z,r in ((24,96,3,10),(47,81,5,11),(64,74,6,9),(78,78,6,8),
                    (93,87,5,13),(36,73,3,8),(169,135,2,8),(209,119,2,10)):
        for _ in range(34):
            a = rng.uniform(0.,math.tau)
            direction = np.array([math.cos(a),math.sin(a),0.])
            origin = [x,y,z-3]+direction*rng.uniform(0.,3.4)
            t = np.array([0.,.33,.68,.89,1.])
            center = origin+t[:,None]*[0.,0.,rng.uniform(.7,1.52)*r]+t[:,None]**2*direction*rng.uniform(2.,7.)
            across = np.cross(direction,[0.,0.,1.])*rng.uniform(.27,.75)
            blade = center[:,None,:]+np.array([-across,across])*(1.-.98*t[:,None,None])
            m.grid('pb_rush',blade,np.stack(np.meshgrid([.06,.94],.985-t*rng.uniform(.65,.97)),-1))


def ground(m,casts):
    from textiles import uv,sm,mix,gauss,sat,fbm,write_model_texture
    u,v = uv(1024,1024)
    bounds = (LEFT,RIGHT,0.,FAR)
    x,y = LEFT+(RIGHT-LEFT)*u,(1.-v)*FAR
    rng = np.random.default_rng(1168)
    fine = fbm(u,v,n=161,m=136,layers=3,p=.52,seed=711)
    coarse = fbm(u,v,n=11,m=9,layers=4,p=.60,seed=619)
    # Raked pale aggregate. Each contour flows around both uneven beds,
    # gradually fading into the darker volcanic grit along their edges.
    q = np.hypot((x-63.)/48.,(y-92.)/34.)
    r = np.hypot((x-192.)/37.,(y-132.)/24.)
    near = np.minimum(q,r)
    edge = near+.12*coarse+.06*fine
    contour = -np.log(np.exp(-q*6.)+np.exp(-r*6.))/6.
    rake = np.sin(contour*56.+coarse*.42+fine*.20)*sm(1.14,1.36,near)
    grit = sat(.50+.24*fine+.083*rng.standard_normal(u.shape))
    pale = mix((154,151,134),(238,234,216),grit)
    sand = pale*(1.+.052*rake+.04*coarse)[...,None]
    black = mix((62,67,60),(110,119,99),grit)
    surface = mix(black,sand,sm(.98,1.31,edge))
    # Shafts enter the narrow clerestory above the garden and break around
    # a structural rib. The canopy is softer on the floor than on the bank.
    aperture = y+.68*x
    sun = sm(59.,66.,aperture)*sm(217.,210.,aperture)
    sun *= 1.-.82*sm(148.,154.,aperture)*sm(162.,156.,aperture)
    shadow = mask(casts,bounds,u.shape,FLOOR,blur=4.8)
    sky = 1.-.19*gauss((y-204.)/22.)-.19*gauss(y/14.)
    sky *= 1.-.25*gauss((x-LEFT)/16.)-.22*gauss((x-RIGHT)/16.)
    sky *= 1.-.39*gauss((near-1.02)/.24)
    for sx,sy,sz,rx,ry,h in STONES:
        gap = np.hypot((x-sx)/rx,(y-sy)/ry)
        sky *= 1.-.72*gauss(gap/1.26)
    light = mix((.68,.74,.80),(1.15,1.11,1.02),sun*(1.-shadow))
    light *= (sky*(1.-.12*shadow))[...,None]
    write_model_texture('pb_sand',surface*light,clamp=True,plus={'$color2':'[1.16 1.17 1.17]'})
    panel(m,'pb_sand',[[(x,y,FLOOR) for x in (LEFT,RIGHT)] for y in (.35,FAR)])


def ferns(m,casts):
    from textiles import uv,mix,write_model_texture
    u,v = uv(128,128)
    vein = np.exp(-((u-.5)/.041)**2)
    blade = mix((31,73,28),(171,201,43),1.-v)
    blade *= (.77+.19*(u<.51)+.17*vein)[...,None]
    write_model_texture('pb_fern',blade,clamp=True,plus={'$color2':'[1.20 1.25 1.14]'})
    rng = random.Random(755)
    Z = np.array([0.,0.,1.])
    # Each fern consists of arcing rachises and pairs of tapered pinnules.
    for x,y,z,size,count in ((28,102,4,21,8),(80,105,6,17,7),(61,72,5,13,6),
                             (178,115,2,17,7),(216,133,2,28,9),(199,146,3,22,6),
                             (99,96,2,14,6),(44,114,4,17,6)):
        for j in range(count):
            angle = math.tau*j/count+rng.uniform(-.35,.35)
            out = np.array([math.cos(angle),math.sin(angle),0])
            perp = np.cross(out,Z)
            length = rng.uniform(.72,1.28)*size
            span = length*rng.uniform(.37,.91)
            def point(t):
                return np.array([x,y,z-1.])+t**1.25*span*out+Z*length*(1.60*t-.99*t*t)
            along = np.linspace(0.,1.,7)
            stem = np.asarray([[point(t)+perp*side*.17*(1.-.73*t) for side in (-1,1)] for t in along])
            m.grid('pb_fern',stem,np.stack(np.meshgrid([.41,.56],.95-.85*along),-1))
            for k,t in enumerate(np.linspace(.24,.96,8)):
                w = (.09+.15*math.sin(math.pi*t))*(1.17-.52*t)*length
                for sign in (-1.,1.):
                    root = point(t-.023*(sign>0))
                    tip = root + w*(sign*perp+.57*out+Z*(.2+.49*t))
                    center = .5*(root+tip)+Z*.09*w
                    side = (.53*Z+.90*out)*w*.255
                    shade = rng.uniform(.018,.28)+.11*(1.-t)
                    grid = np.array([[root-side*.23,root+side*.23],
                                     [center-side,center+side],[tip-side*.03,tip+side*.03]])
                    m.grid('pb_fern',grid,np.stack(np.meshgrid([.01,.99],
                           [.95-.28*t,shade+.12,shade]),-1))
                    casts.extend(([root,center-side,tip],[root,center+side,tip]))


def geometry():
    from mesh import Mesh
    import pine
    class Fitted(Mesh):
        def grid(self,mat,p,uv,*args,**kwargs):
            if mat=='pf_finish':
                mat='pb_enamel'
            super().grid(mat,np.asarray(p,float)+[-120.,5.,-47.],uv,*args,**kwargs)
    finishes()
    pine.materials()
    parts = [Fitted('pb_'+key) for key in ('sash','glass','pine','poolside')]
    sash,pane,tree,garden = parts
    framing(sash,pane)
    enclosure(garden)
    casts = list(pine.draw(tree,lambda p:p))
    for i,row in enumerate(STONES):
        stone(garden,casts,row,65+i)
    ferns(garden,casts)
    for i,row in enumerate(ISLANDS):
        island(garden,casts,row,i)
    rushes(garden)
    ground(garden,casts)
    u,d,h = np.moveaxis(np.asarray(casts),-1,0)
    return parts,np.stack([1664.+d,1560.-u,508.+h],-1)


def compile_mesh(piece):
    from mesh import SRC
    stats = piece.finish()
    cmd = [str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(piece.name+'.qc'))]
    job = subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                         creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log = (job.stdout+job.stderr).decode('utf-8','replace')
    (SRC/(piece.name+'.txt')).write_text(log)
    if job.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-2400:])
    rel = 'models/greenline/'+piece.name+'.mdl'
    check_mdl(rel,lambda key:(TEMP/'tf'/key).read_bytes(),lambda key:(TEMP/'tf'/key).is_file())
    compiled = model(TEMP/'tf'/rel)
    assert np.isfinite(compiled).all() and len(compiled)
    print(piece.name,stats['n'],'triangles,',len(compiled),'compiled',flush=True)
    return place(compiled,PIVOT,ANGLES)


def verify(stock,lo,hi):
    s = Atlas(stock)
    inside = ((s.high[:,0]>1664.1)&(s.low[:,0]<1884.)&(s.high[:,1]>1302.)
              &(s.low[:,1]<1578.)&(s.high[:,2]>482.)&(s.low[:,2]<620.))
    assert not np.any(inside & ~np.char.startswith(s.skins,'tools'))
    data = stock.lumps[4]
    panes = json.loads((HERE/'panes.json').read_text())
    for item,flip in zip(panes,(np.ones(3),BLU)):
        rect = np.sort(np.array([item['min'],item['max']])*flip,axis=0)
        assert np.allclose(rect,[[1664.,1320.,508.],[1664.,1560.,602.]])
        face, = item['faces']
        assert np.all(s.low[face]<=rect[0]+.01) and np.all(s.high[face]>=rect[1]-.01)
        assert s.model[face]==0 and s.nrm[face,0]<-.999
        bounds = np.sort((np.stack((lo,hi))+PIVOT)*flip,axis=0)
        leaves = prop_leaves(stock,*bounds)
        assert leaves
        targets = {int(stock.leaves[i]['cluster']) for i in leaves}
        for eye in ((1536,1412,542),(1444,1520,542),(1536,1150,542),(1620,1320,545),(1624,1518,530)):
            c = cluster(stock,eye*flip)
            assert c>=0,(eye,flip)
            ptr = struct.unpack_from('<i',data,4+8*c)[0]
            seen = bytearray()
            while len(seen)<=max(targets)//8:
                if data[ptr]:
                    seen.append(data[ptr])
                    ptr += 1
                else:
                    seen.extend(bytes(data[ptr+1]))
                    ptr += 2
            assert any(seen[t//8] & (1<<(t%8)) for t in targets),(eye,c,targets)
        print(face,len(leaves),'leaves visible at all five test positions')


def build():
    pieces,casts = geometry()
    posed = [compile_mesh(piece) for piece in pieces]
    assert np.allclose(posed[1][...,0],1666.)
    assert np.min(posed[0][...,0])>1663.6 and np.min(posed[2][...,0])>=1664.
    assert np.min(posed[3][:,:,0].max(axis=1))>1664.25
    world = np.concatenate(posed).reshape(-1,3)
    print('world bounds',world.min(0),world.max(0))
    assert np.all(world>=[1663.55,1304.,487.]) and np.all(world<=[1874.,1576.,616.1])
    lo = np.floor(np.minimum(world.min(0)-PIVOT,0.)-.5)
    hi = np.ceil(np.maximum(world.max(0)-PIVOT,0.)+.5)
    verify(VMap(BASE/'build/passages/stock.bsp'),lo,hi)
    for f in (TEMP/'tf/materials/models/greenline').glob('pb_*.vtf'):
        check_vtf(f.read_bytes(),f.name)
    for f in (TEMP/'tf').rglob('pb_*'):
        if f.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):
            continue
        if f.suffix in ('.mdl','.vvd','.vtx') and f.name.partition('.')[0] not in {m.name for m in pieces}:
            continue
        out = HERE/f.relative_to(TEMP)
        out.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,out)
    props = [[p.name,PIVOT,ANGLES,lo.tolist(),hi.tolist()] for p in pieces]
    (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n')
    red = np.concatenate((posed[0],casts))
    np.save(HERE/'casters.npy',np.concatenate((red,red*BLU)).astype('f'))


if __name__ == '__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    build()
