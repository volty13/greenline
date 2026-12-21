"""High resolution sun measurements against one immutable scene per bake."""
from pathlib import Path
import ctypes as ct
import functools
import hashlib
import subprocess
import numpy as np
from mid import daylight as mid
from occlusion import trace
from second.daylight import CACHE

SRC=Path(__file__).with_suffix('.rs')


@functools.lru_cache(maxsize=1)
def library():
    source=trace.SRC.read_bytes()+b'\n'+SRC.read_bytes()
    target=CACHE/('sun_'+hashlib.sha256(source).hexdigest()[:14]+'.dll')
    if not target.exists():
        target.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(['rustc','--edition','2021','--crate-name','gl_yards',
                        '--crate-type','cdylib','-C','opt-level=3',
                        '-C','target-feature=+crt-static','-C','target-cpu=native',
                        '-C','panic=abort','-C','strip=symbols','-o',target.name,'-'],
                       input=source,cwd=target.parent,check=True)
    lib=ct.CDLL(str(target))
    p,u=ct.c_void_p,ct.c_size_t
    lib.sy_open.argtypes=[p,u]
    lib.sy_open.restype=p
    lib.sy_disk.argtypes=[p,p,p,u,p,p,u,u]
    lib.sy_disk.restype=ct.c_int
    lib.sy_close.argtypes=[p]
    lib.sy_close.restype=None
    return lib


@functools.lru_cache(maxsize=16)
def directions(samples,spread):
    # Identical samples to mid.daylight.disk, independent of the chart order.
    idx=np.arange(samples)
    a=idx*(np.pi*(3.-np.sqrt(5.)))
    r=spread*np.sqrt((idx+.5)/samples)
    x=mid.normalized(np.cross(mid.SUN,[0,0,1.]))
    y=np.cross(mid.SUN,x)
    light=mid.normalized(mid.SUN+np.outer(r*np.cos(a),x)+np.outer(r*np.sin(a),y))
    return np.ascontiguousarray(light,'f')


class Scene:
    def __init__(self,tri):
        tri=np.ascontiguousarray(tri,'f')
        assert tri.shape[1:]==(3,3) and np.isfinite(tri).all()
        self.lib=library()
        self.ptr=self.lib.sy_open(tri.ctypes.data,len(tri))
        if not self.ptr:raise ValueError('Empty scene')

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.lib.sy_close(self.ptr)
        self.ptr=None

    def disk(self,unused,xyz,normals,samples,spread=.0046):
        p,n=(np.ascontiguousarray(a,'f') for a in (xyz,normals))
        assert p.shape==n.shape==(len(p),3) and self.ptr and 0<samples<=512
        assert np.isfinite(p).all() and np.isfinite(n).all()
        rays=directions(samples,spread)
        result=np.empty(len(p),'f')
        status=self.lib.sy_disk(self.ptr,p.ctypes.data,n.ctypes.data,len(p),
                                result.ctypes.data,rays.ctypes.data,len(rays),mid.WORKERS)
        if status:raise RuntimeError('Sun tracing failed')
        return result
