"""Glazed ceramic control furniture for Greenline's two observation rooms.

The original desks, chrome bases, and their solid collision hulls stay in the
map. The new non-solid covers have their own fitted frames, lights and glass.
"""
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE.parent / 'kit')]
from source_map import VMap
from props import PROP, prop_leaves
from mesh import Mesh, compile_one, vertex
from textiles import MODEL, uv, vtf, write_model_texture, write_vmt
from fittings import smd, Z, cylinder
from sockets import socket_plate, placements
from aperture import fixed_window, opening_locations
import risers

ENAMEL = 'sp_ceramic'
GLASS = 'sp_telemetry'
KEYS = 'sp_input'
GLAZE = 'sp_garden_glaze'
GARDEN_TOP = 653.0 - 584.25
BACK_TOP = 630.0 - 584.25
WHITE, SILVER, SLATE, LIME, CITRUS, HONEY = range(6)
DESKS = {1201: 0, 1200: 1, 1199: 2, 1202: 3, 1209: 2, 1210: 0}
SEATS = list(range(1193,1199))


def materials():
    # A no-mip palette supports smooth directional shading, even at thin edges.
    palette = np.array([(255,255,247),(226,233,229),(94,108,109),(180,210,29),
                        (215,242,80),(255,179,73),(0,0,0),(0,0,0)],float)
    colors = palette[:,None,:] * np.linspace(.0,1.,256)[None,:,None]
    key = MODEL + ENAMEL
    vtf(key, colors, clamp=True, mip=False)
    write_vmt(key, 'UnlitGeneric', {'$basetexture':key, '$model':1, '$nocull':1})

    # A shared four-row display atlas. Screens deliberately use shapes only.
    signal = Image.new('RGB',(512,512))
    d = ImageDraw.Draw(signal)
    mint, cit, amber = (204,249,207), (205,241,65), (252,178,68)
    soft, dim = (81,137,123), (41,81,75)
    for row in range(4):
        y = 128*row
        xaxis = np.arange(184)
        def line(points, color, width=1):
            d.line([(int(x),int(q+y)) for x,q in points], fill=color, width=width)
        def rect(x0,v0,x1,v1,color):
            d.rectangle((x0,y+v0,x1,y+v1), fill=color)
        def dot(x,q,r,color):
            d.ellipse((x-r,q+y-r,x+r,q+y+r), fill=color)
        def dial(x,q,r,a,b,color,width):
            d.arc((x-r,q+y-r,x+r,q+y+r),a,b,fill=color,width=width)
        # A slim indicator strip and three instrument wells.
        rect(15,9,38,10,cit)
        for i in range(3):
            dot(470+10*i,10,2,amber if i == 2 and row == 1 else mint)
        for x in (154,358):
            line([(x,18),(x,110)],dim)
        for i in range(12):
            line([(168+i*16,31),(168+i*16,100)],dim)
        for q in range(36,111,16):
            line([(168,q),(344,q)],dim)
        # Stacked fine traces with a single leading point.
        for layer in (2,1,0):
            wave = 15.*np.sin(xaxis*.047 + row*2.7 + layer*.35)
            wave += 4.5*np.sin(xaxis*.161 + layer*.5)
            wave -= (19+row*2)*np.exp(-((xaxis-44-13*row)/17)**2)
            wave += 63+layer*11
            curve = list(zip(xaxis[:177]+168,wave[:177]))
            line(curve,[cit,mint,soft][layer],2 if layer==0 else 1)
            if layer==0:
                dot(344, int(wave[176]), 3, cit)
        # Left-hand view alternates a multiring flow meter and a polar plot.
        if row % 2 == 0:
            for r, start, end, c, w in [(43,0,360,dim,2),(39,127,344,cit,4),
                    (39,3,44,amber if row==2 else mint,4),(30,155,395,soft,2),
                    (23,324,588,mint,2)]:
                dial(80,65,r,start+10*row,end+10*row,c,w)
            for n in range(36):
                a = n*math.pi/18
                p = (math.cos(a),math.sin(a))
                line([(80+r*p[0],65+r*p[1]) for r in (45,49)], soft)
            dot(80,65,6,cit)
        else:
            for r in [15,29,44]:
                dial(80,65,r,0,360,soft,1)
            wire = []
            for i in range(8):
                a = math.pi*i*.25
                c,s = math.cos(a),math.sin(a)
                line([(80,65),(80+47*c,65+47*s)],dim)
                t = 26+13*math.cos(3*a + row)
                wire.append((80+t*c,65+t*s))
            line(wire+[wire[0]],cit,2)
            for x,q in wire:
                dot(int(x),int(q),2,mint)
        # The right-hand bars are deliberately chunkier for distant play views.
        for col in range(10):
            t = int(15+29*(.5+.5*math.sin(1.63*row+col*.6)))
            x = 377+col*11
            rect(x,72-t,x+6,72,cit if col%3 else mint)
        for j,q in enumerate([86,96,106]):
            rect(377,q,482,q+2,dim)
            rect(377,q,405+(17*j+11*row)%74,q+2,amber if row==3 and j==2 else soft)
    a = np.asarray(signal, float)
    u,v = uv(512,512)
    background = np.array([14.,28.,28.]) + np.maximum(0, .66 - np.mod(v*4,1))[...,None]*23.
    reflection = 21*np.exp(-((u+.068*np.mod(v*4,1)-.18)/.13)**2)
    reflection += 9*np.exp(-((u+.05*np.mod(v*4,1)-.91)/.07)**2)
    out = background + reflection[...,None] + .91*a
    out += .48*ndimage.gaussian_filter(a,(2.1,2.1,0))
    out += .19*ndimage.gaussian_filter(a,(6.,6.,0))
    write_model_texture(GLASS,out,clamp=True,plus={'$color2':'[1.14 1.14 1.09]'})

    # Glass input pad with inset pale caps, slim touch controls and status dots.
    u,v = uv(512,128)
    bg = np.stack((29+16*v,42+18*v,43+18*v), axis=-1)
    for row in range(4):
        for col in range(13):
            start = .046+col*.0455 + (row%2)*.012
            end = start+.040
            if row==3 and 3<=col<=8:
                if col != 3:
                    continue
                end += 5*.0455
            y0 = .116 + row*.193
            mask = (u>start)&(u<end)&(v>y0)&(v<y0+.165)
            bg[mask] = (133,150,144) if col not in (0,12) else (83,104,101)
    bg[(u>.706)&(u<.957)&(v>.12)&(v<.87)] = (76,92,91)
    bg[(u>.707)&(u<.953)&(v>.815)&(v<.845)] = (196,238,64)
    write_model_texture(KEYS,bg,clamp=True)

    # A recessed low-iron green facing behind the glass garden. A quiet
    # diagonal sky reflection reads across the unlettered lower panels.
    u,v = uv(256,128)
    daylight = .94-.22*v**1.25
    glazed = np.array([219.,251.,49.])*daylight[...,None]
    reflection = np.exp(-((u-.23+.24*v)/.085)**2)
    reflection += .50*np.exp(-((u-.34+.24*v)/.014)**2)
    reflection += .45*np.exp(-((u-.87+.24*v)/.17)**2)
    glazed += reflection[...,None]*np.array([21.,18.,44.])
    glazed += np.exp(-v[...,None]*32.)*np.array([12.,15.,32.])
    write_model_texture(GLAZE,glazed,clamp=True,plus={'$color2':'[1.13 1.13 1.06]'})

    # The contact shadows are separate translucent meshes. Their depth remains
    # independent of the solid white casings and the upper transparent window.
    x,y = uv(128,128)
    x,y = x*2.-1.,y*2.-1.
    chair = .26*np.exp(-4.3*(x*x+y*y))
    for i in range(5):
        a = i*math.pi*.4+math.pi
        chair += .33*np.exp(-160*((x-.411*math.cos(a))**2+(y-.411*math.sin(a))**2))
    desk = .33*np.exp(-7*(np.maximum(0,abs(x)-.54)**2 + np.maximum(0,abs(y)-.38)**2))
    edge = np.clip((1.-np.maximum(abs(x),abs(y)))*5,0,1)
    for name,alpha in [('sp_contact_seat',chair),('sp_contact_desk',desk)]:
        rgb = np.broadcast_to(np.array([23,31,20]), (128,128,3))
        tex = np.concatenate((rgb,(255*alpha*edge)[...,None]),axis=2)
        write_model_texture(name,tex,clamp=True,plus={'$translucent':'1','$noshadow':'1'})


def skin(m, points, intensity, color=WHITE, loop=False):
    p = np.asarray(points, float)
    tex = np.zeros(p.shape[:2]+(2,))
    tex[...,0] = np.clip(intensity,.015,.995)
    tex[...,1] = (color+.5)/8
    m.grid(ENAMEL, smd(p), tex, loop=loop)


def rounded(xlo,xhi,ylo,yhi,r):
    """Horizontal profile and outward normals of a rounded enclosure."""
    r = min(r, .49*(xhi-xlo), .49*(yhi-ylo))
    centers = [(xhi-r,yhi-r),(xlo+r,yhi-r),(xlo+r,ylo+r),(xhi-r,ylo+r)]
    profile, normals = [],[]
    for i,(cx,cy) in enumerate(centers):
        for theta in np.linspace(i*math.pi*.5,(i+1)*math.pi*.5,5):
            dx,dy = math.cos(theta), math.sin(theta)
            profile.append([cx+r*dx,cy+r*dy])
            normals.append([dx,dy])
    return np.array(profile+profile[:1]),np.array(normals+normals[:1])


def housing(m, rows, color=WHITE, top=True, bottom=True, cx=0.):
    """Extrude a horizontal profile by height, taper and corner radius."""
    glaze_top = m.glaze_top
    # A desk against a solid partition has a shallow closed back. Only the
    # freestanding desks need the garden glazing on their rear panels.
    inset = m.rear_inset
    rear = not inset and rows[0][2] < -32 and rows[0][0] < glaze_top
    if rear and rows[-1][0] > glaze_top:
        # Add a ring exactly at the glass cutoff, preserving the original loft.
        n = next(i for i,row in enumerate(rows) if row[0]>glaze_top)
        a,b = np.array(rows[n-1]),np.array(rows[n])
        ring = a + (b-a)*((glaze_top-a[0])/(b[0]-a[0]))
        ring[0] = glaze_top
        rows = [*rows[:n],ring,*rows[n:]]
    surfaces, shades = [],[]
    for z, half, back, front, radius, value in rows:
        # Blend out the recess as the chassis rolls into the top bezel.
        back += inset * min(1.,max(0.,(-back-20.)/12.))
        xy,n = rounded(cx-half,cx+half,back,front,radius)
        surfaces.append(np.column_stack((xy,np.full(len(xy),z))))
        spec = np.exp(-((n[:,0]-.62)/.18)**2)
        shades.append(value * (.93 + .059*n[:,1] + .035*n[:,0]+.069*spec))
    if rear:
        # Partition the actual rear quads instead of overlaying coplanar faces.
        # The keyboard, sidewalls and forward working surfaces remain separate.
        surfaces,shades = np.asarray(surfaces),np.asarray(shades)
        n = sum(row[0]<=glaze_top for row in rows)
        for side in (slice(0,13),slice(17,None)):
            skin(m,surfaces[:n,side],shades[:n,side],color)
        pane = surfaces[:n,12:18]
        tex = np.stack((.5+pane[...,0]/83.,1.-pane[...,2]/glaze_top),axis=-1)
        m.grid(GLAZE,smd(pane),np.clip(tex,0,1))
        if n < len(rows):
            skin(m,surfaces[n-1:],shades[n-1:],color,loop=True)
    else:
        skin(m,surfaces,shades,color,loop=True)
    for i,yes in ((-1,top),(0,bottom)):
        if not yes:
            continue
        border = surfaces[i]
        center = border[:-1].mean(axis=0)
        ring = center + .0002*(border-center)
        gain = rows[i][-1] * (1.07 if i==-1 else .57)
        skin(m,[border,ring], [[gain*.98],[gain]],color,loop=True)


def workstation_name(style,window):
    return f'sp_workstation_{style}' + ('' if window else '_inner')


def console(style, window=True, *, rear_inset=0.):
    m = Mesh(workstation_name(style,window))
    m.glaze_top = GARDEN_TOP if window else BACK_TOP
    m.rear_inset = rear_inset
    # Plinth, illuminated reveal, satin base cupboard and shadow below the lip.
    housing(m,[(-.20,40.5,-34.4,1.35,1.1,.42),
               (1.3,40.8,-34.7,1.50,1.5,.57),
               (4.1,40.8,-34.7,1.50,1.5,.63)],SLATE)
    housing(m,[(4.,40.65,-34.6,1.50,1.25,.78),
               (5.,40.65,-34.6,1.50,1.25,.94)],LIME)
    housing(m,[(4.87,40.72,-34.66,1.36,1.35,.67),
               (5.75,41.,-35.,1.95,1.70,.88),
               (12.,41.,-35.,1.95,1.70,.91),
               (23.2,41.,-35.,1.95,1.70,.84),
               (24.9,41.,-35.,3.34,1.70,.77),
               (32.7,41.,-35.,10.65,1.70,.59),
               (36.65,40.7,-34.74,14.4,1.3,.44)])
    for x in (-22.,22.):
        for i in range(8):
            xx = x - 8 + 2.20*i
            skin(m,[[(xx,2.08,9.),(xx+.86,2.08,9.)],
                    [(xx,2.09,13.),(xx+.86,2.09,13.)]],[[.72],[.97]],SLATE)
    # Curved projecting worksurface. A polished undercut tucks behind the lip.
    housing(m,[(35.8,40.6,-34.8,29.3,1.8,.47),
               (36.7,40.84,-34.9,29.9,2.,.68),
               (37.5,40.9,-34.9,30.1,2.,.85)],SLATE)
    housing(m,[(37.4,40.87,-34.9,30.,1.9,.61),
               (38.,41.12,-35.1,30.55,2.1,.89),
               (40.7,41.12,-35.1,30.55,2.1,.92),
               (41.86,40.82,-34.8,30.12,1.9,.99),
               (42.12,40.42,-34.65,29.6,1.7,.95)])
    # Angled monitor chassis: preserve the position of the original desk.
    housing(m,[(41.86,41.09,-35.05,11.3,1.8,.74),
               (43.62,41.17,-35.1,10.72,1.92,.88),
               (47.63,41.17,-35.1,9.52,1.94,.935),
               (65.,41.14,-30.8,4.32,1.87,.96),
               (67.1,41.02,-21.6,3.75,1.62,.92),
               (68.5,40.3,-4.5,3.3,1.31,.99),
               (68.75,39.6,-3.6,2.66,1.2,.96)])
    def monitor_plane(x,h,depth=0.):
        return (x,11.98 - .298*(h-42.)+depth,h)
    face,n = rounded(-38.,38.,43.52,67.1,1.66)
    profile = np.array([monitor_plane(x,h) for x,h in face])
    center = profile[:-1].mean(axis=0)
    skin(m,[profile,center+.0001*(profile-center)],.53,SLATE,loop=True)
    skin(m,[profile-[0,1.13,0],profile],[[.41],[.75]],SILVER,loop=True)
    hi,lo = 66.11,44.49
    left,right = 36.68,-36.68
    p = [[monitor_plane(x,h,.34) for x in [left,right]] for h in (hi,lo)]
    y0,y1 = (style+.019)/4, (style+.981)/4
    m.grid(GLASS,smd(p), [[(.008,y0),(.992,y0)],[(.008,y1),(.992,y1)]])
    # Narrow status bar and an inset glass touch surface.
    for x,col,width in [(-34.,CITRUS,8.),(-25.,HONEY if style==2 else SILVER,1.3)]:
        skin(m,[[(x,30.78,39.24),(x+width,30.78,39.24)],
                [(x,30.78,39.94),(x+width,30.78,39.94)]],.97,col)
    housing(m,[(42.09,28.2,13.8,27.8,1.1,.38),
               (42.36,27.95,14.,27.57,1.19,.67)],SLATE)
    m.grid(KEYS,smd([[(x,y,42.57) for x in (27.5,-27.5)] for y in (14.33,27.2)]),
           [[(0.,0.),(1.,0.)],[(0.,1.),(1.,1.)]])
    for x in (33.4,-33.4):
        cylinder(m,(x,20.8,42.03),Z,[(0.,2.33,.52),(.36,2.39,.75),
                                      (1.15,2.14,.91),(1.2,.08,.91)],paint=False,n=16)
    return m


def _seat(t,w):
    q = w*w
    lo = -10.7+7.5*q
    hi = 17.95-.17*q-3.42*q**4
    x = lo+t*(hi-lo)
    y = 12.55*w
    base = 19.22+1.09*t*t+2.59*q
    top = 24.53+3.48*q+2.17*(1-t)**2+1.4*q*(1-t)+.57*t
    top += 1.85*q*np.exp(-((t-.52)/.28)**2)
    return np.stack((x,y,base),-1),np.stack((x,y,top),-1)


def _back(t,w):
    q = w*w
    bottom = 21.3+2.38*q
    head = 50.35-1.6*q-5.3*q**4
    z = bottom+t*(head-bottom)
    y = 12.55*w
    outer = np.interp(z,[20,24,30,38,43,48,51],
                      [-7.5,-9.75,-11.65,-13.3,-15.5,-18.45,-19.5])+8.05*q
    inside = outer+3.79+2.7*q+8.23*q*np.exp(-((z-28.)/7.9)**2)
    inside += 1.55*q*np.exp(-((z-47.)/4.2)**2)
    return np.stack((outer,y,z),-1),np.stack((inside,y,z),-1)


def _lip(m, a,b, outward, light, tint=WHITE):
    # Soft radius round the face of the hard shell.
    rings = [a,.82*a+.18*b+outward,.12*a+.88*b+outward,b]
    skin(m,rings,np.array([.78,1.,.96,.79])[:,None]*light,tint)
    for j in (0,-1):
        skin(m,[[a[j],b[j]],[rings[1][j],rings[2][j]]],.76*light,tint)


def chair():
    m = Mesh('sp_taskseat')
    # Retain the five original casters, chrome stalk and spindle. A polished
    # transition ring meets the white undertray above the pneumatic column.
    cylinder(m,(.74,0,17.4),Z,[(0.,1.67,.67),(.49,2.13,.91),
             (1.84,2.25,.84),(2.03,3.8,.72),(2.95,4.27,.63)],n=16,paint=False)
    w,t = np.meshgrid(np.linspace(-1,1,25), np.linspace(0,1,15))
    a,b = _seat(t,w)
    skin(m,a,.44+.15*abs(w)+.09*t)
    skin(m,b,.80+.16*t-.14*w**2,LIME)
    _lip(m,a[0],b[0],np.array([-.56,0,0]),.80)
    _lip(m,a[-1],b[-1],np.array([.85,0,0]),.97)
    for i,side in ((0,-1),(-1,1)):
        _lip(m,a[:,i],b[:,i],np.array([0,side*.56,0]),.89)
    # A sweeping curved back, ivory on the outside, pale grey on the inside.
    w,t = np.meshgrid(np.linspace(-1,1,25),np.linspace(0,1,21))
    a,b = _back(t,w)
    luminance = .79 + .18*t - .09*w*w + .055*np.exp(-((w-.43)/.33)**2)
    skin(m,a,luminance)
    skin(m,b,.53 + .34*t - .08*w*w, SILVER)
    _lip(m,a[0],b[0],np.array([0,0,-.17]),.54)
    _lip(m,a[-1],b[-1],np.array([0,0,.49]),1.)
    for i,side in ((0,-1),(-1,1)):
        _lip(m,a[:,i],b[:,i],np.array([0,side*.43,0]),.87)
    # A shallow, inset handle with a chartreuse lining on the rear.
    for t0,t1,span,dx,hue,light in [(.71,.796,.47,.23,SLATE,.71),
                                   (.719,.748,.392,.34,LIME,.92)]:
        w,t = np.meshgrid(np.linspace(-span,span,17),[t0,t1])
        outer,_ = _back(t,w)
        skin(m,outer-[dx,0,0],light,hue)
    return m


def transform(p):
    """Local points to Source world-axis displacement for yaw-only furniture."""
    assert abs(p[3]) < .01 and abs(p[5]) < .01
    a = math.radians(p[4])
    c,s = math.cos(a),math.sin(a)
    return np.array([[c,s,0],[-s,c,0],[0,0,1]])


ROOM = np.array([4032.,1280.,584.])


# Inward-facing planes on the booth's z=584 floor. Keep the shadow
# receivers a fraction inside all six edges of the chamfered footprint.
FOOTPRINT = np.array([[1.,0.,3848.125],[-1.,0.,-4215.875],
                      [0.,1.,1024.125],[0.,-1.,-1535.875],
                      [1.,1.,4956.18],[1.,-1.,2396.18]])

def clip_contact(patch):
    rows = np.column_stack((patch.reshape(-1,3)[[0,1,3,2]],
                            [[0.,0.],[1.,0.],[1.,1.],[0.,1.]]))
    for nx,ny,limit in FOOTPRINT:
        # Interpolate UVs at each new vertex so the contact stays anchored
        # under the furniture, even where an edge has been cut short.
        d = rows[:,:2] @ [nx,ny] - limit
        out = []
        for i,v in enumerate(rows):
            if (d[i-1]<0) != (d[i]<0):
                t = d[i-1]/(d[i-1]-d[i])
                out.append(rows[i-1]+t*(v-rows[i-1]))
            if d[i]>=0:
                out.append(v)
        assert len(out)>=3
        rows = np.array(out)
    assert (rows[:,:2] @ FOOTPRINT[:,:2].T >= FOOTPRINT[:,2]-.001).all()
    return rows

def contacts(props):
    m = Mesh('sp_booth_contact')
    for index in (*DESKS,*SEATS):
        x,y,z = props[index][:3]
        if index in DESKS:
            w,h,dy,material = 59.,47.,-11.,'sp_contact_desk'
            height = .155
        else:
            w,h,dy,material = 36.,36.,0.,'sp_contact_seat'
            height = .231
        patch = np.array([[[-w,dy-h,0.],[w,dy-h,0.]],
                          [[-w,dy+h,0.],[w,dy+h,0.]]])
        clipped = clip_contact(patch@transform(props[index]) + [x,y,584.+height])
        points = smd(clipped[:,:3]-ROOM)
        m.pos.extend(points)
        verts = [vertex(p,Z,uv) for p,uv in zip(points,clipped[:,3:])]
        for i in range(1,len(points)-1):
            m.tri.append(material+'\n'+verts[0]+verts[i]+verts[i+1])
    return m


def check_visibility(vmap, locations):
    """Inserted models need a reference in the leaf tree on both teams."""
    for model, p, a, lo, hi in locations:
        for side in ([1.,1.,1.],[-1.,-1.,1.]):
            o = np.asarray(p)*side
            x,y = np.asarray(lo)*side,np.asarray(hi)*side
            leaves = prop_leaves(vmap, o+np.minimum(x,y), o+np.maximum(x,y))
            if not leaves:
                raise ValueError(f'No visible BSP leaves for {model} at {o}')


def build():
    if BASE != Path.cwd():
        raise RuntimeError('Run ../kit/python-portable/python.exe -B booth.py from Greenline/survey')
    vmap = VMap()
    _,names,_,_,raw = vmap.parse_props()
    props = list(PROP.iter_unpack(raw))
    materials()
    models = [chair(),contacts(props),*(console(style) for style in range(4)),
              console(0,False),console(2,False),socket_plate(),*fixed_window(),risers.lobby_risers()]
    points = {}
    for m in models:
        info = m.finish()
        compile_one(m.name)
        folder = BASE/'tf/models/greenline'
        b = (folder/f'{m.name}.mdl').read_bytes()
        assert b[:4]==b'IDST' and struct.unpack_from('<I',b,152)[0] & 16
        # StudioMDL always unions the local pivot with the visible mesh.
        p = np.vstack((np.array(m.pos)[:,[1,0,2]]*[-1,1,1],np.zeros(3)))
        want = np.array([p.min(0),p.max(0)])
        actual = np.asarray(struct.unpack_from('<6f',b,104)).reshape(2,3)
        assert np.max(abs(actual-want)) < .30, (m.name,want,actual)
        check = b[8:12]
        for ext,offset in [('.vvd',8),('.dx90.vtx',16)]:
            data = (folder/(m.name+ext)).read_bytes()
            assert data[offset:offset+4]==check
        print(m.name,info['n'],'triangles',actual.round(2).tolist())
        points[m.name] = p
    locations = []
    for i in (*DESKS,*SEATS):
        prop = props[i]
        expected = 'terminal_chair' if i in SEATS else 'control_room_console01'
        assert prop[9]==6 and Path(names[prop[6]]).stem==expected
        assert any(p[6]==prop[6] and p[0]==-prop[0] and p[1]==-prop[1] and p[2]==prop[2]
                   and abs((p[4]-prop[4]) % 360 - 180.) < .01 for p in props)
        model = 'sp_taskseat' if i in SEATS else workstation_name(DESKS[i],prop[0]==3882.)
        offset = points[model] @ transform(prop)
        locations.append([model,list(prop[:3]),list(prop[3:6]),
                          offset.min(0).tolist(),offset.max(0).tolist()])
    model = 'sp_booth_contact'
    locations.append([model,ROOM.tolist(),[0,0,0],points[model].min(0).tolist(),
                      points[model].max(0).tolist()])
    assert len(locations)==13
    locations.extend(placements(points['sp_line_socket'], props))
    assert len(locations)==33
    locations.extend(opening_locations(points))
    assert len(locations)==35
    locations.append(risers.location(points[risers.NAME],props))
    check_visibility(vmap,locations)
    (BASE/'props.json').write_text(json.dumps(locations,indent=2)+'\n')


if __name__ == '__main__':
    build()
