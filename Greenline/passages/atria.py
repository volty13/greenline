"""Architectural apertures and finite sunlight paths in the Process connectors.

The glass is backed by sealed modelled spaces, not new navigable world.
The ends of the direct rays are inside those spaces. The old opaque roofs
above them still occlude the infinite sun in the rest of the map.
"""
import ctypes as ct
from functools import lru_cache
import numpy as np
from passages.finish import manifest

GLASS=('passit','passvista','spawngarden','spawnview','passbrook')

@lru_cache(None)
def panes():
    result={}
    for folder in GLASS:
        for pane in manifest(folder,'panes'):
            a,b=(np.asarray(pane[k],float) for k in ('min','max'))
            assert np.count_nonzero(a==b)==1 and (b>=a).all()
            for i in pane['faces']:
                assert i not in result
                result[i]=(a,b)
    return result

def cut(i,verts):
    """Clip the shadow caster to the same hole as the wall's alpha mask."""
    if i not in panes():
        yield verts
        return
    lo,hi=panes()[i]
    assert np.allclose(verts[:,lo==hi],lo[lo==hi],atol=.01)
    def clip(pts,k,d,sign):
        out=[]
        for a,b in zip(pts,np.roll(pts,-1,axis=0)):
            p=(a[k]-d)*sign
            q=(b[k]-d)*sign
            if p>=0:out.append(a)
            if (p>0>q) or (q>0>p):out.append(a+(b-a)*p/(p-q))
        return np.asarray(out)
    current=verts.astype(float)
    for k in np.flatnonzero(lo!=hi):
        for d,sign in ((lo[k],-1),(hi[k],1)):
            if len(current)<3:return
            piece=clip(current,k,d,sign)
            if len(piece)>=3:yield piece
            current=clip(current,k,d,-sign)

@lru_cache(None)
def openings():
    """Center, half extents, direction, depth, sun, sky, foliage and warm fill."""
    rows=[]
    def add(a,b,d,depth,energy,sky,green,warm=0.):
        a,b,d=map(lambda x:np.asarray(x,float),(a,b,d))
        assert np.all(b>=a) and np.count_nonzero(a==b)==1
        rows.append([*((a+b)/2.),*((b-a)/2.),*(d/np.linalg.norm(d)),depth,energy,sky,green,warm])
    for x0,y0,x1,y1,z in (*manifest('passcanopy','apertures'),*manifest('spawnroof','apertures')):
        sign=1 if y0>0 else -1
        if z==912:dx,dy=(-.39,.44) if abs(x0+x1)>200 else (-.34,.31)
        elif z==960:dx,dy=(.34,-.42)
        elif z==880:dx,dy=(.46,-.39)
        elif z==856:dx,dy=(.48,-.38)
        elif z==896:dx,dy=(.536,-.46)
        elif z==817:dx,dy=(.50,-.32)
        elif z==820:dx,dy=(.48,-.42)
        elif z==868:dx,dy=(-.38,-.46)
        else:raise ValueError(z)
        # The forward spawn has only 16 units between the two roof faces.
        depth=13. if z==868 else 31.
        add((x0,y0,z),(x1,y1,z),(dx*sign,dy*sign,1.),depth,1.04,1.,0.)
    for sign in (1,-1):
        for folder in GLASS:
            for spec in manifest(folder,'panes'):
                if np.sign(spec['min'][0])!=sign:continue
                # Sun can reach the plant bench and the pine through the
                # high openings. The repair bench and shelving are indoors.
                # Their warm ceiling light is diffuse through both panes.
                if folder=='spawngarden':
                    add(spec['min'],spec['max'],(sign,-.29*sign,.49),118.,.34,.54,.24,.53)
                    continue
                if folder=='spawnview':
                    add(spec['min'],spec['max'],(sign,.38*sign,.49),116.,0.,.24,0.,.44)
                    continue
                if folder=='passvista':
                    add(spec['min'],spec['max'],(sign,-.38*sign,.49),116.,0.,.43,0.,.18)
                    continue
                if folder=='passbrook':
                    # The pine grows 92 units into the recess. Include the
                    # far crown and stop the sunlight before the rear wall.
                    add(spec['min'],spec['max'],(sign,.32*sign,.44),139.,.60,.69,.18,.44)
                    continue
                assert folder=='passit'
                add(spec['min'],spec['max'],(sign,-.28*sign,.49),116.,.82,1.,.52)
        def pair(a,b,d,depth,energy,sky,green,warm=0.):
            m=np.array([sign,sign,1])
            add(np.minimum(a*m,b*m),np.maximum(a*m,b*m),d*m,depth,energy,sky,green,warm)
        z=776 if sign>0 else 772
        pair([1344,688,z],[1728,688,z+64],[-.32,-1.,.66],91.,.55,.65,.78)
        pair([352,1112,642],[352,1560,825],[1.,-.28,.60],124.,.67,.88,.84)
        pair([3458,2338,602],[3458,2558,738],[1.,-.28,.48],96.,.47,.60,.06,.47)
    return np.ascontiguousarray(rows,'f')

def exterior(scene):
    """Block the infinite sky behind each short local light path."""
    covers=[]
    for row in openings():
        c,r,d=row[:9].reshape(3,3)
        k=int(np.argmin(r))
        c=c.copy()
        c[k]+=np.sign(d[k])*.85
        i,j=(k+1)%3,(k+2)%3
        a,b=np.eye(3)[[i,j]]*(r[[i,j]]+2)[:,None]
        covers.extend(([c-a-b,c+a-b,c+a+b],[c-a-b,c-a+b,c+a+b]))
    return np.concatenate([scene,np.array(covers,'f')])

def candidates(s,keys):
    """Conservative bounds of the light shafts, clipped to each receiver.

    The test uses convex world polygons. Rejecting surfaces by bounding box
    alone can drop the triangular edge of a landing or the far side of a ramp.
    """
    touched=set()
    ids=np.array([i for i in keys if s.model[i]==0 and keys[i]!='hidden'])
    for row in openings():
        c,e,d=row[:9].reshape(3,3).astype(float)
        axis=int(np.argmin(e))
        k=(axis+1)%3
        j=(axis+2)%3
        ds=d/d[axis]
        reach=np.sign(d[axis])*(c[axis]-s.c[ids,axis])+(s.hi[ids,axis]-s.lo[ids,axis])*.5
        use=ids[(s.v.norm[ids]@d>.015)&(reach>.1)&(reach<1060)]
        for i in use:
            verts=s.xyz[i]-c
            hit=verts-verts[:,axis,None]*ds
            # The solar disk and the bevels take up a few more units.
            if all(hit[:,t].min()<=e[t]+9 and hit[:,t].max()>=-e[t]-9 for t in (k,j)):
                touched.add(int(i))
    return touched

class Windows:
    """One acceleration structure for all the luxels and fine shadow charts."""
    def __init__(self,tri,quick=False):
        from passages.light import compiler,JOBS
        self.jobs=JOBS
        self.quick=quick
        dll=compiler()
        ptr,z=ct.c_void_p,ct.c_size_t
        create=dll.gp_openings
        create.argtypes=[ptr,z,ptr,z]
        create.restype=ptr
        self.release=dll.gp_release
        self.release.argtypes=[ptr]
        self.release.restype=None
        self.fn=dll.gp_through
        self.fn.argtypes=[ptr,ptr,ptr,z,ptr,z,z,z]
        self.fn.restype=ct.c_int
        ports=openings()
        assert tri.flags.c_contiguous and tri.dtype==np.float32 and ports.shape[1]==14
        self.ref=create(tri.ctypes.data,len(tri),ports.ctypes.data,len(ports))
        assert self.ref

    def close(self):
        if self.ref:self.release(self.ref)
        self.ref=None

    def __enter__(self):return self
    def __exit__(self,*args):self.close()

    def sample(self,p,n,fine=False):
        p=np.ascontiguousarray(p,'f')
        n=np.ascontiguousarray(n,'f')
        assert p.ndim==2 and p.shape[1]==3 and self.ref
        assert n.shape==(3,) if fine else p.shape==n.shape
        out=np.zeros(len(p) if fine else (len(p),4),'f')
        a=4 if self.quick else (16 if fine else 26)
        b=0 if fine else (8 if self.quick else 48)
        assert self.fn(self.ref,p.ctypes.data,n.ctypes.data,len(p),out.ctypes.data,
                       a,b,self.jobs)==0
        assert np.isfinite(out).all()
        return out
