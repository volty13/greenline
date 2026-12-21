r"""Second's fenced gardens, limestone escarpment and five playable boulders.

Run with the kit interpreter from any directory. The private compiler project
is build/second/grove. Collision and the skybox always stay in the source map.
"""
import os
from pathlib import Path
import sys
import json
import shutil
import struct
import subprocess
import ctypes as ct

for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WORK=ROOT/'build/second/grove'
sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/'kit')]
from props import VMap,PROP,prop_leaves
from source_map import TF
from room import Atlas
from occlusion.fittings import model,place
from validation.assets import check_mdl
from mid.daylight import terrain,SUN

RETIRE={
    'tree_pine':(603,665,629,1061,1064,1065,1225,1226,1332,1333,1334,1335),
    'cliff_wall':(628,1062,1227,1331),
    'gorge_set':(608,615,1020,1027,1262,1265),
}
SOLIDS={1:(598,755,778,1263,1264),-1:(632,779,754,567,1073)}


def patch_grid(s):
    """Include both tessellations for conservative root placement."""
    pieces=[]
    for i in np.flatnonzero(s.v.faces['disp']>=0):
        if not s.skins[i].startswith('blend'):continue
        if s.hi[i,1]<1520 and s.lo[i,1]>-1520:continue
        if s.lo[i,2]>2200:continue
        a=terrain(s,i)
        grid=np.stack((a[:-1,:-1],a[:-1,1:],a[1:,1:],a[1:,:-1]),2)
        pieces.extend(grid[:,:,ix,:].reshape(-1,3,3) for ix in
                      ([0,1,2],[0,2,3],[0,1,3],[1,2,3]))
    return np.concatenate(pieces).astype(float)


class Scene:
    def __init__(self,src):
        self.src=src
        self.map=Atlas(src)
        _,self.names,_,_,data=src.parse_props()
        self.props=list(PROP.iter_unpack(data))
        self.land=patch_grid(self.map)
        self.lo=self.land.min(1)
        self.hi=self.land.max(1)
        self.shadows=[]
        self.items=[]
        self.rocks=[]
        self.canopy=[]
        self.fescue=[]
        self.retired={}
        for expected,ids in RETIRE.items():
            for i in ids:
                p=self.props[i]
                assert p[9]==0 and Path(self.names[p[6]]).stem.startswith(expected)
                self.retired[i]='hide'
        s=self.map
        red=((s.hi[:,1]>1240)&(s.lo[:,1]<4140)&(s.hi[:,0]>-650)&(s.lo[:,0]<3400))
        blu=((s.lo[:,1]<-1240)&(s.hi[:,1]>-4140)&(s.lo[:,0]<650)&(s.hi[:,0]>-3400))
        active=(red|blu)&(s.hi[:,2]>425)&(s.lo[:,2]<2050)
        world=[]
        for i in np.flatnonzero(active & (s.v.faces['disp']==-1)):
            if s.typ[i]!='world' or str(src.mats[i]).startswith(('glass/','tools/')):continue
            p=s.xyz[i]
            world.extend(p[[0,j,j+1]] for j in range(1,len(p)-1))
        self.world=np.concatenate([np.asarray(world),self.land])

    def heights(self,xy):
        mask=(self.lo[:,:2]<=xy).all(1)&(self.hi[:,:2]>=xy).all(1)
        a,b,c=np.moveaxis(self.land[mask],1,0)
        q=xy-a[:,:2]
        b=b-a
        c=c-a
        det=b[:,0]*c[:,1]-b[:,1]*c[:,0]
        with np.errstate(divide='ignore',invalid='ignore'):
            u=(q[:,0]*c[:,1]-q[:,1]*c[:,0])/det
            v=(b[:,0]*q[:,1]-b[:,1]*q[:,0])/det
        ok=(u>=-1.e-6)&(v>=-1.e-6)&(u+v<=1.000001)
        return (a[:,2]+u*b[:,2]+v*c[:,2])[ok]

    def tracer(self):
        lib=ROOT/'occlusion/gl_trace.dll'
        if not lib.is_file():
            # A fresh checkout may lack Mid's trace library. Build privately.
            lib=WORK/'light.dll'
            subprocess.run(['rustc','--edition','2021','--crate-type','cdylib','-O',
                            str(ROOT/'occlusion/trace.rs'),'-o',str(lib)],cwd=WORK,
                           check=True,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        return ct.CDLL(str(lib))

    def ambient(self,p,n,tri):
        run=self.tracer().gl_occlude
        u,w,f=ct.c_size_t,ct.c_void_p,ct.c_float
        run.argtypes=[w,u,w,w,u,w,f,f,u,u]
        run.restype=ct.c_int
        p=np.ascontiguousarray(p,'f')
        n=np.ascontiguousarray(n,'f')
        out=np.empty(len(p),'f')
        assert p.shape==n.shape==(len(out),3)
        assert tri.dtype==np.dtype('f') and tri.flags.c_contiguous
        status=run(tri.ctypes.data,len(tri),p.ctypes.data,n.ctypes.data,len(p),
                   out.ctypes.data,152.,.5,84,2)
        if status:raise RuntimeError('Ambient lighting failed')
        return out

    def sun(self,points,normals=None,tri=None):
        """Parallel direct light from Mid, with soft edges. Two workers."""
        p=np.ascontiguousarray(points,'f')
        n=np.zeros_like(p) if normals is None else np.ascontiguousarray(normals,'f')
        if not hasattr(self,'triangles'):
            self.triangles=np.ascontiguousarray(np.concatenate([self.world,*self.shadows]),'f')
        if tri is None:tri=self.triangles
        assert tri.dtype==np.dtype('f') and tri.flags.c_contiguous
        run=self.tracer().gl_sun
        u,w=ct.c_size_t,ct.c_void_p
        run.argtypes=[w,u,w,w,u,w,w,u,u]
        run.restype=ct.c_int
        k=np.arange(13)
        ph=k*2.39996
        x=np.cross(SUN,[0.,0.,1.])
        x/=np.linalg.norm(x)
        direction=(np.outer(np.cos(ph),x)+np.outer(np.sin(ph),np.cross(SUN,x)))
        rays=np.ascontiguousarray(SUN+.018*np.sqrt(k[:,None]/len(k))*direction,'f')
        out=np.empty(len(p),'f')
        assert p.shape==n.shape==(len(out),3)
        status=run(tri.ctypes.data,len(tri),p.ctypes.data,n.ctypes.data,len(p),
                   out.ctypes.data,rays.ctypes.data,len(rays),2)
        if status:raise RuntimeError('Direct lighting failed')
        return out


def compile_mesh(m,base):
    from mesh import SRC
    meta=m.finish()
    cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(WORK/'tf'),'-nop4',str(SRC/(m.name+'.qc'))]
    job=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(WORK/'tf')),
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log=(job.stdout+job.stderr).decode('utf-8','replace')
    (SRC/(m.name+'.txt')).write_text(log)
    if job.returncode or 'ERROR:' in log:raise RuntimeError(log[-1800:])
    rel='models/greenline/'+m.name+'.mdl'
    check_mdl(rel,lambda k:(WORK/'tf'/k).read_bytes(),lambda k:k in base.zip.NameToInfo)
    compiled=model(WORK/'tf'/rel)
    assert np.isfinite(compiled).all() and len(compiled)
    p=m.origin
    angles=[0,-90,0]
    lo=np.floor(np.minimum(meta['lo'],0)-.5)
    hi=np.ceil(np.maximum(meta['hi'],0)+.5)
    leaves=prop_leaves(base,lo+p,hi+p)
    assert leaves,(m.name,p,lo,hi)
    world=place(compiled,p,angles)
    assert (world>=lo+p).all() and (world<=hi+p).all()
    print(m.name,len(compiled),'triangles',len(leaves),'leaves',flush=True)
    return [m.name,p.tolist(),angles,lo.tolist(),hi.tolist()]


def build():
    import grove,stone
    scene=Scene(VMap(ROOT/'build/passages/stock.bsp'))
    base=VMap(ROOT/'build/passages/cp_process_f12.bsp')
    stone.fitted(scene,SOLIDS)
    grove.plan(scene)
    stone.shade(scene)
    grove.leaf(scene)
    entries=[compile_mesh(m,base) for m in scene.items]
    assert len({q[0] for q in entries})==len(entries)
    for name,p,angles,lo,hi in entries:
        for f in (WORK/'tf/models/greenline').glob(name+'.*'):
            if f.suffix not in {'.vtx','.vvd','.mdl'}:continue
            target=HERE/f.relative_to(WORK)
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(f,target)
    shadow=np.concatenate(scene.shadows).astype('<f4')
    area=np.linalg.norm(np.cross(shadow[:,1]-shadow[:,0],shadow[:,2]-shadow[:,0]),axis=1)
    assert np.isfinite(shadow).all()
    shadow=shadow[area>.001]
    np.save(HERE/'casters.npy',shadow)
    (HERE/'unique.json').write_text(json.dumps(entries,indent=2)+'\n')
    (HERE/'replacements.json').write_text(json.dumps(dict(sorted(scene.retired.items())),indent=2)+'\n')
    print('Placed',len(entries),'models,',len(shadow),'caster triangles')


if __name__=='__main__':
    (WORK/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',WORK/'tf/gameinfo.txt')
    os.chdir(WORK)
    build()
