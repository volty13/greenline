r"""Sunken bamboo in the former generator bays of Process F12.
Run from Greenline/understory with ..\kit\python-portable\python.exe -B build.py.
No collisions or entity edits. Coordinates and prop indices are tied to revision 106.
"""
from pathlib import Path
import sys
import shutil
import struct
import random
import json
from math import sin, cos, pi
import numpy as np
from mesh import Mesh, BASE, compile_one, unit, horiz, U
from props import PROP
from source_map import VMap
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import materials
ROOT=Path(__file__).parent.resolve()
assert Path.cwd()==ROOT
def V(*q):return np.array(q,float)

def retire(v):
    names,data=v.parse_props()[1],v.parse_props()[-1]
    ids=[*range(425,443),*range(444,462),771,*range(876,892),*range(934,950),1039]
    for i in ids:
        p=PROP.unpack_from(data,72*i)
        assert p[9]==0 and 2999<abs(p[0])<3651 and 650<abs(p[1])<1910 and p[2]<468
        assert names[p[6]].split('/')[-1] in ('generator01.mdl','frog.mdl','handrail608.mdl',
                    'handrail216.mdl','groundlight001.mdl','groundlight002.mdl')
    Path('hide.json').write_text(json.dumps(ids)+'\n',encoding='utf-8')

def tex(u,v):return np.stack(np.meshgrid(u,v),axis=-1)

class Garden:
    def __init__(self,name,center,dim,seed):
        self.name=name
        self.center=np.array([*center,397])
        self.a,self.b=dim
        self.w,self.h=self.a*.5,self.b*.5
        self.near=name=='center'
        self.plinth=Mesh('us_'+name+'_plinth')
        self.green=Mesh('us_'+name+'_bamboo')
        self.r=random.Random(seed)
        self.cast=[]
        self.wells=[]
        self.lamps=[]
        self.canes=0
        self.leaves=0
    def grid(self,m,key,p,uv,loop=False):
        q=np.array(p)
        if q[:,:,2].max()>123.8:
            h=q[:,:,2]
            q[:,:,2]=np.minimum(123.8,h)
        m.grid('us_'+key,q-V(0,0,59),uv,loop=loop)

    def reveals(self):
        # The hidden chamber has an opaline inner wall and continuous aluminium rim.
        w,h=self.w,self.h
        plane=np.array([[[-w,-h,0],[w,-h,0]],[[-w,h,0],[w,h,0]]],float)
        self.grid(self.plinth,'bed_'+self.name,plane,tex([0,1],[0,1]))
        corners=[V(-w,-h,0),V(w,-h,0),V(w,h,0),V(-w,h,0)]
        for p,q in zip(corners,corners[1:]+corners[:1]):
            side=unit(q-p)
            facing=np.cross(U,side)
            nd=max(1,round(np.linalg.norm(q-p)/128))
            for j in range(nd):
                start=p+(q-p)*j/nd
                stop=p+(q-p)*(j+1)/nd
                arr=np.array([[start,stop],[start+U*124,stop+U*124]])
                self.grid(self.plinth,'opal',arr,tex([0.,1.],[1.,0.]))
            # Rounded coving conceals a warm LED strip on the inner bevel.
            profile=np.array([[.15,0],[.15,3.8],[.8,5.1],[2,5.7],[4.5,5.7],[5.3,4.7],
                              [6.8,4.7],[8.65,4.7],[10.5,4.7],[11.3,2.1],[11.95,0.]])
            ss=[.005,.086,.16,.28,.405,.55,.57,.63,.694,.74,.995]
            edges=[]
            for pt,sgn in ((p,1),(q,-1)):
                edges.append(pt+(facing+side*sgn)*profile[:,0,None]+U*profile[:,1,None])
            self.grid(self.plinth,'rail',edges,tex(ss,[.004,.996]))

    def ellipse(self,px,py,rx,ry):
        # A low pill-shaped aluminium planter. The LED sits below the bright lip,
        # then falls back to green. Velvet substrate remains visible between the canes.
        n=27
        t=np.linspace(0,2*pi,n)
        outer=np.stack((rx*np.cos(t),ry*np.sin(t),np.zeros(n)),axis=-1)
        nr=np.stack((np.cos(t)/rx,np.sin(t)/ry,np.zeros(n)),axis=-1)
        nr/=np.linalg.norm(nr,axis=1)[:,None]
        profile=np.array([[.2,.03],[.2,3.1],[-.3,4.3],[-1.4,4.8],[-3.4,4.8],[-4.0,4.3],
                          [-4.6,4.3],[-5.7,4.3],[-6.3,3.7],[-6.6,2.3],[-7.,.02]])
        uv=[.005,.09,.157,.29,.4,.55,.572,.688,.74,.84,.99]
        pts=V(px,py,0)+outer[:,None,:]+nr[:,None,:]*profile[None,:,0,None]+U*profile[None,:,1,None]
        self.grid(self.plinth,'rail',pts,tex(uv,np.linspace(.004,.996,n)))
        self.wells.append((px,py,rx,ry))

    def pebble(self,x,y,size):
        r=self.r;dy=r.uniform(.48,.99);dz=r.uniform(.28,.65)
        u,v=np.meshgrid(np.linspace(0,2*pi,7),[.085,.76,1.3,1.72])
        p=V(x,y,.23)+size*np.stack((np.cos(u)*np.sin(v),dy*np.sin(u)*np.sin(v),dz*np.cos(v)),axis=-1)
        rim=r.randrange(4)
        self.grid(self.plinth,'stone',p,tex(np.linspace(.015,.985,7),(rim+np.array([.04,.34,.8,.955]))/4),loop=True)

    def blade(self,m,source,yaw,length,width,dz,arc,shade,ground=False):
        r=self.r
        t=np.array([0.,.29,.68,1.]) if not ground else np.array([0.,.5,1.])
        bend=4*t*(1-t)
        s=horiz(yaw)
        normal=np.cross(U,s)
        mid=source+t[:,None]*(s*length+U*dz)+bend[:,None]*(arc*U+normal*r.uniform(-2.2,2.2))
        w=width*np.maximum(.024,np.sin(pi*t)**.87)*(1.13-.29*t)
        twist=r.uniform(-.45,.45)+r.uniform(-.68,.68)*t
        side=normal+U*twist[:,None]
        pts=mid[:,None,:]+np.outer(w,[-.5,0,.5])[...,None]*side[:,None,:]
        pts[:,1,2]+=.133*w
        self.grid(m,'leaf',pts,tex([.01,.5,.99],(shade+.94-.875*t)/8.))
        if not ground:self.cast.append(np.vstack([pts[:,0,:],pts[::-1,2,:]]))
        self.leaves+=1

    def segment(self,source,end,r0,r1,shade,twig=False):
        if twig:
            t=np.array([0.,1.])
            radii=np.array([r0,r1])
            n=4
        else:
            t=np.array([0.,.067,.14,1.])
            radii=np.array([r0*.94,r0*1.14,r0*.99,r1*.965])
            n=7
        yaw=np.linspace(0,2*pi,n+1)
        center=source+t[:,None]*(end-source)
        axis=unit(end-source)
        u=unit(np.cross(axis,V(.055,-.999,.0)))
        v=np.cross(axis,u)
        ring=np.cos(yaw[:,None])*u+np.sin(yaw[:,None])*v
        p=center[:,None,:]+radii[:,None,None]*ring[None,:,:]
        self.grid(self.green,'cane',p,tex(np.linspace(.006,.994,n+1),(shade+.96-.92*t)/8),loop=True)
        self.cast.append(p[[0,0,-1,-1],[0,n//2,n//2,0]])

    def branch(self,p,az,light,short):
        r=self.r
        size=r.uniform(12.,27.)*(.76 if short else 1.)
        direction=horiz(az)
        side=np.cross(U,direction)
        climb=r.uniform(-1.5,7.4)
        skew=r.uniform(-.14,.14)*size
        fall=r.uniform(2.,5.)
        def point(t):
            return p+direction*size*t+side*skew*t*t+U*(climb*t+4*t*(1-t)*fall)
        self.segment(p,point(.45),.535,.32,light,True)
        self.segment(point(.45),point(1.),.32,.08,light,True)
        count=r.randint(7,10)
        for k in range(count):
            frac=.08+.92*k/(count-1)
            angle=az+(-1)**k*(1.12-.72*frac+r.uniform(-.32,.25))
            length=r.uniform(12.2,25.)*(1-.28*frac)
            width=length*r.uniform(.145,.26)
            rise=r.uniform(-11.,2.8)
            shade=max(0,min(7,light+r.choice((-2,-1,-1,0,0,0,1,1,2))))
            self.blade(self.green,point(frac),angle,length,width,rise,r.uniform(1.7,5.),shade)

    def bamboo(self,x,y,maxh,rad,az,tilt,lit,leaf=True):
        r=self.r
        bend=horiz(az+pi/2)*r.uniform(-1.4,1.4)
        pts=[]
        steps=max(3,round(maxh/18))
        for t in np.linspace(0,1,steps+1):
            p=V(x,y,maxh*t-.4)+horiz(az)*(tilt*t)+bend*sin(t*pi)
            pts.append(p)
        for j in range(steps):
            z0,z1=j/steps,(j+1)/steps
            r0=rad*(1-.57*z0*z0);r1=rad*(1-.57*z1*z1)
            mid=min(7,max(0,lit+r.choice((-1,0,0,0,1))))
            self.segment(pts[j],pts[j+1],r0,r1,mid)
        if leaf:
            top_angle=az+r.uniform(-1.38,1.38)
            for k in range(r.choice((2,3,3,4))):
                idx=steps if k<2 else steps-k+1
                light=max(0,min(7,lit+(k==0)-int(k>=2)*2))
                self.branch(pts[idx],top_angle+k*2.39,light,k==0)
        self.canes+=1

    def tuft(self,x,y,scale):
        r=self.r
        for k in range(r.randint(7,13)):
            reach=r.uniform(3.,11.)*scale
            self.blade(self.plinth,V(x+r.uniform(-2.,2.),y+r.uniform(-2.,2.),-.12),r.uniform(0.,2*pi),
                       reach,r.uniform(.85,2.15),r.uniform(5.,15.)*scale,2.6,r.randint(2,7),True)

    def cluster(self,x,y,rx,ry,total,phase,boost):
        self.ellipse(x,y,rx,ry)
        r=self.r
        for j in range(total):
            angle=phase+j*2.39996
            dist=.14+.67*np.sqrt((j+.25)/total)
            px=x+(rx-7)*dist*cos(angle)
            py=y+(ry-7)*dist*sin(angle)
            height=r.uniform(69.,106.) if j else r.uniform(106.,112.)
            if j==total-1:height=r.uniform(42.,66.)
            radius=r.uniform(1.42,2.25) if height>69 else r.uniform(1.,1.55)
            self.bamboo(px,py,height,radius,angle,r.uniform(2.,14.),r.randint(2,min(6,boost+5)))
        for j in range(total+3):
            ang=r.uniform(0,2*pi)
            rad=r.uniform(.2,.8)
            self.tuft(x+(rx-8)*cos(ang)*rad,y+(ry-8)*sin(ang)*rad,r.uniform(.45,1.3))
        for j in range(total*4):
            q=r.uniform(0.,2*pi)
            rad=r.uniform(.37,.95)
            self.pebble(x+rad*(rx-9.)*cos(q),y+rad*(ry-9.)*sin(q),r.uniform(1.7,5.1))

    def build(self):
        self.reveals()
        if self.near:
            self.lamps=[(35,81,44,1.11),(-114,-31,39,.63),(10,-62,36,.94)]
            self.cluster(-65,31,45,33,6,.22,1)
            self.cluster(36,-27,44,30,5,3.95,1)
            self.cluster(67,91,36,23,4,2.97,0)
        else:
            flip=1 if self.name=='south' else -1
            self.lamps=[(-48,-24*flip,58,.92),(166,103*flip,69,.74),(224,-91*flip,52,.97),
                        (-146,91*flip,65,.58)]
            self.cluster(-76,14*flip,49,32,6,.08,1)
            self.cluster(57,-80*flip,57,38,7,-1.7,0)
            self.cluster(181,19*flip,56,39,7,2.81,1)
            self.cluster(91,105*flip,41,31,5,1.13,0)
            self.cluster(239,-88*flip,41,36,5,-.4,0)
        materials.substrate(self.name,(self.a,self.b),self.lamps,self.wells,self.cast)
        print(self.name,self.canes,'segmented stalks',self.leaves,'individual leaves',flush=True)
        return self.plinth,self.green

def run():
    v=VMap()
    retire(v)
    BASE.mkdir(exist_ok=True)
    shutil.copyfile(ROOT.parent/'kit/gameinfo.txt',BASE/'gameinfo.txt')
    materials.architecture()
    materials.vegetation()
    placements=[]
    for args in (('south',(3328,888),(634,458),117),
                 ('north',(3328,1672),(634,458),603),
                 ('center',(3168,1280),(314,322),143)):
        g=Garden(*args)
        for m in g.build():
            info=m.finish()
            lo=np.minimum(0.,info['lo']);hi=np.maximum(0.,info['hi'])
            print(m.name,len(m.tri),'tris,',lo.round(2),hi.round(2),flush=True)
            assert hi[2]<67.9 and lo[2]>-61.,(lo,hi)
            assert lo[0]>=-g.w-.01 and hi[0]<=g.w+.01 and lo[1]>=-g.h-.01 and hi[1]<=g.h+.01,(lo,hi)
            compile_one(m.name)
            mdl=(BASE/'models/greenline'/(m.name+'.mdl')).read_bytes()
            bounds=np.array(struct.unpack_from('<6f',mdl,104)).reshape(2,3)
            rot=np.array([[-hi[1],lo[0],lo[2]],[-lo[1],hi[0],hi[2]]])
            assert np.allclose(rot,bounds,atol=.025),(rot,bounds)
            placements.append([m.name,g.center.tolist(),[0,-90,0],
                             np.floor(lo-.1).astype(int).tolist(),np.ceil(hi+.1).astype(int).tolist()])
    Path('props.json').write_text(json.dumps(placements,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':run()
