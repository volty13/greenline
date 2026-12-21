"""Light receivers at the stock intersections of paving and displacement terrain.

The courtyard is a set of overlapping solids. Source interpolates lighting from
the hidden ground under a bevel onto the exposed ground beside it. Trace from
the upper surface within the actual brush outline, in world space. Keep the
terrain UVs, BSP vertices, surface normals and collision intact.
"""
import numpy as np


def terrain_point(grid,h,w):
    # A bilinear patch can dip underneath the actual checkerboard mesh.
    # Sample its exact triangles, including points on the last row/column.
    extent=len(grid)-1
    y,x=np.linspace(0,extent,h,dtype='f')[:,None],np.linspace(0,extent,w,dtype='f')[None,:]
    u,v=np.minimum(x.astype(int),extent-1),np.minimum(y.astype(int),extent-1)
    a,b=x-u,y-v
    c=np.where((u+v)%2==0,np.minimum(a,b),np.maximum(0.,a+b-1.))
    return (grid[v,u]*(1.-a-b+c)[...,None]+grid[v,u+1]*(a-c)[...,None]
            +grid[v+1,u]*(b-c)[...,None]+grid[v+1,u+1]*c[...,None]).astype('f')


def overlap(s,i,p,ramps):
    """Raise only covered lighting samples. Return the number corrected."""
    q=p.reshape(-1,3)
    assert np.shares_memory(q,p)
    # The displacement can move horizontally beyond the base quad at choke.
    lo,hi=q[:,:2].min(0),q[:,:2].max(0)
    total=0
    for j in ramps:
        poly=s.xyz[j]
        lower,upper=poly[:,:2].min(0)-.01,poly[:,:2].max(0)+.01
        if (hi<lower).any() or (lo>upper).any():continue
        normal=s.v.norm[j]
        assert normal[2]>.85 and s.v.faces[i]['disp']>=0
        # The mitres on the diagonals only occupy part of the rectangle.
        x,y=q[:,0],q[:,1]
        ids=np.flatnonzero((x>=lower[0])&(x<=upper[0])&(y>=lower[1])&(y<=upper[1]))
        if not len(ids):continue
        xy=q[ids,:2]
        center=poly[:,:2].mean(0)
        inside=np.ones(len(xy),bool)
        for a,b in zip(poly[:,:2],np.roll(poly[:,:2],-1,axis=0)):
            dx,dy=b-a
            inward=np.array([-dy,dx],'f')
            if (center-a)@inward<0:inward=-inward
            inside&=((xy[:,0]-a[0])*inward[0]+(xy[:,1]-a[1])*inward[1]>=-.01*np.hypot(dx,dy))
        ids=ids[inside]
        height=poly[0,2]-(q[ids,:2]-poly[0,:2])@normal[:2]/normal[2]
        height=height.astype(q.dtype,copy=False)
        below=height>q[ids,2]
        # The ray tracer applies its own sub-unit normal bias. There is no
        # extra lift on the exposed side to displace real shadow boundaries.
        q[ids[below],2]=height[below]
        total+=int(below.sum())
    return total
