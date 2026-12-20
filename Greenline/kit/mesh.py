from source_map import *
from math import sin,cos,pi,sqrt
import random as rnd
import subprocess,json,time
from concurrent.futures import ThreadPoolExecutor
BASE=Path.cwd()/'tf'
SRC=Path.cwd()/'stems'
SRC.mkdir(exist_ok=True)
def unit(v):
    return v/max(1e-10,np.linalg.norm(v))
def v3(a,b,c):return np.array((a,b,c),float)
def radians(a):return a*pi/180
def horiz(a):return v3(cos(a),sin(a),0.)
U=v3(0,0,1)
Z=v3(0,0,0)
def vertex(v,n,uv):
    return ('0 %.4f %.4f %.4f %.5f %.5f %.5f %.6f %.6f\n'%(*v,*n,uv[0],1-uv[1]))
class Mesh:
    def __init__(self,name,seed=10):
        self.name=name
        self.r=rnd.Random(seed)
        self.tri=[]
        self.pos=[]
        self.glow=[]
    def grid(self,mat,p,uv,loop=False,reverse=False):
        p=np.array(p)
        if p.ndim!=3:raise TypeError(p.shape)
        a,b=p.shape[:2]
        uv=np.asarray(uv,float)
        if uv.shape!=(a,b,2):raise ValueError((p.shape,uv.shape))
        self.pos.extend(p.reshape(-1,3))
        dy=np.gradient(p,axis=0)
        dx=np.gradient(p,axis=1)
        if loop:
            dx[:,0]=dx[:,-1]=(p[:,1]-p[:,-2])*.5
        normals=np.cross(dx,dy)
        normals/=np.maximum(1e-8,np.linalg.norm(normals,axis=-1,keepdims=True))
        if reverse:normals*=-1
        verts=[[vertex(p[i,j],normals[i,j],uv[i,j]) for j in range(b)] for i in range(a)]
        mat=mat+'\n'
        for i in range(a-1):
            for j in range(b-1):
                aa,bb,cc,dd=verts[i][j],verts[i][j+1],verts[i+1][j+1],verts[i+1][j]
                if reverse:bb,dd=dd,bb
                self.tri.append(mat+aa+bb+cc)
                self.tri.append(mat+cc+dd+aa)
    def tube(self,mat,pts,radii,n=10,s=0.,rot=0.,vmap=None):
        pts=np.asarray(pts)
        dirs=np.gradient(pts,axis=0)
        rad=np.linspace(0,2*pi,n+1)
        g=[];uv=[]
        xx=v3(cos(rot),sin(rot),0)
        for i,(p,d,r) in enumerate(zip(pts,dirs,radii)):
            t=i/(len(pts)-1)
            zz=unit(d)
            yy=unit(np.cross(zz,xx))
            if np.linalg.norm(yy)<.001:yy=unit(np.cross(zz,v3(0,1,0)))
            xx=unit(np.cross(yy,zz))
            angle=rad+.25*t
            ring=xx*np.cos(angle[:,None])+yy*np.sin(angle[:,None])
            frill=(1+s*np.cos(5*rad+2*t)+s*.67*np.cos(3*rad-3*t))
            g.append(p+r*ring*frill[:,None])
            vv=.97-.955*t if vmap is None else vmap[i]
            uv.append([(j/n,vv) for j in range(n+1)])
        self.grid(mat,g,uv,loop=True)
    def finish(self):
        qc=SRC/(self.name+'.qc')
        smd=SRC/(self.name+'.smd')
        smd.write_text('version 1\nnodes\n0 "root" -1\nend\nskeleton\ntime 0\n0 0 0 0 0 0 0\nend\ntriangles\n'+''.join(self.tri)+'end\n',encoding='ascii')
        qc.write_text(f'''$modelname "greenline/{self.name}.mdl"
$body "body" "{self.name}.smd"
$staticprop
$surfaceprop "metal"
$cdmaterials "models/greenline"
$sequence idle "{self.name}.smd" fps 1
''',encoding='ascii')
        return dict(name=self.name,lo=np.min(self.pos,axis=0).tolist(),hi=np.max(self.pos,axis=0).tolist(),n=len(self.tri),glow=self.glow)
def compile_one(name):
    exe=TF/'bin/x64/studiomdl.exe'
    p=subprocess.run([str(exe),'-game',str(BASE),'-nop4',str(SRC/(name+'.qc'))],cwd=SRC,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    msg=(p.stdout+p.stderr).decode('utf8','replace')
    (SRC/(name+'.txt')).write_text(msg,encoding='utf-8')
    path=BASE/'models/greenline'/(name+'.mdl')
    if not path.exists() or p.returncode or 'ERROR:' in msg:
        raise RuntimeError(msg[-1400:])
    return name
