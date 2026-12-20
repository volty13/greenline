r"""White conduit jackets for Process F12's home spawns.

Run with the kit interpreter after building Greenline Mid. All staging and
StudioMDL output is private to this pack. Reuse last's sp_pearl material.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TEMP=HERE/'build'
sys.path[:0]=[str(ROOT),str(ROOT/'kit'),str(ROOT/'survey')]
from props import VMap,PROP,prop_leaves
from source_map import TF
from validation.assets import check_mdl
from occlusion.fittings import model,place

SOLID={230,231,808,809,813,1082,1083,1084,*range(1086,1092),
       *range(1096,1102),*range(1114,1118)}
FEED={1092,1093,1094,1095,1102,1103,1118,1119}
PEARL='sp_pearl'
X,Y,Z=np.eye(3)


def verify_plan(v):
    """Select by revision-specific prop ID and recheck all nearby runs."""
    ver,names,_,count,data=v.parse_props()
    assert ver==10
    selected=set()
    for i,p in enumerate(PROP.iter_unpack(data)):
        if 'pipe' not in names[p[6]]:
            continue
        x,y,z=np.multiply(p[:3],[1,1,1] if p[0]>0 else [-1,-1,1])
        if not (4229<=x<=5100 and 576<=y<=1984 and 520<=z<=1000 or
                2000<=x<=2480 and 2624<=y<=3216 and 620<=z<=1060):
            continue
        selected.add(i)
        if i in SOLID:
            assert p[9]==6 and '3pipe_' in names[p[6]]
            assert min(abs(y-1112),abs(y-1448))<.13
            assert any(np.hypot(x-a,z-b)<.01 for a,b in (
                (4239,652),(4249,716),(4259,780),(4291,790),(4323,800),(4333,864)))
        else:
            assert i in FEED and p[9]==0 and '2pipe_' in names[p[6]]
            assert z==925 and min(abs(y-1120),abs(y-1216),abs(y-1344),abs(y-1440))<.07
    assert selected==SOLID|FEED
    return count,data


def cap(m,points,normal):
    """Close each run behind the embedding wall or above the ceiling."""
    from mesh import vertex
    from fittings import smd
    mid=smd(points[:-1].mean(0))
    for a,b in zip(points,points[1:]):
        p,q=smd([a,b])
        if np.dot(np.cross(p-mid,q-mid),smd(normal))<0:
            p,q=q,p
        m.tri.append(PEARL+'\n'+''.join(vertex(v,smd(normal),(.63,.51)) for v in (mid,p,q)))


def caster(m,center,axis,side,small):
    """Keep the original bends but drop all rolled edges for the bake."""
    phi=np.linspace(0.,2*np.pi,11)[None,:,None]
    keep=np.ones(len(axis),bool)
    keep[1:-1:2]=(np.abs(axis[1:-1:2]).max(1)>.999)
    turn=np.cos(phi)*side+np.sin(phi)*np.cross(axis[keep],side)[:,None]
    skin=center[keep,None]+turn*(2.58 if small else 4.77)
    for top,bottom in zip(skin,skin[1:]):
        m.shadow.extend(np.stack([top[:-1],bottom[:-1],bottom[1:]],1))
        m.shadow.extend(np.stack([top[:-1],bottom[1:],top[1:]],1))
    for j in (0,-1):
        m.shadow.extend([[center[j],a,b] for a,b in zip(skin[j],skin[j,1:])])


def sweep(m,corners,small,offset):
    from conduit import _path
    from fittings import smd
    # One uninterrupted sweep per line. End-to-end caps on the original
    # separate six sections would produce dark z-fighting at the couplers.
    centers,tangents,path=_path(corners,5.35 if small else 10.)
    if small:
        # The ceiling pair has three visible slip joints at Y 1152, 1280
        # and 1408. Both members jog laterally around the duct recess.
        center=np.argmin(np.linalg.norm(centers-[.5+offset,0.,0.],axis=1))
        origin=path[center]-centers[center,1]
        joints=origin+np.array([-128.,0.,128.])
        stops=np.array([0.,.20,.42,1.04,1.36,1.62,1.84,2.38])
        sleeve=np.array([2.77,2.86,3.10,3.10,2.94,2.51,2.51,2.51])
        divisor=14
        side=Z
    else:
        # Original elbows are thicker on the inside of the bend. There
        # is at most .12 unit of lateral drift between the two map halves.
        # Allow for that drift and the inscribed 24-sided cylinder.
        joins=np.array([[0,offset,-64],[0,offset,64],[10,offset,74],
                        [74,offset,74],[84,offset,84]])
        d=np.linalg.norm(centers[:,None]-joins[None],axis=-1)
        assert d.min(0).max()<.01
        joints=np.r_[.56,path[d.argmin(0)],path[-1]-.47]
        stops=np.array([0.,.24,.55,2.16,2.42,2.83,3.39,4.27])
        sleeve=np.array([5.35,5.36,5.52,5.52,5.43,4.51,4.51,4.51])
        divisor=20
        side=Y
    knots=np.r_[path,(joints[:,None]+stops).ravel(),(joints[:,None]-stops).ravel()]
    s=np.unique(np.round(knots[(knots>=0)&(knots<=path[-1])],5))
    s=s[np.r_[True,np.diff(s)>.009]]
    center=np.stack([np.interp(s,path,p) for p in centers.T],-1)
    axis=np.stack([np.interp(s,path,p) for p in tangents.T],-1)
    axis/=np.linalg.norm(axis,axis=1,keepdims=True)
    at=np.min(np.abs(s[:,None]-joints),axis=1)
    r=np.interp(at,stops,sleeve)
    if not small:
        arc=(s<joints[1])|((s>joints[2])&(s<joints[3]))|((s>joints[4])&(s<joints[5]))
        r=np.where(arc,np.maximum(r,5.15),r)
    band=np.interp(at,stops,[.58,.69,1.04,.98,1.06,.69,.90,1.])
    phi=np.linspace(0.,2*np.pi,divisor+1)[None,:,None]
    normal=np.cos(phi)*side+np.sin(phi)*np.cross(axis,side)[:,None]
    p=center[:,None]+normal*r[:,None,None]
    # Baked enamel reflection and a soft occlusion band near each adjacent
    # tube. Cylindrical meridians stay continuous around all bends.
    nx,ny,nz=np.moveaxis(normal,-1,0)
    facing=-nz if small else nx
    key=np.abs(np.sum(normal*np.cross(axis,side)[:,None,:],axis=-1)) if small else np.abs(ny)
    shine=.14*np.exp(-((key-.61)/.123)**2)
    tone=.78+.133*facing+.07*nz+.052*np.sqrt(np.abs(facing))+shine
    if not small:
        tone-=np.where((offset*ny<=0),.12,.04)*ny**6
        tone-=.087*np.exp(-((p[...,0]+5.)/3.1)**2)
    else:
        tone-=.054*ny**4
    tone-=.10*np.exp(-((p[...,2]-(3. if small else 212.))/3.3)**2)
    grain=np.stack((np.clip(tone*band[:,None],.15,.991),.54-.17*nz),axis=-1)
    m.grid(PEARL,smd(p),grain,loop=True)
    cap(m,p[0],-axis[0])
    cap(m,p[-1],axis[-1])
    caster(m,centers,tangents,side,small)


def plate(m,center,a,b,n,half):
    """Rolled wall escutcheon at each triple line's two terminations."""
    from fittings import smd
    u,v=half
    corners=np.array([(u,v-1),(u-1,v),(0,v),(-u+1,v),(-u,v-1),(-u,-v+1),
                      (-u+1,-v),(0,-v),(u-1,-v),(u,-v+1),(u,v-1)])
    flat=corners[:,0,None]*a+corners[:,1,None]*b
    pos=np.array([center+flat*scale+n*height for height,scale in (
        (-.21,1.),(.35,1.),(.58,.994),(.83,.96),(.94,.91))])
    rgb=np.broadcast_to(np.array([.48,.61,.92,.82,.78])[:,None],pos.shape[:2])
    m.grid(PEARL,smd(pos),np.stack([rgb,np.full_like(rgb,.55)],-1),loop=True)
    cap(m,pos[-1],n)
    cap(m,pos[0],-n)


def make_meshes():
    from mesh import Mesh
    riser=Mesh('psu_riser')
    riser.shadow=[]
    for y in (-12.,0.,12.):
        sweep(riser,[(-10.56,y,-74.),(0.,y,-74.),(0.,y,74.),
                     (84.,y,74.),(84.,y,212.47)],False,y)
    plate(riser,[-5.,0.,-73.],Y,Z,X,(18.74,7.36))
    plate(riser,[84.,0.,212.],X,Y,-Z,(7.,18.74))
    feed=Mesh('psu_feed')
    feed.shadow=[]
    for off in (-3.5,3.5):
        out=51.5+off
        back=.5+off
        bend=160.-off
        sweep(feed,[(out,-192.31,0.),(out,-bend,0.),(back,-bend,0.),
                    (back,bend,0.),(out,bend,0.),(out,192.31,0.)],True,off)
    return riser,feed


def compile_mesh(mesh,scene):
    from mesh import SRC
    mesh.finish()
    cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(mesh.name+'.qc'))]
    run=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log=(run.stdout+run.stderr).decode('utf-8','replace')
    (SRC/(mesh.name+'.txt')).write_text(log)
    if run.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-1600:])
    rel='models/greenline/'+mesh.name+'.mdl'
    check_mdl(rel,lambda key:(TEMP/'tf'/key).read_bytes(),lambda key:key in scene.zip.NameToInfo)
    tri=model(TEMP/'tf'/rel)
    assert len(tri)==len(mesh.tri) and np.isfinite(tri).all()
    area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)
    assert np.min(area)>.00001
    print(mesh.name,len(tri),'triangles',flush=True)
    return tri


def build():
    from assemble import prop_edits,mirror
    scene=VMap(ROOT/'build/cp_process_f12.bsp')
    count,data=verify_plan(scene)
    props=[]
    casters=[]
    for mesh in make_meshes():
        tri=compile_mesh(mesh,scene)
        if mesh.name=='psu_riser':
            anchors=[[4249.,1112.,716.],[4249.,1448.,716.]]
        else:
            anchors=[[4354.,1280.,925.]]
        lo=np.floor(tri.min((0,1))-.21).tolist()
        hi=np.ceil(tri.max((0,1))+.21).tolist()
        for origin in anchors:
            entry=[mesh.name,origin,[0,0,0],lo,hi]
            props.append(entry)
            for _,p,ang,a,b in (entry,mirror(entry)):
                world=place(tri,p,ang)
                assert (world>=np.add(a,p)).all() and (world<=np.add(b,p)).all()
                leaves=prop_leaves(scene,np.add(a,p),np.add(b,p))
                assert leaves
                casters.append(place(np.asarray(mesh.shadow),p,ang))
    for f in (TEMP/'tf/models/greenline').glob('psu_*'):
        if f.suffix not in ('.mdl','.vtx','.vvd'):continue
        target=HERE/f.relative_to(TEMP)
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,target)
    (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n')
    swaps={i:'hide' for i in sorted(FEED)}
    original=scene.gl
    change,_=prop_edits(scene,['spawnpipes'],swaps)
    scene.gl=change
    _,names,_,total,new=scene.parse_props()
    scene.gl=original
    assert total==count+6
    for i,p in enumerate(PROP.iter_unpack(new)):
        if i>=count:
            assert p[9]==0 and names[p[6]].startswith('models/greenline/psu_')
        elif i in FEED:
            assert p[9]==0 and names[p[6]]=='models/greenline/sp_blank.mdl'
        else:
            start=i*PROP.size
            assert new[start:start+PROP.size]==data[start:start+PROP.size]
    print('All existing solid props unchanged. Added six non-solid visual runs.')
    (HERE/'replacements.json').write_text(json.dumps(swaps,indent=2)+'\n')
    proxy=np.concatenate(casters).astype('<f')
    assert np.isfinite(proxy).all()
    assert (np.linalg.norm(np.cross(proxy[:,1]-proxy[:,0],proxy[:,2]-proxy[:,0]),axis=1)>.0001).all()
    np.save(HERE/'casters.npy',proxy)
    print(len(proxy),'simplified caster triangles')


if __name__=='__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    build()
