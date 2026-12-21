"""Clearance, lighting and stratified outcrops for the Process second yard."""
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull,HalfspaceIntersection
from scipy.spatial.transform import Rotation

from mesh import Mesh,vertex
from source_map import TF
from mid.daylight import SUN
from midprops.limestone import surface


def piece(scene,name,origin):
    m=Mesh('sg_'+name)
    m.origin=np.array(origin,float)
    scene.items.append(m)
    return m


def gauges(required):
    """Measure support distances in the local installation without extracting
    any models or material files. The new envelopes are formed by intersecting
    a separate set of tangent planes. They have their own topology and UVs.
    """
    file=TF/'tf/tf2_misc_dir.vpk'
    index=file.read_bytes()
    _,version,size=struct.unpack_from('<3I',index)
    start=12 if version==1 else 28
    p=start
    wanted=set(required)
    def word():
        nonlocal p
        end=index.index(0,p)
        value=index[p:end].decode('utf-8','replace')
        p=end+1
        return value

    while ext:=word():
        while folder:=word():
            while stem:=word():
                _,prefix,part,offset,n,_=struct.unpack_from('<IHHIIH',index,p)
                p+=18
                name=folder+'/'+stem+'.mdl'
                if ext=='vvd' and name in wanted:
                    hdr=index[p:p+prefix]
                    source=file if part==32767 else file.with_name(f'tf2_misc_{part:03d}.vpk')
                    with source.open('rb') as f:
                        f.seek(offset+(start+size if part==32767 else 0))
                        hdr+=f.read(n)
                    assert hdr[:4]==b'IDSV'
                    size0=struct.unpack_from('<I',hdr,16)[0]
                    off=struct.unpack_from('<I',hdr,56)[0]
                    pts=np.ndarray((size0,3),'<f4',hdr,off+16,(48,4))
                    yield name,pts
                    wanted.remove(name)
                    if not wanted:return
                p+=prefix
    if wanted:raise ValueError(wanted)


def faceted(pts):
    hull=ConvexHull(pts)
    tri=pts[hull.simplices]
    n=hull.equations[:,:3]
    area=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    flip=np.einsum('ij,ij->i',area,n)<0
    tri[flip]=tri[flip][:,[2,1,0]]
    good=np.linalg.norm(area,axis=1)>.0005
    return tri[good],n[good]


def jacket(pts):
    # A spiral sampling of directions avoids regular rings around the rim.
    # The six extra planes limit growth along the main silhouette axes.
    count=243 if np.ptp(pts,axis=0).max()>240 else 173
    a=np.arange(count,dtype=float)
    z=(a+.5)*2/count-1.
    r=np.sqrt(1-z*z)
    up=np.eye(3)
    dirs=np.vstack((np.stack((r*np.cos(a*2.39996),r*np.sin(a*2.39996),z),1),up,-up))
    center=pts.mean(0)
    extent=np.max((pts-center)@dirs.T,0)
    envelope=HalfspaceIntersection(np.column_stack([dirs,-extent-.68]),np.zeros(3))
    tri,n=faceted(envelope.intersections+center)
    distance=np.einsum('ij,ij->i',n,tri[:,0])
    assert np.min(distance-np.max(pts@n.T,0))>.655
    return tri,n


def fitted(scene,ids):
    wanted={scene.names[scene.props[i][6]] for i in ids[1][:-1]}
    measures=dict(gauges(wanted))
    for sign,group in ids.items():
        for i in group:
            p=scene.props[i]
            asset=scene.names[p[6]]
            assert p[9]==6 and 'cliff_wall_' in asset
            m=piece(scene,'stone_'+str(i),p[:3])
            if asset in measures:
                # The exposed forest rocks use their run's clearance gauges.
                pose=Rotation.from_euler('ZYX',[p[4],p[3],p[5]],degrees=True)
                tri,n=jacket(pose.apply(measures[asset]))
            else:
                # One of the map author's packed boulders has a deep undercut.
                # Use Mid's existing veneer treatment on this same boulder.
                assert asset=='models/props_process/cliff_wall_06.mdl'
                tri,n,_=surface(scene.src,asset,p)
                flip=np.einsum('ij,ij->i',np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),n)<0
                tri[flip]=tri[flip][:,[2,1,0]]
            tri=tri+m.origin
            scene.shadows.append(tri)
            scene.rocks.append((m,tri,n,True))
            scene.fescue.append((m,tri,sign,i))


def outcrop(scene,m,sign,block,seed):
    # Broad, tilted benches with staggered breaks. Each unit stands out of
    # the next, rather than a procession of isolated conical boulders.
    rng=np.random.default_rng(seed)
    points=[]
    for x,y,z,rx,ry,rz,lean in block:
        orientation=rng.uniform(-1.3,1.3)
        rings=[]
        for h,width,count in ((-1.,.68,6),(-.38,1.,7),(.41,.90,7),(.86,.61,6),(1.,.28,5)):
            a=orientation+np.arange(count)*np.pi*2/count+rng.uniform(-.135,.135,count)
            xy=np.column_stack([np.cos(a),np.sin(a)])*width*rng.uniform(.85,1.12,(count,1))
            rise=h+rng.uniform(-.076,.076,count)-xy[:,0]*.125
            xy[:,0]+=lean*rise
            xy[:,1]+=.14*rise
            rings.append(np.column_stack([xy,rise])*[rx,ry,rz]+[x,y,z])
            orientation+=.38
        cloud=np.concatenate(rings)
        if m.name.startswith('sg_bench_1'):
            # The diagonal retaining wall reaches z904. Keep the low strata
            # tucked behind its coping and give the upper strata an overhang.
            threshold=np.maximum(3072.,4224.-cloud[:,0])
            v=np.clip(.22*(cloud[:,2]-904.),-35.,68.)
            inset=8.+7.*np.cos(.047*x+.031*cloud[:,0]-.023*cloud[:,2])
            cloud[:,1]=np.maximum(cloud[:,1],threshold+24.+inset-v)
        cloud*=np.array([sign,sign,1.])
        points.append(faceted(cloud))
    tri,n=(np.concatenate(seq) for seq in zip(*points))
    scene.shadows.append(tri)
    scene.rocks.append((m,tri,n,False))


def shade(scene):
    # Shade whole facets from the same outdoor sun as Mid; the vertex
    # gradient adds warm bounce at the foot and cooler occluded joints.
    from patina import limestone
    limestone(scene)
    background=[row for row in scene.rocks if not row[-1]]
    samples=[]
    normals=[]
    for _,tri,n,_ in background:
        samples.append((tri*.81+tri.mean(1,keepdims=True)*.19).reshape(-1,3))
        normals.append(np.repeat(n,3,axis=0))
    p=np.concatenate(samples)
    rays=scene.sun(p,np.concatenate(normals)).reshape(-1,3)
    start=0
    for m,tri,n,_ in background:
        light=rays[start:start+len(tri)]
        start+=len(tri)
        nd=n@SUN
        sun=np.maximum(nd[:,None],0)*(.62*light+.38*light.mean(1,keepdims=True))
        z=tri[...,2]
        rise=np.clip((z-z.min())/max(48.,.45*np.ptp(z)),0.,1.)
        tint=.58+.138*n[:,2:3]+.28*np.sqrt(sun)+.058*np.tanh(sun*10.)
        tint*=.69+.31*rise
        # Weathering follows broad faces to avoid noise on the small chips.
        tint+=.021*np.sin(n[:,0:1]*18.+n[:,1:2]*5.-n[:,2:3]*12.)
        heat=.24+.57*np.tanh(7*sun)+.14*(1.-rise)
        uv=np.stack([np.clip(tint,.16,.99),np.clip(heat,.11,.95)],2)
        for face,normal,c in zip(tri-m.origin,n,uv):
            if np.linalg.norm(np.cross(face[1]-face[0],face[2]-face[0]))<.01:continue
            m.pos.extend(face)
            m.tri.append('mp_limestone\n'+''.join(vertex(x,normal,r) for x,r in zip(face,c)))
