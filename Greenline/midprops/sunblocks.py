"""Lightweight silhouettes for mid's architectural shadow bake."""
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
from limestone import SHELF

def emit(records,swaps):
    soup=[]
    def hull(pts):
        pts=np.asarray(pts)
        soup.extend(pts[ConvexHull(pts).simplices])
    def lathe(origin,n,rings):
        t=np.linspace(0,2*np.pi,n,endpoint=False)
        ring=np.stack([np.cos(t),np.sin(t),0*t],axis=1)
        hull(np.concatenate([ring*r+[0,0,z] for r,z in rings])+origin)
    def rod(p,q,r):
        # A silhouette quad perpendicular to the target ray direction.
        p,q=np.asarray(p),np.asarray(q)
        d=np.cross(q-p,[-.45,.62,1.])
        w=r*d/np.linalg.norm(d)
        soup.extend([[p-w,p+w,q+w],[p-w,q+w,q-w]])
    def box(a,b):
        corners=np.indices((2,2,2)).reshape(3,-1).T
        hull(np.array(a)*(1-corners)+np.array(b)*corners)

    for i,k in swaps.items():
        p=records[i]
        org=np.array(p[:3])
        if k.startswith('mp_dome'):
            base=[1024*np.sign(org[0]),0,1260]
            lathe(base,32,[(312,0),(312,25),(267,54),(248,168),
                           (205,256),(139,322),(66,360),(16,372)])
            lathe(base,32,[(283,-292),(283,-57),(269,-53),(269,0)])
        if k.startswith('mp_stack'):
            lathe(org,8,[(24,0),(24,63)])
            lathe(org,10,[(47,63),(47,122)])
        if k.startswith('mp_guard'):
            width=(304 if k=='mp_guard608' else 108)-1.6
            count=9 if width>200 else 4
            axis=Rotation.from_euler('Z',p[4],degrees=True).apply([0,1,0])
            for z in [8,15.71,23.43,31.3]:
                h=org+[0,0,z]
                rod(h-width*axis,h+width*axis,1.05 if z<30 else 1.35)
            for s in np.linspace(-width,width,count):
                foot=org+axis*s
                rod(foot,foot+[0,0,32],1.22)
    for side in (-1,1):
        sign=np.array([side,side,1])
        for a,b,n in [([265,-1033,0],[790,-1033,0],4),([790,-1033,0],[1030,-793,0],3)]:
            p=np.array(a)*sign; q=np.array(b)*sign
            for z in (562,819):
                rod(p+[0,0,z],q+[0,0,z],2.42)
            for base in np.linspace(p,q,n+1):
                rod(base+[0,0,560],base+[0,0,821],2.64)
        # Natural riprap along the cliff edge.
        for row in SHELF:
            center=row[:3];r=row[3:6]
            t=np.linspace(0,2*np.pi,6,endpoint=False)
            arc=np.stack([np.cos(t),np.sin(t),np.zeros_like(t)],axis=1)
            pts=np.concatenate([arc*.96,arc*.58+[0,0,.8],[[0,0,-1],[0,0,1.]]])
            hull((center+r*pts)*sign)
        box(np.array([1018,624,544])*sign,np.array([1024,688,661])*sign)
        box(np.array([1007,641,663])*sign,np.array([1024,671,668])*sign)
        box(np.array([-16,986,673])*sign,np.array([48,994,687])*sign)
    rod([0,-256,710],[0,256,710],15.)
    tri=np.asarray(soup,dtype='<f4')
    assert np.isfinite(tri).all() and tri.shape[1:]==(3,3)
    print(len(tri),'exterior shadow proxies')
    np.save('extras.npy',tri)
