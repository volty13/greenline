"""Two small gardens for Process, on the lobby dais and inside the equipment bay.

Run kit/python-portable/python.exe -B passbotany/build.py from Greenline.
Build the visual models privately. The original ramps, rail, clip hulls and
console collision remain in place. The retired decorations are in passprops.
"""
import ctypes
import json
import os
from pathlib import Path
import shutil
import sys
from math import cos, sin, pi

if sys.platform == 'win32':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x40)
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TEMP=ROOT/'build/passages/botany'
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from props import VMap, PROP, prop_leaves
from occlusion.fittings import model
from validation.assets import check_mdl, check_vtf

DAIS=[2156.,688.,592.]
BAY=[2648.,936.,576.]
Z=np.array([0.,0.,1.])

# Three loose groups. The combined roots sit at the exact center of the bed
# in both axes. Taller shoots, short fans and stones alternate along the walk.
COURT_CANES=(
    (-10,-99,77,1.95,(-4,-5),[92,-52,25]),
    (6,-86,96,2.25,(-1,-9),[-12,124,-53,43]),
    (-7,-69,86,1.68,(2,6),[74,-65,42]),
    (3,-12,71,1.62,(4,-8),[-120,57]),
    (-8,2,108,2.3,(-2,3),[-27,80,-103,26]),
    (11,11,81,1.8,(2,10),[110,0,-94]),
    (-7,66,103,2.1,(1,-5),[-46,76,-88,0]),
    (3,81,87,2.04,(4,9),[-62,98,19]),
    (9,106,58,1.35,(1,1),[32,115]))
DESK_CANES=((-2,-6,45.,1.55,(1.,-.7),[119,163],.59),
            (5,0,54.,1.62,(-1.,.6),[-119,-32,149],.58),
            (-3,6,37.,1.06,(-1.,.2),[60,216],.49))
COURT_ROCKS=((-9,-40,17,18,24,5),(10,-32,10,9,10,4),(16,-48,8,7,9,6),
             (-12,33,8,14,10,7),(9,42,13,12,16,5),(-12,103,10,9,9,6))
DESK_ROCKS=((8,-6,3.,4.,4.,5),(-10,6,3.,4.,5.,5),(3,10,3.,4.,3.,5))
COURT_FERNS=((8,-111,.93),(15,-74,.77),(-22,-58,.81),(-21,-14,.73),
             (17,2,.75),(1,29,.76),(15,59,1.07),(-10,112,.81),(20,92,.61))
DESK_FERNS=((-7,-6,.57),)


def materials():
    from textiles import write_model_texture, uv, gauss, sm, fbm
    from scipy.spatial import cKDTree
    u,v=uv(256,128)
    colors=np.array([[255,252,239],[236,237,230],[156,159,153],[92,93,85],
                     [176,165,144],[163,161,146],[138,143,128],[115,119,108]])
    t=(.08+.96*u+.012*fbm(u,v,16,12,4))[...,None]
    paint=colors[(v*8).astype(int)]*t
    write_model_texture('pb_ceramic',paint,clamp=True,plus={'$noshadow':1})
    # Uneven rounded basalt gravel, with a contact halo under the feature
    # rocks and bamboo. Bake into one top sheet per bed for clean mipmaps.
    for little in (False,True):
        x,y=uv(256,256 if little else 1024)
        p=np.stack(((x-.5)*(40 if little else 80),(y-.5)*(40 if little else 270)),axis=-1)
        rng=np.random.default_rng(823)
        sites=(rng.random((380 if little else 3350,2))-.5)*[48 if little else 94,48 if little else 282]
        warp=np.stack([fbm(x,y,26,32,3,seed=k) for k in (3,7)],axis=-1)
        dist,idx=cKDTree(sites).query(p+.12*warp,k=2)
        d,e=dist.transpose(2,0,1)
        light=sm(.02,.85,e-d)**.65
        amp=rng.uniform(.54,1.27,len(sites))[idx[...,0]]
        side=p[...,0]-sites[idx[...,0],0]
        tone=.2+amp*light*(.70+.22*gauss(d/1.1)+.14*side)
        tone+=.055*fbm(x,y,42,60,4)
        # Derive contact shadows from the same layout as the model.
        canes,rocks,ferns=(DESK_CANES,DESK_ROCKS,DESK_FERNS) if little else (COURT_CANES,COURT_ROCKS,COURT_FERNS)
        assert np.allclose(np.mean([row[:2] for row in canes],axis=0),[0.,0.])
        shade=1.
        for a,b,w,h,*_ in rocks:
            shade*=1.-.82*gauss((p[...,0]-a)/(1.31*w))*gauss((p[...,1]-b)/(1.31*h))
        for a,b,_,r,*_ in canes:
            d=np.hypot(p[...,0]-a,p[...,1]-b)
            shade*=1.-.58*gauss(d/(r*1.63))-.28*gauss(d/(r*4.8))
        for a,b,s in ferns:
            shade*=1.-.72*gauss(np.hypot(p[...,0]-a,p[...,1]-b)/(s*8.))
        rgb=(tone*shade)[...,None]*[65,68,61]
        write_model_texture('pb_grit'+str(int(little)),rgb,clamp=True,plus={'$noshadow':1})


def shell(model,little):
    """A continuous ceramic lip, recessed foot and bevel catching overhead light."""
    w,h,r,z=(20.,20.,18.75,28.) if little else (40.,135.,28.,40.)
    def ring(inset,height,n=7):
        a=np.linspace(0,pi/2,n)
        pts=np.column_stack(((w-r)+(r-inset)*np.cos(a),(h-r)+(r-inset)*np.sin(a)))
        points=np.vstack([pts,pts[::-1]*[-1,1],-pts,pts[::-1]*[1,-1],pts[:1]])
        return np.c_[points,np.full(len(points),height)]
    layers=[(4.5,-.17,.23),(4.5,2.1,.38),(1.2,2.37,.59),(.71,2.9,.75),
            (.25,z-4.9,.9),(.33,z-4.17,.78),(.88,z-3.98,.43),
            (.88,z-3.53,.39),(.31,z-3.32,.82),(.05,z-2.94,.94),
            (0.,z-.78,.95),(.33,z-.29,.995),(.9,z,1.),
            (3.,z,.97),(3.4,z-.37,.77),(3.5,z-3.9,.25)]
    pts=np.array([ring(i,b) for i,b,_ in layers])
    adj=np.gradient(pts,axis=1)
    bright=np.array([v for _,_,v in layers])[:,None]
    # Both locations open toward the middle of the hall.
    gain=(adj[...,1]*(1.-2*little)+.31*adj[...,0])/np.linalg.norm(adj,axis=-1)
    model.coat(pts,0,bright*(.926+.074*gain),True)
    top=ring(3.35,z-3.52)
    inner=top*[.0006,.0006,1.]
    p=np.stack([top,inner])
    model.grid('pb_grit'+str(int(little)),p,p[...,:2]/[2*w,2*h]+.5,loop=True)
    # Opaque low-poly proxy, including the flat top beneath the leaves.
    a,b=ring(.24,-.1,4),ring(.24,z,4)
    for i in range(len(a)-1):
        model.cast.extend([[a[i],b[i],b[i+1]],[a[i],a[i+1],b[i+1]],
                           [Z*z,b[i],b[i+1]]])
    return z-3.52


def outcrop(m,center,size,tone):
    """Low faceted warm limestone. Lift the shaded side with soft reflected green."""
    t=np.linspace(0,2*pi,10)[:-1]
    q=1.+m.rng.uniform(-.135,.135,t.shape)
    slabs=[]
    for z,r in [(-.28,.94),(.23,1.),(.72,.76),(.91,.42),(1.,.0004)]:
        p=np.column_stack((q*r*np.cos(t)+.23*z,q*r*np.sin(t)-.11*z,
                           z+m.rng.uniform(-.12,.12,len(t))*r))
        slabs.append(np.vstack([p,p[:1]])*size+center)
    for l,(a,b) in enumerate(zip(slabs,slabs[1:])):
        for i in range(len(t)):
            p=np.array([a[i:i+2],b[i:i+2]])
            n=np.cross(p[0,1]-p[0,0],p[1,0]-p[0,0])
            value=.62+.29*np.dot(n,[.35,-.36,1])/np.linalg.norm(n)+m.rng.uniform(-.043,.043)
            shade=np.array([.22,.71,.95,1.,1.])[l:l+2,None]
            m.coat(p,tone,value*shade)
            if max(size)>9 and l<3:
                m.cast.extend([[a[i],b[i],a[i+1]],[a[i+1],b[i+1],b[i]]])


def horiz(angle):
    return np.array([cos(angle),sin(angle),0.])


def blade(m,p,end,bow,width,tone,twist,short=False):
    """Fold and twist around a curved midrib, narrowed at the base."""
    f=np.array([0.,.42,.78,1.]) if short else np.array([0.,.19,.46,.74,.91,1.])
    u=np.cross(end,Z)
    u/=np.linalg.norm(u)
    turn=np.cross(u,end)/np.linalg.norm(end)
    angle=twist*(f-.3)+m.rng.uniform(-.55,.55)
    breadth=(np.sin(f*pi)**.77+.023)*(.63-.24*f)*width
    spine=p+np.outer(f,end)+np.outer(4*f*(1.-f),bow)
    left=(np.outer(np.cos(angle),u)+np.outer(np.sin(angle),turn))*breadth[:,None]
    crease=(np.outer(np.cos(angle),turn)-np.outer(np.sin(angle),u))*(.31*breadth[:,None])
    mesh=np.stack([spine-left,spine+crease,spine+left],axis=1)
    m.grid('gd_blade',mesh,np.stack(np.meshgrid([.01,.5,.99],(tone+.92-.85*f)/8.),axis=-1))


def spray(m,base,angle,length,lift,light):
    rng=m.rng
    f=np.array([0.,.20,.46,.69,.88,1.])
    d=horiz(angle)
    side=horiz(angle+pi/2)
    axis=base+np.outer(f,d*length+Z*lift)+np.outer(4*f*(1-f),Z*length*.17+side*.65)
    m.tube('gd_culm',axis,[.44,.36,.25,.19,.14,.08],4,vmap=(3.91-.77*f)/8)
    for i in range(1,len(f)):
        for sign in (-1,1):
            size=length*rng.uniform(.6,1.)*(1.025-f[i]*.21)
            a=angle+sign*rng.uniform(.46,1.28)*(1.-f[i]*.42)
            l=size*rng.uniform(.58,.93)
            end=horiz(a)*l+Z*size*(rng.uniform(-.52,.17)-f[i]*.48)
            bend=size*(Z*rng.uniform(.16,.29)+side*sign*.083)
            tone=int(np.clip(light+rng.choice([-2,-1,-1,0,0,0,1,1]),1,6))
            blade(m,axis[i],end,bend,size*rng.uniform(.17,.254),tone,rng.uniform(-1.3,1.3))
    # One soft shadow lobe for each leaf fan, rather than a solid crown.
    a=axis[2]
    b=axis[-1]+d*length*.48-Z*length*.31
    u=side*length*.35
    m.cast.extend([[a,axis[-2]+u,b],[a,b,axis[-2]-u]])


def bamboo(m,foot,height,radius,tilt,angles,scale=1.):
    rng=m.rng
    n=int(round(height/14.5))
    f=np.linspace(0,1,n+1)
    f[1:-1]+=rng.uniform(-.105,.105,n-1)/n
    p=foot+np.outer(f,Z*height)+np.outer(f**1.42,np.r_[tilt,0.])
    p+=np.outer(np.sin(pi*f),horiz(rng.random()*2*pi)*height*.015)
    p[0,2]-=.7
    # Mirror the sheen toward the open part of the room and offset the
    # highlight per cane. The left group catches a little more window light.
    phase=.64 if m.name=='pb_desk' else -2.24+.88*sin(foot[1]*.162)
    for k,(a,b) in enumerate(zip(p,p[1:])):
        r=radius*(1.-.58*f[k]**1.9)
        d=b-a
        q=np.array([0.,.08,.14,.17,1.015])
        tone=min(4+int(foot[1]<0),2+k)
        m.tube('gd_culm',a+np.outer(q,d),r*np.array([1.,1.11,1.095,1.,.96]),
               n=9,vmap=(tone+.96-.9*q)/8.,rot=phase)
    for w in ([1.,0.,0.],[0.,1.,0.]):
        v=radius*np.array(w)
        m.cast.extend([[p[0]-v,p[0]+v,p[-1]+v*.6],[p[0]-v,p[-1]-v*.6,p[-1]+v*.6]])
    for j,angle in enumerate(angles):
        k=n-len(angles)+j+1
        spray(m,p[k],np.deg2rad(angle),scale*rng.uniform(14.,21.),scale*rng.uniform(4.,12.),
              int(rng.choice([3,4,4,5])))


def fern(m,foot,size):
    rng=m.rng
    for i in range(9):
        angle=i*2*pi/9+rng.uniform(-.23,.23)
        d=horiz(angle)
        side=horiz(angle+pi/2)
        length=size*rng.uniform(12.,20.)
        f=np.linspace(0.,1.,9)
        end=d*length+Z*length*rng.uniform(-.22,.68)
        arch=Z*rng.uniform(.37,.65)*length
        axis=foot+np.outer(f,end)+np.outer(4*f*(1-f),arch)
        m.tube('gd_culm',axis[[0,2,4,6,8]],[.27,.20,.14,.12,.065],3,
               vmap=np.linspace(2.94/8,2.06/8,5))
        for j in range(2,9):
            for sign in (-1,1):
                length2=length*(1.-f[j]*.64)*.42
                branch=(.62*d+side*sign*.85+Z*(.55-f[j]))*length2
                tone=int(rng.choice([1,2,2,2,3,3,4]))
                blade(m,axis[j],branch,Z*length2*.13,length2*.31,tone,.625,True)


def garden(m):
    z=shell(m,False)
    for x,y,w,h,t,c in COURT_ROCKS:
        outcrop(m,[x,y,z],[w,h,t],c)
    for _ in range(39):
        x,y=m.rng.uniform([-29,-109],[29,109])
        d=m.rng.uniform(1.75,4.4)
        outcrop(m,[x,y,z],[d,1.25*d,.62*d],int(m.rng.choice([3,6,7])))
    for x,y,h,r,tilt,branches in COURT_CANES:
        bamboo(m,[x,y,z],h,r,tilt,branches)
    for x,y,size in COURT_FERNS:
        fern(m,[x,y,z-.32],size)


def desktop(m):
    z=shell(m,True)
    for x,y,w,h,t,c in DESK_ROCKS:
        outcrop(m,[x,y,z],[w,h,t],c)
    # A shorter counterpart in the clipped end of the equipment recess.
    for x,y,h,r,tilt,branches,scale in DESK_CANES:
        bamboo(m,[x,y,z],h,r,tilt,branches,scale)
    for x,y,size in DESK_FERNS:
        fern(m,[x,y,z-.25],size)


def build():
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    from mesh import Mesh,compile_one
    class Bed(Mesh):
        def __init__(self,name):
            super().__init__('pb_'+name)
            self.rng=np.random.default_rng(14)
            self.cast=[]
        def grid(self,mat,p,uv,**kw):
            p=np.asarray(p)
            super().grid(mat,p[...,[1,0,2]]*[1.,-1.,1.],uv,**kw)
        def coat(self,p,row,light,loop=False):
            uv=np.empty(p.shape[:2]+(2,))
            uv[...,0]=np.clip(light,.03,.995)
            uv[...,1]=(row+.5)/8
            self.grid('pb_ceramic',p,uv,loop=loop)

    scene=VMap(ROOT/'build/cp_process_f12.bsp')
    records=list(PROP.iter_unpack(scene.parse_props()[-1]))
    for i in [1013,1004,577,635]:
        assert records[i][9]==0
    materials()
    props=[]
    casts=[]
    for name,p,draw in [('court',DAIS,garden),('desk',BAY,desktop)]:
        m=Bed(name)
        draw(m)
        m.finish()
        compile_one(m.name)
        rel=f'models/greenline/{m.name}.mdl'
        path=TEMP/'tf'/rel
        check_mdl(rel,lambda file:(TEMP/'tf'/file).read_bytes(),
                  lambda file:(TEMP/'tf'/file).is_file() or file in scene.zip.NameToInfo)
        world=model(path).reshape(-1,3)+p
        lo,hi=world.min(0),world.max(0)
        print(m.name,len(m.tri),'triangles',lo.round(3),hi.round(3),flush=True)
        if p==DAIS:
            assert (lo>=[2112.1,550.,591.71]).all() and (hi<=[2206.,838.,756.]).all()
            assert world[:,:2].sum(1).max()<3027.5
        else:
            assert (lo>=[2624.,911.55,575.7]).all() and (hi<=[2671.9,959.8,675.]).all()
        for side in (-1,1):
            xyz=world*[side,side,1.]
            assert prop_leaves(scene,xyz.min(0)-.5,xyz.max(0)+.5)
            casts.append((np.asarray(m.cast)+p)*[side,side,1])
        props.append([m.name,p,[0,0,0],(lo-p-.5).tolist(),(hi-p+.5).tolist()])

    for path in (TEMP/'tf').rglob('pb_*'):
        if path.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):continue
        if path.suffix=='.vtf': check_vtf(path.read_bytes(),path.name)
        out=HERE/path.relative_to(TEMP)
        out.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(path,out)
    tri=np.concatenate(casts).astype('<f4')
    assert np.isfinite(tri).all() and tri.shape[1:]==(3,3)
    assert np.min(np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1))>.00001
    np.save(HERE/'casters.npy',tri)
    (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n')
    print(len(tri),'caster triangles on both sides')


if __name__=='__main__':build()
