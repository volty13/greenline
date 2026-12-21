"""Model-space surfaces, direct lighting and ambient occlusion for two small rooms."""
from pathlib import Path
import os,hashlib,ctypes as ct,subprocess
import numpy as np
from scipy.ndimage import gaussian_filter

ROOT=Path(__file__).resolve().parents[1]
WHITE=(227,233,229)
PEARL=(205,219,218)
ALLOY=(156,173,174)
SLATE=(51,65,68)
LEAF=(168,208,27)
LAMP=(255,247,218)
Z=np.array([0.,0.,1.])


def radiance(tri,p,n,white,warm,sun=None):
    """Use a private build of the courtyard BVH. No other package is written."""
    data=(ROOT/'occlusion/trace.rs').read_bytes()+b'\n'+(ROOT/'passages/radiance.rs').read_bytes()
    # Check the Rust light descriptor layout when compiling, before using ctypes.
    data+=b"""
const _: unsafe extern "C" fn(
    *const Triangle,usize,*const V,*const V,usize,*const [f32;9],
    usize,*mut V,usize,usize,usize
)->i32=gp_irradiance;
"""
    dll=Path.cwd()/('interior_'+hashlib.sha256(data).hexdigest()[:12]+'.dll')
    if not dll.is_file():
        subprocess.run(['rustc','--crate-name','local_room','--edition','2021','--crate-type','cdylib',
                        '-C','opt-level=3','-C','panic=abort','-C','strip=symbols','-o',dll.name,'-'],
                       input=data,env=dict(os.environ,TMP=str(dll.parent),TEMP=str(dll.parent)),check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    lib=ct.CDLL(str(dll))
    ptr,z,f=ct.c_void_p,ct.c_size_t,ct.c_float
    ao=lib.gl_occlude
    ao.argtypes=[ptr,z,ptr,ptr,z,ptr,f,f,z,z]
    light=lib.gp_irradiance
    light.argtypes=[ptr,z,ptr,ptr,z,ptr,z,ptr,z,z,z]
    tri,p,n=[np.ascontiguousarray(v,'f') for v in (tri,p,n)]
    assert tri.shape[1:]==(3,3) and p.shape==n.shape==(len(p),3)
    def field(lamps):
        # Preserve the original five-unit emitter half-width.
        lights=np.empty((len(lamps),9),dtype='f')
        lights[:,:8]=lamps
        lights[:,8]=5.
        out=np.zeros_like(p)
        status=light(tri.ctypes.data,len(tri),p.ctypes.data,n.ctypes.data,len(p),
                     lights.ctypes.data,len(lamps),out.ctypes.data,2,12,3)
        if status:raise RuntimeError(status)
        return out[:,2:3]
    shadow=np.zeros((len(p),1),'f')
    status=ao(tri.ctypes.data,len(tri),p.ctypes.data,n.ctypes.data,len(p),
              shadow.ctypes.data,34.,.108,32,3)
    if status:raise RuntimeError(status)
    base=np.array([.48,.534,.601])+.06*n[:,2:3]
    # Green light washes the ceiling immediately above the recessed enamel.
    falloff=np.exp(-((p[:,2:3]-96.)/16.)**2)
    base+=falloff*np.array([.055,.084,.013])
    lit=base*(1.-shadow*.82)**1.2
    lit+=field(white)*[.56,.54,.475]+field(warm)*[.83,.588,.302]
    if sun is not None:
        # A small solar disc through a physical opening. The glazing itself
        # transmits light, the frame, mullions and furnishings cast shadows.
        direction=np.array(sun,float)
        direction/=np.linalg.norm(direction)
        u=np.cross(direction,[0.,0.,1.])
        u/=np.linalg.norm(u)
        v=np.cross(direction,u)
        k=np.arange(24)
        theta=k*2.39996323
        rays=direction+(.023*np.sqrt(k/len(k)))[:,None]*(
            np.cos(theta)[:,None]*u+np.sin(theta)[:,None]*v)
        rays=np.ascontiguousarray(rays/np.linalg.norm(rays,axis=1)[:,None],'f')
        visible=np.zeros((len(p),1),'f')
        beam=lib.gl_sun
        beam.argtypes=[ptr,z,ptr,ptr,z,ptr,ptr,z,z]
        status=beam(tri.ctypes.data,len(tri),p.ctypes.data,n.ctypes.data,len(p),
                    visible.ctypes.data,rays.ctypes.data,len(rays),3)
        if status:raise RuntimeError(status)
        cosine=np.maximum(0.,n@direction)[:,None]**.72
        lit=lit*.93+visible*cosine*[.69,.548,.316]
    return np.minimum(lit,1.43)


def cells(length,pitch):
    return min(452,max(2,int(np.ceil(length*pitch))+1))


def rect(a,b,c,d):
    return np.array([[a,b],[d,c]],'f')


class Room:
    """Local X goes right, Y is distance from glass, Z is height above sill."""
    def __init__(self,m,material):
        self.m=m
        self.material=material
        self.soup=[]
        self.tiles=[]
        self.cool=[]
        self.warm=[]
        self.turn=0.
        self.origin=np.zeros(3)

    def pose(self,origin=(0,0,0),yaw=0.):
        self.origin=np.array(origin)
        self.turn=np.radians(yaw)

    def transform(self,v):
        s,c=np.sin(self.turn),np.cos(self.turn)
        return np.asarray(v)@np.array([[c,s,0],[-s,c,0],[0,0,1]])

    def opaque(self,p):
        a,b,c,d=p[0,0],p[0,1],p[1,1],p[1,0]
        self.soup.extend(((a,b,c),(a,c,d)))

    def quad(self,points,color,normal,*,pitch=1.15,emit=0.,shadow=True,detail=None):
        v=self.transform(points)+self.origin
        n=self.transform(normal)
        if shadow:self.opaque(v)
        h=cells(np.linalg.norm(v[1,0]-v[0,0]),pitch)
        w=cells(np.linalg.norm(v[0,1]-v[0,0]),pitch)
        self.tiles.append((v,color,n,h,w,emit,detail))

    def box(self,a,b,color=WHITE,*,detail=None,pitch=.95,emit=0.,shadow=True):
        a,b=np.array(a,float),np.array(b,float)
        assert np.all(b>a),(a,b)
        for k in range(3):
            i,j=(k+1)%3,(k+2)%3
            for side in (-1,1):
                p=np.empty((2,2,3))
                p[:,:,i]=[a[i],b[i]]
                p[:,:,j]=[[a[j]],[b[j]]]
                p[:,:,k]=b[k] if side==1 else a[k]
                self.quad(p,color,np.eye(3)[k]*side,pitch=pitch,emit=emit,shadow=shadow,
                          detail=detail if (k==1 and side==-1) else None)

    def rod(self,a,b,r,color=WHITE,*,top=None,steps=10,emit=0.):
        # A tapered axis with caps for lamp housings, desk legs and cylinders.
        a=np.array(a,float)
        b=np.array(b,float)
        if top is None:top=r
        axis=(b-a)/np.linalg.norm(b-a)
        u=np.cross(axis,[1,0,0] if abs(axis[0])<.85 else [0,1,0])
        u/=np.linalg.norm(u)
        v=np.cross(axis,u)
        steps+=steps%2
        angle=np.linspace(0,2*np.pi,steps+1)[:,None]
        loop=np.cos(angle)*u+np.sin(angle)*v
        for i,j in zip(loop,loop[1:]):
            n=i+j+(r-top)/np.linalg.norm(b-a)*axis*2
            self.quad(rect(a+r*i,a+r*j,b+top*j,b+top*i),color,n/np.linalg.norm(n),
                      pitch=.33,emit=emit)
        # Opposite edge pairs form full-width strips, closing each cap without
        # tiny fan triangles or a hard-to-filter junction at the axle.
        for p,size,sign in ((a,r,-1),(b,top,1)):
            ring=p+size*loop[:-1]
            for k in range(steps//2-1):
                self.quad(rect(ring[k],ring[k+1],ring[-k-2],ring[-k-1]),
                          color,sign*axis,pitch=.38,emit=emit)

    def finish(self,*,sun=None):
        from textiles import write_model_texture
        coords=[]
        normals=[]
        for v,color,n,h,w,emit,detail in self.tiles:
            # Keep endpoint samples on the inside of edges and smooth only
            # within the individual chart. Box corners never bleed into a face.
            u=np.linspace(.15/w,1.-.15/w,w)[None,:,None]
            t=np.linspace(.15/h,1.-.15/h,h)[:,None,None]
            a,b=v[0]
            c,d=v[1]
            p=((1.-u)*a+u*b)*(1.-t)+((1.-u)*c+u*d)*t
            coords.append(p.reshape(-1,3))
            normals.append(np.broadcast_to(n,(h*w,3)))
        pos=np.concatenate(coords)
        print(self.material,'faces',len(coords),'samples',len(pos),flush=True)
        light=radiance(self.soup,pos,np.concatenate(normals),self.cool,self.warm,sun)
        values=[]
        offset=0
        for (v,color,n,h,w,emit,detail),xyz in zip(self.tiles,coords):
            g=light[offset:offset+w*h].reshape(h,w,3)
            offset+=h*w
            if min(h,w)>3:
                g=gaussian_filter(g,(.64,.64,0.))
            if emit:g=(1.-emit)*g+emit
            if detail is not None:g=detail(g,xyz.reshape(h,w,3))
            values.append(np.clip(np.rint(np.array(color)*g),0,255).astype('u1'))
        # Pack tall charts first, writing a border on every side for mips.
        pad=4
        width=1024
        queue=sorted(range(len(values)),key=lambda i:-values[i].shape[0])
        def pack(width):
            x=y=row=0
            origins={}
            for i in queue:
                h,w=values[i].shape[:2]
                if x+w+2*pad>width:y+=row;x=row=0
                origins[i]=(x+pad,y+pad)
                x+=w+2*pad
                row=max(row,h+2*pad)
            return origins,1<<int(np.ceil(np.log2(y+row)))
        origins,height=pack(width)
        if height>2048:
            width=2048
            origins,height=pack(width)
        assert height<=2048
        dst=np.full((height,width,3),113,'u1')
        for i,chart in enumerate(values):
            x,y=origins[i]
            h,w=chart.shape[:2]
            dst[y-pad:y+h+pad,x-pad:x+w+pad]=np.pad(chart,((pad,pad),(pad,pad),(0,0)),mode='edge')
            uv=np.stack(np.meshgrid([x+.5,x+w-.5],[y+.5,y+h-.5]),-1)/[width,height]
            self.m.grid(self.material,self.tiles[i][0],uv)
        write_model_texture(self.material,dst,clamp=True,plus={'$color2':'[1.74 1.74 1.74]'})


def surround(r,side,deep,floor,top):
    """A closed bay with separate tile panels and a continuous luminous cove."""
    def grout(g,p):
        x,y,z=np.moveaxis(p,-1,0)
        dim=np.ptp(p,axis=(0,1))
        lines=np.minimum.reduce([abs((a+24)%48-24) for a,b in zip((x,y,z),dim) if b>.1])
        return g*(1.-.185*np.exp(-(lines/.365)**2))[...,None]
    def green(g,p):
        z=p[:,:,2]
        edge=np.exp(-((z-99.)/4.55)**2)
        return g*(.94+.34*edge[...,None])+edge[...,None]*np.array([.08,.01,2.1])
    def wall(a,b,z1,z2,c,n,**kw):
        r.quad(rect((*a,z1),(*b,z1),(*b,z2),(*a,z2)),c,n,**kw)
    for a,b,n in (((-side,deep),(side,deep),(0,-1,0)),
                  ((-side,6.),(-side,deep),(1,0,0)),((side,6.),(side,deep),(-1,0,0))):
        wall(a,b,floor,top,WHITE,n,detail=grout,pitch=1.43)
        def inset(d,p):return np.array(p)+np.array(n[:2])*d
        for rise,low,high,c,em in ((.8,floor,floor+5,SLATE,0.),(.64,76,101,ALLOY,.03),
                                   (.92,77,99.64,LEAF,.64),(1.3,99,100,LAMP,1.)):
            wall(inset(rise,a),inset(rise,b),low,high,c,n,detail=green if c==LEAF else None,emit=em)
    for lower,upper,normal,c in ((floor,floor,Z,PEARL),(top,top,-Z,WHITE)):
        r.quad(rect((-side,6,lower),(side,6,lower),(side,deep,upper),(-side,deep,upper)),
               c,normal,pitch=1.44,detail=grout,emit=.17 if normal[2]<0 else 0.)
    # The reveal behind the aperture also seals highly oblique sightlines.
    for a,b,lo,hi in ((-side,-53.2,floor,top),(53.2,side,floor,top),(-53.2,53.2,floor,2.7),
                       (-53.2,53.2,101.3,top)):
        wall((a,6.1),(b,6.1),lo,hi,PEARL,(0,1,0))
    for x in (-49.,49.):
        r.box((x-29,52,top-5.),(x+29,66,top-.25),SLATE)
        r.box((x-28,53,top-5.3),(x+28,65,top-3.4),WHITE)
        r.box((x-26,54,top-5.5),(x+26,64,top-5.),LAMP,emit=1.)
        r.cool.append([x,59,top-6.,24.,0.,0.,1.03,116.])
    r.cool.append([0.,19.,97.,42.,0.,0.,.56,100.])
