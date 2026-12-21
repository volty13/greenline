"""Matte limestone in the three small lawns on each side of the control point.

All lighting samples stay on the original shell planes. The gameplay and
shadow hulls are independent of this refinement of the shading mesh.
"""
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from mesh import vertex
from mid.daylight import SUN


def units(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-10)


def receivers(t,n):
    # Split pairs along their longest edge until the lighting varies smoothly
    # between vertices at eye level. New samples stay precisely on each facet.
    faces=[]
    parent=[]
    keep=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)>.01
    group=np.flatnonzero(keep)
    work=t[keep]
    while len(work):
        length=np.linalg.norm(work-np.roll(work,1,1),axis=2)
        edge=length.argmax(1)
        small=length.max(1)<=18.
        faces.append(work[small])
        parent.append(group[small])
        split=np.flatnonzero(~small)
        if not len(split):break
        order=(edge[split,None]+np.array([0,1,2]))%3
        a,b,c=np.moveaxis(work[split[:,None],order],1,0)
        mid=(a+c)*.5
        work=np.concatenate([np.stack((a,b,mid),1),np.stack((mid,b,c),1)])
        group=np.tile(group[split],2)
    tri=np.concatenate(faces)
    ref=np.concatenate(parent)
    exact=units(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]))
    plane=exact[ref]
    assert np.min(np.sum(plane*n[ref],axis=1))>=0.
    gap=np.einsum('ij,ikj->ik',plane,tri-t[ref,0:1])
    assert np.max(abs(gap))<.00001
    p,ids=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    ids=ids.reshape(-1,3)
    # Weight by the angle subtended at the corner so small sliver triangles
    # at the rounding of a ledge do not pull the normal towards a sharp tip.
    a=units(np.roll(tri,1,1)-tri)
    b=units(np.roll(tri,2,1)-tri)
    angle=np.arccos(np.clip(np.einsum('ijk,ijk->ij',a,b),-1.,1.))
    ns=np.zeros_like(p)
    np.add.at(ns,ids,plane[:,None,:]*angle[...,None])
    ns=units(ns)
    # Wider bevels soften silhouette shading while retaining the broad planes.
    dist,near=cKDTree(p).query(p,k=13,distance_upper_bound=19.)
    near=np.minimum(near,len(p)-1)
    weight=np.exp(-(dist/11.)**2)
    weight*=np.clip((ns[near]*ns[:,None]).sum(2),0.,1.)**2
    weight/=np.maximum(weight.sum(1,keepdims=True),.00001)
    ns=units(ns*.40+.60*np.einsum('ij,ijk->ik',weight,ns[near]))
    assert np.min(np.linalg.norm(ns,axis=1))>.99
    return p,ids,ns,plane,weight,near


def height(scene,origin,xyz):
    from grove import raster
    # The grade varies by up to 36 units across the footprints. Measure
    # against the local displacement in place of one fixed base per stone.
    low=origin[:2]-230.
    h=raster(scene.land,low,230)
    h=ndimage.map_coordinates(h,((xyz[:,:2]-low)*.5).T[::-1],order=1,mode='nearest')
    return np.maximum(xyz[:,2]-np.where(np.isfinite(h),h,0.),0.)


def light_scene(scene):
    # If a complete courtyard bake exists, use its existing geometry once,
    # including overhead trim and deck. A first pass uses the private scene.
    cache=Path(__file__).resolve().parents[1]/'build/second/work/light.npz'
    if cache.exists():
        with np.load(cache,allow_pickle=False) as data:
            tri=data['tri']
        active=(abs(tri[:,:,1]).max(1)>1200)&(abs(tri[:,:,1]).min(1)<3300)
        active&=(abs(tri[:,:,0]).max(1)>200)&(abs(tri[:,:,0]).min(1)<3330)
        active&=(tri[:,:,2].max(1)>366)&(tri[:,:,2].min(1)<1960)
        tri=np.ascontiguousarray(tri[active],'f')
        # A stale cache predating any boulder must never erase its own shade.
        probe=np.array([t[0].mean(0) for _,t,_,play in scene.rocks if play])
        d,_=cKDTree(tri.mean(1)).query(probe)
        if np.max(d)<.01:return tri
    return np.ascontiguousarray(np.concatenate([scene.world,*scene.shadows]),'f')


def limestone(scene):
    records=[]
    for m,t,n,play in scene.rocks:
        if play:records.append((m,*receivers(t,n)))
    if not records:return
    p=np.concatenate([q[1] for q in records])
    normals=np.concatenate([q[3] for q in records])
    tri=light_scene(scene)
    day=scene.sun(p,normals,tri)
    ao=scene.ambient(p,normals,tri)
    shift=0
    for m,p,ids,ns,plane,weight,near in records:
        def filter_at_vertex(values):
            g=values[shift:shift+len(p)]
            return .61*g+.39*np.sum(weight*g[near],axis=1)

        visibility=filter_at_vertex(day)[ids]
        obscured=filter_at_vertex(ao)[ids]
        shift+=len(p)
        base=np.exp(-height(scene,m.origin,p)/19.)[ids]
        normal=units(.49*ns[ids]+.51*plane[:,None])
        up=normal[:,:,2]
        light=np.maximum(0.,normal@SUN)
        direct=light**.66 * visibility
        # Three scales of subtle weathering anchored in world coordinates
        # continue across the seams between lit triangles.
        x,y,z=p.T
        mineral=(.022*np.sin(.087*x+.063*y-.039*z)+
                 .012*np.sin(.161*y+.092*z+.031*x)+
                 .008*np.cos(.24*z-.081*y+.151*x))[ids]
        grain=.020*np.sin(plane[:,0]*22.+plane[:,2]*31.-plane[:,1]*19.)
        tone=.515+.128*up+.248*direct+.049*np.tanh(direct*7.)
        tone+=.89*mineral+grain[:,None]
        tone-=np.minimum(.29,.34*obscured)+.088*base
        warm=.082+.66*np.tanh(5.*direct)+.087*base+mineral*2.35
        uv=np.stack([np.clip(tone,.185,.945),np.clip(warm,.026,.89)],2)
        mesh=p[ids]-m.origin
        for face,ns,colors in zip(mesh,normal,uv):
            m.pos.extend(face)
            m.tri.append('mp_limestone\n'+''.join(vertex(*q) for q in zip(face,ns,colors)))
