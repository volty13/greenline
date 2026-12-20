"""Recessed, glazed bamboo rooms on the outdoor court of Process F12.

Run survey.py then build.py in this directory with ../kit/python-portable/python.exe -B.
The first 4u of the room coincide with the stock window cut, followed by
a sealed reveal, planting and backlight. Nothing is added to the clip hull.
"""
import sys, math, json, random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0,str(Path(__file__).parent.resolve()))
from survey import WINDOWS, rotation, VMap, hidden_faces, miter
from props import prop_leaves
from mesh import Mesh, compile_one
from textiles import uv, gauss, color, sat, sm, mix, write_model_texture
from validation.assets import check_mdl, check_vtf

ORIGIN_OFFSET=4.
V=lambda *args:np.array(args,float)
Z=V(0,0,1)
Y=V(0,1,0)

# An 8 px gap between patches keeps neighboring shades separate in small mips.
PATCH={'mw_wing':(8,8,1008,200), 'mw_return':(8,224,1008,173),
       'mw_skylight':(8,416,420,120), 'mw_terrace':(450,416,566,188),
       'mw_house':(8,625,520,164), 'mw_wrap':(550,625,466,206),
       'mw_oriel_a':(8,851,154,165),'mw_oriel_b':(180,851,154,165),
       'mw_oriel_c':(350,851,154,165),'mw_wing_far':(520,851,496,165)}
ATLAS=np.zeros((1024,1024,3),dtype='f')

# Positions along a gallery and fraction of the recess behind the glass.
# The two long rooms flank the observatory. The return and terrace are
# continuous through the wide bevel. The light projecting bay stays clear.
PLANTS={
    'mw_wing':[(.25,.182,3),(.734,.268,4)],
    'mw_wing_far':[(.225,.47,3),(.72,.24,4)],
    'mw_terrace':[(.306,.33,4)],
    'mw_skylight':[],
    'mw_return':[(.382,.53,3),(.777,.30,4)],
    'mw_house':[(.565,.32,3)],
    'mw_wrap':[],
    'mw_oriel_a':[],
    'mw_oriel_b':[(.46,.25,3)],
    'mw_oriel_c':[],
}

OPEN_LEFT={'mw_terrace','mw_wrap','mw_oriel_a','mw_oriel_b','mw_oriel_c'}
OPEN_RIGHT={'mw_return','mw_wrap','mw_terrace','mw_oriel_a','mw_oriel_b'}

# One row in each gallery. A single diffuser spans the three-sided bay,
# leaving the narrower returns and the distant skylight indirectly lit.
LIGHTS={
    'mw_wing':(.87,1.,.92),'mw_wing_far':(.95,.86,1.),
    'mw_return':(1.,.92,.88),'mw_terrace':(.89,.97),
    'mw_house':(.90,),'mw_oriel_b':(.83,),'mw_wrap':(.90,),
}

def backlight(bay):
    """Project the actual leaves and stems onto a continuous wall painting."""
    i,j,nx,ny=PATCH[bay.label]
    source=Image.new('L',(nx*2,ny*2))
    draw=ImageDraw.Draw(source)
    for poly in bay.cast:
        # Diffuse upper court light enters from camera left.
        u,d,z=poly.T
        sx=(u+.21*(bay.depth-d))*(2*nx/bay.w)
        sy=(bay.h-z+.28*(bay.depth-d))*(2*ny/bay.h)
        draw.polygon(list(zip(sx,sy)),fill=255)
    blur=float(3.2*nx/bay.w)
    def shade(s):
        soft=source.filter(ImageFilter.GaussianBlur(radius=blur*s))
        return np.asarray(soft.resize((nx,ny),Image.Resampling.BOX),dtype='f')/255.
    shadow=shade(1)*.18+shade(3)*.085
    u,v=uv(nx,ny)
    x=(u*bay.bays)%1.
    # Soft downlight pools, individual panel reveals, perimeter falloff and
    # a continuous shadow gap above the floor kick.
    a=color(v,[(0,[95,120,23]),(.078,[177,204,26]),(.34,[199,225,34]),
               (.69,[188,216,30]),(.88,[149,179,24]),(1,[56,80,11])])
    for cell,gain in enumerate(bay.lights):
        dx=(u-(cell+.5)/len(bay.lights))*bay.w
        wash=gauss(dx/(bay.depth*(.60+.56*v)))*gauss((v-.18)/.47)
        a+=(wash*gain)[...,None]*[49.,38.,41.]
    a-=gauss(np.minimum(x,1.-x)/.004)[...,None]*[32.,32.,13.]
    a+=gauss((x-.011)/.004)[...,None]*[19.,20.,9.]
    drop=.20*gauss(np.minimum(u,1.-u)*bay.w/(bay.h*.14))
    for pos in bay.posts:
        drop+=.30*gauss((u-pos)*bay.w/19.)
    a*=(1.-shadow-drop)[...,None]*[1.055,1.085,1.12]
    a=mix(a,(79,136,135),sat(drop)*.72)
    ATLAS[j-6:j+ny+6,i-6:i+nx+6]=np.pad(a,((6,6),(6,6),(0,0)),mode='edge')

def materials():
    def opaque(name, data):
        write_model_texture(name,data,clamp=True)
    # A lookup ramp for local occlusion, white flanges and an anodized finish.
    x,y=uv(256,64)
    base=x[...,None]*np.ones(3)*255
    opaque('mw_metal', base+(y[...,None]-.5)*[8.,-13.,-52.])
    x,y=uv(256,256)
    b=color(y,[(0,[46,72,33]),(.28,[139,177,52]),(.9,[119,152,45]),(1,[62,86,26])])
    edge=.58+.42*np.sin(x*np.pi)-.13*gauss((x-.525)/.005)+.11*gauss((x-.531)/.003)
    opaque('mw_cheek',mix(b*edge[...,None],(52,119,125),.62*gauss(x/.32)))
    b=color(y,[(0,[66,86,12]),(.22,[103,125,24]),(.5,[97,115,22]),(.77,[94,110,24]),(1,[49,79,51])])
    # Each light occupies a continuous ceiling panel. Both edges return to
    # identical ambient values, also used in the indirect-lit corner bays.
    led=gauss((x-.5)/.28)*gauss((y-.53)/.22)
    led*=sm(0.,.26,np.minimum(x,1.-x))
    b+=led[...,None]*[104.,107.,59.]
    opaque('mw_lid',b)
    b=color(y,[(0,[78,106,38]),(.23,[148,175,71]),(.6,[203,217,104]),(1,[108,145,116])])
    b+=.27*led[...,None]*[111.,104.,48.]
    b-=gauss(np.minimum(x,1-x)/.004)[...,None]*[30.,29.,17.]
    b-=gauss((y-.54)/.005)[...,None]*[18.,17.,9.]
    opaque('mw_floor',b)
    b=color(y,[(0,[228,217,162]),(.19,[255,250,218]),(.6,[255,254,232]),
               (.88,[255,249,212]),(1,[230,221,166])])
    write_model_texture('mw_strip',b*(.82+.18*x[...,None]),
                        plus={'$color2':'[1.12 1.09 1.0]'},clamp=True)
    # The pane has low green absorption, a fine edge glint, an angled
    # reflection and an actual reflection map which follows camera yaw.
    panes=[]
    for edge in (.0,.43,.81,1.):
        side=np.minimum(x,1-x)
        reflection=sm(.12,.138,x+y*.51)*sm(.63,.61,x+y*.51)*sm(.85,.06,y)
        shine=gauss((side-.035)/.006)+.49*gauss((side-.063)/.004)
        shine+=.26*gauss((y-.108-.012*x)/.005)
        rim=sat(gauss(side/.067)*.84+gauss(y/.16)*.57+gauss((1-y)/.08)*.43)
        cyan=sat((.38+.62*gauss(x/.64))*edge+rim*.59)
        tint=mix((184,228,27),(34,126,133),cyan)
        tint=mix(tint,(225,252,238),sat(.4*reflection+.91*shine))
        alpha=29.+64.*rim+42.*reflection+68.*shine+64.*cyan
        panes.append(np.dstack((tint,alpha)))
    tex=np.hstack(panes)
    write_model_texture('mw_pane',tex,plus={'$translucent':1,'$envmap':'greenline/gl_atrium',
                        '$envmaptint':'[.14 .17 .15]'},clamp=True)

class Bay:
    def __init__(self,label,w,h,depth,n,seed):
        self.label=label
        self.w,self.h,self.depth,self.n=w,h,depth,n
        self.shell=Mesh(label)
        self.glass=Mesh(label+'_lens')
        self.r=random.Random(seed)
        self.offset=V(-w/2,ORIGIN_OFFSET,-h/2)
        self.house=label=='mw_house'
        self.rim=4.5 if h>90 else 2.9
        self.cast=[]
        self.bays=max(1,int(round(w/151.)))
        self.lights=LIGHTS.get(label,())
        self.posts={'mw_wing':(.4,.8),'mw_wing_far':(.2,.6),
                    'mw_terrace':(2/3,),'mw_return':(.4,.8),'mw_wrap':(.5,)}.get(label,())

    def grid(self,mat,p,uv,glass=False):
        if mat in ('gd_culm','gd_blade'):
            p=np.asarray(p)
            for a,b in zip(p,p[1:]):
                for l in range(len(a)-1):
                    self.cast.append(np.array([a[l],a[l+1],b[l+1],b[l]]))
        p=miter(p,self.label,self.w)
        (self.glass if glass else self.shell).grid(mat,p+self.offset,uv)

    def sheet(self,mat,p,u=(0,1),v=(1,0),glass=False):
        self.grid(mat,p,np.stack(np.meshgrid(u,v),axis=-1),glass)

    def box(self,a,b,tone=145,tint=.5):
        x,y,z=a
        u,v,w=b
        assert x<u and y<v and z<w
        corners=np.array([(i,j,k) for k in (z,w) for j in (y,v) for i in (x,u)])
        # front, left, right, back, foot, head
        faces=[[0,1,4,5],[2,0,6,4],[1,3,5,7],[3,2,7,6],[2,3,0,1],[4,5,6,7]]
        for corn,rate in zip(faces,[1.,.79,.65,.59,.56,1.15]):
            p=corners[corn].reshape(2,2,3)
            light=min(1.,tone*rate/255.)
            self.sheet('mw_metal',p,(light,light-.022),(tint+.03,tint-.03))

    def ceiling(self,top):
        """A continuous soffit with shallow, bevelled diffuser apertures."""
        d=self.depth
        if not self.lights:
            self.sheet('mw_lid',[[(x,y,top) for x in (0.,self.w)] for y in (3.,d)],(.01,.02))
            return
        span=self.w/len(self.lights)
        size=min(1.,self.h/103.)
        half=min(46.*size,.22*span)
        y=3.+(d-3.)*.47
        s,t=y-8.3*size,y+8.3*size
        for i,gain in enumerate(self.lights):
            x=(i+.5)*span
            xs=(i*span,x-half,x+half,(i+1)*span)
            ys=(3.,s,t,d)
            for col,(a,b) in enumerate(zip(xs,xs[1:])):
                for row,(c,e) in enumerate(zip(ys,ys[1:])):
                    if col==row==1:continue
                    p=[[(u,v,top) for u in (a,b)] for v in (c,e)]
                    self.sheet('mw_lid',p,(a/span-i,b/span-i),((d-c)/(d-3.),(d-e)/(d-3.)))
            # A single luminous face is surrounded only at its perimeter by
            # a sloped reveal. No frame or coplanar surface crosses the glass.
            inset=1.35*size
            corner=np.array([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]])
            rim=corner*[half,8.3*size,0]+[x,y,top]
            glow=rim-corner*inset+Z*.46*size
            for j in range(4):
                k=(j+1)%4
                self.sheet('mw_metal',[rim[[j,k]],glow[[j,k]]],(.30,.30),(.73,.73))
            self.sheet('mw_strip',glow[[0,1,3,2]].reshape(2,2,3),(gain-.01,gain))

    def interior(self):
        w,h,d,r=self.w,self.h,self.depth,self.rim
        stepped=self.label=='mw_wing'
        top=h-r+.12
        floor=r-.12
        rise=53. if stepped else floor
        # Open corners at the terrace and projecting bay let the camera
        # follow one gallery past multiple panes. End walls close the run.
        for x,opened in ((r-.2,self.label in OPEN_LEFT),(w-r+.2,self.label in OPEN_RIGHT)):
            if opened:continue
            spans=[(3.,d,floor-.2)]
            if stepped:spans=[(3.,58.,floor-.2),(58.,d,52.92)]
            for a,b,lo in spans:
                self.sheet('mw_cheek',[[(x,y,z) for y in (a,b)] for z in (lo,top+.35)],
                           ((a-3)/(d-3),(b-3)/(d-3)))
        # Step over the live passage at x1280. All model vertices lie either
        # in front of the passage or above its true ceiling at z960.
        if stepped:
            self.sheet('mw_cheek',[[(x,58.,z) for x in (0.,w)] for z in (floor-.1,rise+.07)])
            self.box((.45,55.25,50.4),(w-.45,58.4,53.35),181,.92)
            self.box((.8,56.2,47.5),(w-.8,58.15,50.25),73,.96)
        i,j,nx,ny=PATCH[self.label]
        self.sheet('mw_well', [[(x,d,z) for x in (0.,w)] for z in (rise-.1,top+.12)],
                   (i/1024,(i+nx)/1024),((j+ny)/1024,j/1024))
        # The ceiling and floor remain contiguous at the miter lines.
        self.ceiling(top)
        for cell in range(self.bays):
            x0,x1=w*cell/self.bays,w*(cell+1)/self.bays
            spans=[(3.,58.,floor),(58.,d,rise)] if stepped else [(3.,d,floor)]
            for a,b,z in spans:
                self.sheet('mw_floor',[[(x,y,z) for x in (x0,x1)] for y in (a,b)])
        # An anodized kick, small toe shadow and stepped structural returns
        # over a lime wall. The far surfaces remain lit between the sparse plants.
        kt=min(h/100.,1.)
        self.box((.38,d-3.1,rise),(w-.38,d-.53,rise+4.5*kt),92,.86)
        self.box((.52,d-3.5,rise+4.5*kt),(w-.52,d-.53,rise+5.25*kt),192,.94)
        for pos in self.posts:
            x=w*pos
            self.box((x-8.,d-18.,rise-.06),(x+8.,d+.06,top+.05),134,.92)
            self.box((x-6.,d-18.47,rise+.27),(x+6.,d-17.70,top-.24),179,.96)
            self.box((x+4.8,d-18.83,rise+.57),(x+5.68,d-18.25,top-.55),217,.87)
        for i,(fraction,yfraction,num) in enumerate(PLANTS[self.label]):
            center=fraction*w
            depth=d*yfraction
            pl=min(w*.21,h*.209,32.)
            yd=12. if self.house else 14.
            z=r+h*.063
            self.box((center-pl,depth-yd,floor-.06),(center+pl,depth+yd,z),179,.81)
            self.box((center-pl+.6,depth-yd+.54,z-.11),
                     (center+pl-.6,depth+yd-.54,z+.42),52,.84)
            self.grove(center,pl,z+.22,depth,num)
        backlight(self)

    def frame(self):
        w,h,d,n,r=self.w,self.h,self.depth,self.n,self.rim
        g=1.95 if self.house else -.54
        lip=-1.24 if h<90 else -2.12
        cap=1.85 if h<90 else 3.2
        # Recessed bed of insulation around the glass. The thin outer edge
        # laps the wall just enough to avoid gaps at high viewing angles.
        for a,b in [(-.32,r),(w-r,w+.32)]:
            self.box((a,lip,r),(b,5.,h-r),89,.62)
        for a,b in [(-.32,r),(h-r,h+.32)]:
            self.box((-.32,lip,a),(w+.32,5.,b),102,.62)
        self.box((-.35,lip-.81,-.43),(w+.35,lip+.08,.31*r),200)
        self.box((-.35,lip-.61,h-.31*r),(w+.35,lip+.08,h+.37),171)
        self.interior()
        divisions=np.linspace(r-.11,w-r+.11,n+1)
        # Cover the full width of the gasket, including the small change in
        # return angle at the sides of the projecting three-facet window.
        divisions[0]=r-.78
        divisions[-1]=w-r+.78
        for i,(a,b) in enumerate(zip(divisions,divisions[1:])):
            # Cooler refraction toward the end panes. Wide core panes stay
            # clear enough to see through the angled glass into the next bay.
            rev=i>=n*.5
            k=min(i,n-1-i)
            strip=2 if k==0 else (1 if k==1 and n>5 else 0)
            if n==2:strip=1 if i==0 else 0
            if self.label in ('mw_wrap','mw_oriel_b'):strip=0
            if self.label=='mw_skylight':strip=3 if not k else 2
            span=(np.array((.01,.99))+strip)*.25
            self.sheet('mw_pane',[[(x,g,z) for x in (a,b)] for z in (r-.07,h-r+.07)],
                       span[::-1] if rev else span,glass=True)
            if i:
                # graphite extrusions with narrow white catches and side returns
                self.box((a-cap*.57,lip,r-.12),(a+cap*.57,4.4,h-r+.12),62,.68)
                self.box((a-cap*.32,lip-.23,r+.05),(a+cap*.37,lip+.07,h-r-.05),99,.51)
                self.box((a+cap*.24,lip-.28,r+.08),(a+cap*.35,lip-.22,h-r-.08),199)

    def grove(self,center,extent,z0,depth,count):
        """Culms, lateral shoots and folded individual blades are real meshes."""
        R=self.r
        ceil=self.h-self.rim-3.
        dh=ceil-z0
        scale=min(1.13,dh/94.)
        for j in range(count):
            offset=(j/(count-1)-.5)
            x=center+extent*(offset*1.1+R.uniform(-.085,.085))
            y=depth+R.uniform(-7.,7.)
            lean=R.uniform(-.15,.15)*extent
            radius=R.uniform(.86,1.42)*scale*(1.4 if self.house else 1.)
            height=dh*R.uniform(.71,.97)
            k=max(4,round(height/(16.*scale)))
            q=np.linspace(0,1,k+1)
            q[1:-1]+=np.array([R.uniform(-.11,.11)/k for _ in range(k-1)])
            axis=np.array([V(x+lean*t+1.6*scale*math.sin(4*t),y+scale*math.sin(7*t),z0+t*height) for t in q])
            angle=np.linspace(0,2*math.pi,7)
            ring=np.stack([np.cos(angle),-np.sin(angle),0*angle],axis=-1)
            for l,(a,b) in enumerate(zip(axis,axis[1:])):
                r=radius*(1.-q[l]*.49)
                pos=np.array([a+t*(b-a)+ring*r*rr for t,rr in [(0,1.14),(.113,1.),(1.,.96)]])
                row=R.choice((1,1,2,2,3,4))
                uv=np.stack(np.meshgrid(np.linspace(.01,.99,7),(row+np.array((.975,.832,.035)))/8),-1)
                self.grid('gd_culm',pos,uv)
            for l in range(2,k+1):
                if l!=k and R.random()>.67:continue
                sign=(-1)**(j+l)
                a=axis[l]
                dx=sign*min(extent*.53,R.uniform(9.,23.)*scale)
                reach=V(dx,R.uniform(-3.,3.),min(R.uniform(1.,8.)*scale,ceil-a[2]))
                bow=R.uniform(.8,2.1)*scale
                def twig(t):
                    return a+reach*t+min(bow*4.*t*(1.-t),ceil-a[2]-reach[2]*t)*Z
                uv=np.stack(np.meshgrid([.21,.34],np.linspace(.36,.26,4)),axis=-1)
                self.grid('gd_culm',np.array([[twig(t)+s*.23*(1.-.77*t)*scale*Z for s in (-1,1)]
                                       for t in np.linspace(0.,1.,4)]),uv)
                for leaf in range(7):
                    o=twig(R.uniform(.12,.22)+leaf*.127)
                    phase=R.uniform(.28,1.15)*(-1)**leaf-.32
                    length=scale*R.uniform(8.6,16.3)
                    vector=V(sign*math.cos(phase)*length,R.uniform(-4.1,4.1),math.sin(phase)*length)
                    wide=V(-math.sin(phase),R.uniform(-.68,.68),sign*math.cos(phase))
                    t=np.array([0.,.39,.72,1.])
                    arc=o+t[:,None]*vector+R.uniform(1.,3.)*scale*(4.*t*(1.-t))[:,None]*Z
                    breadth=length*R.uniform(.088,.152)*np.array([.055,1.,.59,.04])
                    profile=np.array([-wide,-Y*.36,wide])
                    blade=arc[:,None,:]+breadth[:,None,None]*profile
                    blade=np.clip(blade,[self.rim+.3,6.,z0],[self.w-self.rim-.3,self.depth-1.,ceil+.4])
                    tone=R.choice((0,0,1,1,1,2,3,4))
                    uv=np.stack(np.meshgrid([.015,.5,.985],(tone+.955-.91*t)/8.),axis=-1)
                    self.grid('gd_blade',blade,uv)
            # Low, sparse shoots growing in front of the thicker stems.
            origin=V(x,depth-6.,z0-.15)
            for j in range(7):
                a=j*2.35
                tip=origin+V(math.cos(a)*7.,math.sin(a)*3.2,R.uniform(2.,10.))*scale
                middle=(origin+tip)*.5+Z*3.*scale
                wide=V(.72,-.3,-math.cos(a)*.56)*scale
                blade=np.array([[p-width*wide,p+width*wide] for p,width in ((origin,.06),(middle,1.),(tip,.03))])
                uv=np.stack(np.meshgrid([.06,.94],(R.choice((1,2,3,4))+np.array([.94,.5,.06]))/8.),-1)
                self.grid('gd_blade',blade,uv)

def share_visibility(entries):
    """Keep connected walls, glass and interiors visible in the same BSP leaves.

    Only the leaf assignment uses these bounds. Compiled model extents, origins,
    and collision stay untouched. The return is defined on the opposite side.
    """
    rooms={}
    for row in entries:
        name=row[0].removesuffix('_lens')
        group='gallery' if name in OPEN_LEFT|OPEN_RIGHT else name
        sign=-1 if name=='mw_return' else 1
        mirror=np.array([sign,sign,1])
        bounds=(np.array(row[3:])+row[1])*mirror
        rooms.setdefault(group,[]).append((row,mirror,bounds))
    for room in rooms.values():
        bounds=np.concatenate([b for _,_,b in room])
        envelope=np.array([bounds.min(axis=0),bounds.max(axis=0)])
        for row,mirror,_ in room:
            row[3:]=np.sort(envelope*mirror-row[1],axis=0).tolist()

def build():
    assert Path.cwd()==Path(__file__).parent.resolve(), 'Run from Greenline/midwindows'
    materials()
    vm=VMap()
    assert json.loads(Path('hidden.json').read_text())==hidden_faces(vm)
    built={}
    entries=[]
    lookup=lambda f:next(folder/f for folder in (Path('tf'),Path('../garden/tf')) if (folder/f).is_file())
    for seed,(name,origin,yaw,w,h,depth,n) in enumerate(WINDOWS):
        if name not in built:
            bay=Bay(name,w,h,depth,n,seed+310)
            bay.frame()
            built[name]=[]
            for m in (bay.shell,bay.glass):
                s=m.finish()
                compile_one(m.name)
                _,bounds=check_mdl('models/greenline/'+m.name+'.mdl',lambda k:lookup(k).read_bytes(),lambda k:lookup(k).is_file())
                c=np.stack((s['lo'],s['hi']))@rotation(90).T
                b=np.stack((np.minimum(0.,np.min(c,axis=0)),np.maximum(0.,np.max(c,axis=0))))
                assert np.allclose(b,bounds,atol=.02),(b,bounds)
                print(m.name,len(m.tri),'tris',flush=True)
                built[name].append((m.name,bounds))
        p=origin-rotation(yaw)@V(0,ORIGIN_OFFSET,0)
        for tag,bounds in built[name]:
            angle=(yaw-90)%360
            c=rotation(angle)@bounds.mean(axis=0)
            e=np.abs(rotation(angle))@((bounds[1]-bounds[0])*.5)
            lo=np.floor(c-e-.5)
            hi=np.ceil(c+e+.5)
            for side in (-1,1):
                a,b=(lo+p)*[side,side,1],(hi+p)*[side,side,1]
                assert prop_leaves(vm,np.minimum(a,b),np.maximum(a,b)),(tag,a,b)
            entries.append([tag,p.tolist(),[0,angle,0],lo.tolist(),hi.tolist()])
    write_model_texture('mw_well',ATLAS,clamp=True)
    for f in Path('tf/materials').rglob('*.vtf'):
        check_vtf(f.read_bytes(),str(f))
    share_visibility(entries)
    Path('props.json').write_text(json.dumps(entries,indent=2)+'\n')

if __name__=='__main__':
    build()
