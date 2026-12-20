"""Process mid: insulated cargo panels, latching hardware and spun-aluminium drums.

Run from this directory with ../kit/python-portable/python.exe -B build.py.
The six solid freight cars are never removed or edited. The additions are
non-solid rainscreen panels sized to the measured envelopes of those cars.
"""
import json
from pathlib import Path
import shutil
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent / 'kit'), str(ROOT.parent)]
if Path.cwd() != ROOT:
    raise SystemExit('Run from Greenline/midcargo')
from mesh import Mesh, compile_one
from props import VMap, PROP, prop_leaves
from textiles import vtf, write_vmt, MODEL
from validation.assets import check_mdl, check_vtf
from midcargo.livery import Livery

X, Y, Z = np.eye(3)
PALETTE = 'mc_enamel'
CERAMIC, LIME, TITANIUM, SEAL, INOX, PALE, GLASS, SHADE = range(8)
CARS = (518,732,979,1305,1306,1309)
FAR = (1235,1236,1237,1238)
DRUMS = (784,1302,1303,1304)
OFFICE = (1287,1288,1289,1291)
SUN = np.array([-.45,.62,1.])
SUN /= np.linalg.norm(SUN)


def colors():
    # Each row holds a full exposure ramp. The blue skylight gives way to
    # warmer sun, with different metallic and enamel specular shoulders.
    ramps = [
        [[49,55,67],[161,173,191],[205,206,214],[232,225,217],[255,253,243]],
        [[25,40,9],[94,128,19],[144,182,21],[172,208,16],[221,242,73]],
        [[23,29,39],[84,98,118],[127,138,151],[172,175,179],[223,225,222]],
        [[12,14,18],[36,44,55],[51,59,68],[75,79,85],[111,111,113]],
        [[31,40,54],[114,126,143],[159,169,180],[202,204,205],[255,255,255]],
        [[42,49,61],[118,132,161],[171,177,191],[196,199,210],[255,251,240]],
        [[17,36,13],[71,96,12],[112,145,14],[146,184,15],[226,250,101]],
        [[35,42,51],[106,122,142],[151,158,168],[176,174,172],[216,214,209]],
    ]
    x = np.arange(256)/255
    table = np.array([[np.interp(x, [0,.38,.55,.72,1], c) for c in zip(*row)]
                      for row in ramps]).transpose(0,2,1)
    key = MODEL + PALETTE
    vtf(key, np.repeat(table, 4, axis=0), clamp=True, mip=False)
    write_vmt(key, 'UnlitGeneric', {'$basetexture': key, '$model': 1, '$nocull': 1,
                                    '$noshadow': 1, '$color2': '[1.22 1.21 1.20]'})


def smd(v):
    return v[..., [1,0,2]] * [1,-1,1]


class Sculpt:
    def __init__(self, stem, yaw, exposure=1):
        self.mesh = Mesh(stem)
        c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
        self.sun = SUN @ np.array([[c,-s,0],[s,c,0],[0,0,1]])
        self.exposure = exposure

    def grid(self, color, pts, normal, contact=1, shine=0, loop=False):
        pts = np.asarray(pts)
        norm = np.asarray(normal)
        d = norm @ self.sun
        top = norm[...,2]
        light = .455 + .126*top + .385*np.maximum(0,d) + .032*d
        # Backlit door inserts emit through tinted glass even in bridge shade.
        shade = np.clip(contact if color==GLASS else (light + shine) * contact * self.exposure, .012,.992)
        tex = np.empty(pts.shape[:2]+(2,))
        tex[...,0] = shade
        tex[...,1] = (color+.5)/8
        self.mesh.grid(PALETTE, smd(pts), tex, loop=loop)

    def plate(self, color, side, axis, low, high, gain=1):
        # A quad on one face of a box. Positive and negative point orders
        # differ so a facing camera sees the expected face winding.
        a = (axis+1)%3
        b = (axis+2)%3
        coords = np.empty((2,2,3))
        coords[...,axis] = high[axis] if side > 0 else low[axis]
        coords[...,a] = [low[a],high[a]][::side]
        coords[...,b] = [[low[b]],[high[b]]]
        self.grid(color,coords,np.eye(3)[axis]*side,gain)

    def box(self,color, lo,hi, gain=1, omit=None):
        assert np.all(np.asarray(hi)>lo)
        for axis in range(3):
            for side in (-1,1):
                if (axis,side)!=omit:
                    self.plate(color,side,axis,lo,hi,gain)

    def cylinder(self, color, center, axis, rings, gain=1., n=12, spec=.17):
        # Rings are a (height, radius, occlusion factor) sweep.
        t = np.linspace(0,2*np.pi,n+1)
        u = Y if abs(axis[0]) > .5 else X
        v = np.cross(axis,u)
        radial = np.cos(t[:,None])*u + np.sin(t[:,None])*v
        h, r, oc = np.array(rings).T[:,:,None]
        p = center + h[...,None]*axis + r[...,None]*radial
        light = np.maximum(0,radial @ self.sun)
        shine = .7*np.exp(-((light-.74)/.17)**2) + .45*np.exp(-((radial[:,0]+.48)/.12)**2)
        self.grid(color,p,radial,gain*oc,spec*shine,loop=True)


def roof(m,y,stacked,topzone):
    top = 149.65
    # Transverse pressed seams are subtly bevelled on the roof. Small radius
    # differences prevent z fighting with the side cap and lifting sockets.
    pitch = 448/10
    xs = [-233.55,-232.75,-226.,-224.63,-224.]
    relief = [.69,1.14,.92,.57,.65]
    for i in range(10):
        left = -224.+i*pitch
        xs += [left+1.06,left+2.25,left+3.1,left+pitch-2.,left+pitch-.87,left+pitch]
        relief += [1.32,1.34,.99,1.,.51,.64]
    xs += [226.,232.75,233.55]
    relief += [.93,1.06,.68]
    gy = [-y,-y+.9,-y+2.2,-y+3.,-y+4.,-y+9.,-21.,11.,38.,y-9.,y-4.,y-3.,y-2.2,y-.9,y]
    shape = np.array([.74,1.14,1.16,.65,.78,.96,1.01,1.,.99,.98,.79,.64,1.07,1.15,.72])
    gx,sy = xs,gy
    contact = 1.
    # Keep the transverse supports at the old shadow extents. They carry
    # the edge relief and preserve the original roof triangulation.
    if not stacked and not topzone and m.sun[1]>0:
        shadow = (np.array([264.+234.-408.,131.-65.])
                  - m.sun[:2]*(596.-448.)/m.sun[2])
        gx = sorted(xs+[shadow[0]+u for u in (-8.,-3.,3.,8.)])
        sy = sorted(gy+[shadow[1]+u for u in (-8.,-3.,3.,8.)])
    a,b = np.meshgrid(gx,sy)
    factor = np.interp(b,gy,shape)*np.interp(a,xs,relief)
    pts = np.stack((a,b,top+.51*(factor-1)),axis=2)
    if not stacked and not topzone:
        dist = np.hypot(np.maximum(a-90.,0.),66.-b)
        contact = 1.-.28*np.exp(-dist/12.)
    if stacked:
        contact = 1.-.31*np.exp(-np.maximum(a-218.,0.)/8.)
    # Reflected skylight on a satin deck, soft room for the narrow folded
    # panel edges to catch direct light even at a low camera angle.
    sheen = .95 + .10*np.exp(-((a+.62*b+134.)/95.)**2)
    m.paint.enamel(m,'deck',1,pts,Z,factor*sheen*contact)
    m.plate(TITANIUM,-1,2,[-233.55,-y,-.73],[233.55,y,0],.73)


def sides(m,y,stacked,top):
    # The long wall is a series of pressed flutes with soft contact shading
    # above the lower rail and a thin mounting channel at each end.
    xs = [-233.55,-232.,-229.,-225.,-224.]
    thickness = [-.02,0,0,0,0]
    tone = [.8,1.18,1.,.87,.76]
    for start in np.arange(-224,224,28):
        xs += [start+i for i in (2.9,5.25,6.6,20.8,22.4,25.1,28.)]
        thickness += [0,.50,.53,.53,.50,0,0]
        tone += [.73,.97,1.07,1.06,1.15,.84,.76]
    xs += [225.,229.,232.,233.55]
    thickness += [0,0,0,-.02]
    tone += [.87,1.,1.18,.8]
    for side in [-1,1]:
        h = [5.,6.,8.5,13.,31.,35.,44.,66.,88.,123.,137.,141.5,143.5,144.]
        level = [.6,.73,.92,.97,.99,1.,1.,1.,1.,.99,.98,.89,.73,.64]
        a,c = np.meshgrid(xs,h)
        depth = np.broadcast_to(thickness,a.shape)
        pts = np.stack((a,side*(y+depth),c),axis=2)
        gain = np.array(level)[:,None]*tone
        if stacked:
            gain = gain * (.76 + .24*np.clip((144.-c)/42.,0,1))
        if not top:
            gain = gain * (1.-.36*np.exp(-np.maximum(c-31.,0.)/7.))
        elif side<0:
            # Lower deck wraps the side of the upper freight unit.
            gain = gain * (1.-.23*np.exp(-c/22.)*np.clip((a+100.)/36.,0.,1.))
        m.paint.enamel(m,'side',side,pts[:,::-side],Y*side,gain[:,::-side])
        for color,z0,z1,t in [(LIME,-.73,5.1,1.),(INOX,143.95,149.65,1.1)]:
            m.box(color,[-233.55,side*y-.27,z0],[233.55,side*y+.27,z1],t,omit=(1,-side))
        for x in [-233.55,227.55]:
            m.box(INOX,[x,side*y-.21,4.9],[x+6,side*y+.21,144.1],.96,omit=(1,-side))


def glazed(m,side,lo,hi):
    # A lit edge behind the glass, a dark base rail and the soft diagonal
    # reflection of a white canopy. The strips sit behind real metal locks.
    h = [6.8,7.8,9.3,14.,19.,25.,32.,41.,51.,60.,70.,80.,90.,100.,110.,120.,126.,132.,137.,139.,141.,142.65]
    w = np.linspace(lo,hi,16)
    w = np.r_[lo,lo+.82,lo+1.6,w[1:-1],hi-1.6,hi-.82,hi]
    x,z = np.meshgrid(w,h)
    pts = np.stack((np.full_like(x,side*233.76),x,z),axis=2)
    t = np.minimum(x-lo,hi-x)
    b = np.minimum(z-6.8,142.65-z)
    tone = .385 + .26 * (z-6.8)/136. + .06*np.cos(x/10.)
    tone += .22*np.exp(-((z-133.)/9.)**2)
    tone += .069*np.exp(-((.36*x + z-65.)/11.)**2)
    tone += .15*np.exp(-((t-.8)/.52)**2)
    tone *= .65 + .35*np.clip(t/5.,0.,1.)
    tone *= .55 + .45*np.clip(b/8.,0.,1.)
    m.grid(GLASS,pts[:,::side],side*X,tone[:,::side])


def door(m,side,y,lit):
    # End faces are built outward on the longitudinal axis. All distances in
    # this function are in local Source units, including true raised catches.
    def rect(color,x1,x2,y1,y2,z1,z2,gain=1):
        a,b = sorted((side*x1,side*x2))
        m.box(color,[a,y1,z1],[b,y2,z2],gain,omit=(0,-side))
    rect(SEAL,232.9,233.51,-y,y,-.73,149.65)
    for lo,hi in [(-y+6.,-.86),(.86,y-6.)]:
        if lit:
            glazed(m,side,lo,hi)
            continue
        w = [lo,lo+.85,lo+2,lo+5.,hi-5.,hi-2.,hi-.85,hi]
        h = [6.8,7.8,9.3,13.,31.,87.,127.,138.,140.,142.,142.65]
        x,z = np.meshgrid(w,h)
        pts = np.stack((np.full_like(x,side*233.76),x,z),axis=2)
        gain = np.outer([.53,.81,.91,.95,.98,1.04,1.01,.95,.86,.65,.54],
                        [.69,1.06,.96,1.02,1.03,.96,1.06,.69])
        m.paint.enamel(m,'door',side,pts[:,::side],side*X,gain[:,::side])
    rect(LIME,233.4,234.03,-y,y,-.73,5.9)
    rect(INOX,233.4,234.03,-y,y,143.65,149.65)
    for d in (-1,1):
        cy = d*(y-2.7)
        rect(INOX,233.39,234.12,cy-2.7,cy+2.7,5.8,143.8)
        r = d*(y-5.3)
        for z in [2.77,146.58]:
            rect(LIME,222.,234.54,r-5.85,r+5.85,z-3.65,z+3.65,1.09)
            rect(SEAL,234.5,234.75,r-1.86,r+1.86,z-1.05,z+1.05)
            if z > 100:
                # Cast-metal lifting socket with a dark core.
                m.cylinder(SEAL,[side*228.,r,150.13],Z,[(0,1.95,1.),(.24,1.7,.98),(.26,.06,.58)],n=10)
        for z in [18.,74.,131.]:
            r = d*(y-7)
            rect(TITANIUM,233.75,234.45,r-4.1,r+4.1,z-1.62,z+1.62)
            rect(INOX,234.25,235.04,r-1.,r+1.,z-2.45,z+2.45)
    for cy in [-41.,-10.,10.,41.]:
        for z in (8,140):
            rect(TITANIUM,233.7,235.56,cy-2.5,cy+2.5,z-2.69,z+2.69,.86)
        # Off-axis blue shadow and soft inner edge behind every locking rod.
        lit_by_sun = side*m.sun[0]>0
        offset = (-1.35*m.sun[1]/abs(m.sun[0])) if lit_by_sun else 0
        width = 1.65 if lit_by_sun else 1.32
        rect(SEAL if lit else SHADE,233.66,233.94,cy+offset-width,cy+offset+width,9.,139.,.86)
        m.cylinder(INOX,[side*235.12,cy,0],Z,
                   [(7.,1.18,.53),(11.,1.18,.89),(14.,1.09,1.05),(134.,1.09,1.05),
                    (138.,1.18,.88),(142.,1.18,.51)], n=12,spec=.38)
        for z in [26.,121.]:
            rect(TITANIUM,233.73,234.56,cy-3.,cy+3.,z-1.37,z+1.37)
            m.cylinder(INOX,[side*235.12,cy,z],Z,[(-1.5,1.11,.7),(-1.3,1.49,.95),(1.3,1.49,1.),(1.7,1.1,1.1)],n=8)
            for u in (-2.32,2.32):
                rect(INOX,234.46,234.98,cy+u-.42,cy+u+.42,z-.45,z+.45,1.12)
        tilt = np.sign(cy)
        latch = 58. if abs(cy)>20. else 79.
        tip = cy+tilt*11.5
        rect(SEAL,233.81,234.57,tip-1.66,tip+1.66,latch-3.,latch+3.)
        rect(TITANIUM,234.3,235.63,tip-1.25,tip+1.25,latch-2.61,latch+2.61,1.12)
        rect(INOX,235.1,236.61,min(cy,tip)-1.,max(cy,tip)+1.,latch-.96,latch+.96,1.07)
        rect(TITANIUM,235.76,236.86,cy-1.55,cy+1.55,latch-2.,latch+2.)


def freight(name,prop,scene,base=False,top=False):
    m = Sculpt(name,prop[4])
    m.paint=Livery(name,prop,scene,base,top)
    y = 64.97 if top else 64.62
    sides(m,y,base,top)
    roof(m,y,base,top)
    for d in (-1,1):
        door(m,d,y,d<0 and (top or base))
    m.paint.save()
    return m.mesh


def drum(name,yaw):
    m = Sculpt(name,yaw)
    z = np.zeros(3)
    def skin(color,rings, gain=1.):
        m.cylinder(color,z,Z,rings,gain,n=36)
    skin(CERAMIC,[(.2,22.,.58),(2.,24.,.82),(6.,24.,.94),(62.,24.,1.02),(75.,24.,.85),(79.,24.,.72)])
    skin(LIME,[(60.,24.1,.95),(64.,24.1,.98)])
    for h in (1.7,26.,54.,77.):
        skin(INOX,[(h-1.6,24.,.66),(h-1.,24.65,.88),(h,24.8,1.1),(h+1.,24.78,1.26),(h+1.55,24.,1.05)])
    def lid(center,profile,n=36):
        t = np.linspace(0,2*np.pi,n+1)
        radial = np.cos(t[:,None])*X+np.sin(t[:,None])*Y
        r,h,value = np.array(profile).T[:,:,None]
        pts = center + h[...,None]*Z + r[...,None]*radial
        gain = value*(.98+.09*np.cos(2*t+.45)+.03*np.sin(4*t))
        m.grid(INOX,pts,Z,gain,loop=True)
    lid(z,[(24.,78.5,.87),(24.4,79.,1.05),(23.9,79.7,1.12),(23.,79.7,1.03),(22.5,78.5,.53),
           (21.,78.37,.78),(19.,78.59,.88),(18.,78.65,.94),(4.,78.87,.89),(.005,78.87,.89)])
    for sign,rad in [(-1,2.87),(1,1.65)]:
        p = np.array([sign*13.,sign*6.,78.4])
        lid(p,[(rad+.7,0.,.6),(rad,.5,.61),(rad,1.8,.85),(rad-.6,2.,1.18),
               (rad-.74,1.6,.68),(.015,1.6,.68)],n=12)
    return m.mesh


def footprint(p,local):
    pitch,yaw,roll = np.deg2rad(p[3:6])
    sp,sy,sr = np.sin([pitch,yaw,roll])
    cp,cy,cr = np.cos([pitch,yaw,roll])
    matrix = np.array([[cp*cy,sp*sr*cy-cr*sy,sp*cr*cy+sr*sy],
                       [cp*sy,sp*sr*sy+cr*cy,sp*cr*sy-sr*cy],
                       [-sp,cp*sr,cp*cr]])
    return np.array(local)@matrix.T + p[:3]


def shadows(props):
    tris = []
    for i in CARS+DRUMS:
        p = props[i]
        if i in DRUMS:
            t = np.linspace(0, 2*np.pi, 17)[:-1]
            floor = (np.cos(t[:,None])*X+np.sin(t[:,None])*Y)*24.5
            roof = floor + 79.6*Z
        else:
            floor = np.array([[-234,-65,-.75],[234,-65,-.75],[234,65,-.75],[-234,65,-.75]])
            roof = floor + 150.4*Z
        a = footprint(p,floor)
        b = footprint(p,roof)
        for j in range(len(a)):
            tris.extend([[a[j-1],a[j],b[j]],[a[j-1],b[j],b[j-1]]])
        for j in range(1,len(a)-1):
            tris.extend([[a[0],a[j+1],a[j]],[b[0],b[j],b[j+1]]])
    np.save(ROOT/'casters.npy',np.asarray(tris,'<f'))
    print('Shadow caster triangles',len(tris))


def build():
    import middle
    from room import Atlas
    vmap = VMap()
    _,names,leaf_table,_,raw = vmap.parse_props()
    props = list(PROP.iter_unpack(raw))
    for i in CARS+FAR:
        rec = props[i]
        assert names[rec[6]].endswith('/train_flatcar_container.mdl')
        assert rec[9] == (6 if i in CARS else 0)
    for i in DRUMS+OFFICE:
        assert props[i][9]==0
    shadows(props)
    survey=Atlas(vmap)
    scene=middle.daylight.geometry(survey,middle.surfaces_for(survey))
    path = ROOT/'tf'
    shutil.copyfile(ROOT.parent/'kit/gameinfo.txt', path/'gameinfo.txt')
    colors()
    models = {}
    unique = []
    replacements = {i:'hide' for i in OFFICE+FAR}
    for i in CARS+DRUMS:
        p = props[i]
        name = f'mc_{i}'
        if i in DRUMS:
            kind = 'a' if i in (784,1302) else 'b'
            name = 'mc_drum_'+kind
            if name not in models:
                models[name] = drum(name,p[4])
        else:
            models[name] = freight(name,p,scene,base=i in (518,1306),top=i in (732,1309))
        if i not in CARS:
            replacements[i] = name
        else:
            # Place independent non-solid shells. Their BSP leaves must cover
            # the world bounds after yaw, not just the unrotated MDL bounds.
            loc = np.array(models[name].pos)[:,[1,0,2]]*[-1,1,1]
            world = footprint(p,loc)
            lo,hi = world.min(0),world.max(0)
            low,high = np.round([lo-p[:3],hi-p[:3]],4)
            source = set(leaf_table[p[7]:p[7]+p[8]])
            visible = set(prop_leaves(vmap,low+p[:3],high+p[:3]))
            assert source and source == visible, (name,source,visible)
            unique.append([name,p[:3],p[3:6],low.tolist(),high.tolist()])
    for name,m in models.items():
        geom=m.finish()
        compile_one(name)
        mdl = f'models/greenline/{name}.mdl'
        skins,bounds = check_mdl(mdl,lambda f:(path/f).read_bytes(),lambda f:(path/f).exists())
        verts = np.array(m.pos)[:,[1,0,2]]*[-1,1,1]
        assert skins==1 and np.max(np.abs(bounds-[verts.min(0),verts.max(0)]))<.32, bounds
        print(name,geom['n'],'triangles',bounds.round(2).tolist(),flush=True)
    tex = path/f'materials/models/greenline/{PALETTE}.vtf'
    check_vtf(tex.read_bytes(),str(tex))
    (ROOT/'unique.json').write_text(json.dumps(unique,indent=2)+'\n')
    (ROOT/'replacements.json').write_text(json.dumps(replacements,indent=2)+'\n')


if __name__ == '__main__':
    build()
