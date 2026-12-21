"""Check the mid and choke ramp intersections in a built Greenline F12 map.

The projected fronts are independent triangle fans. Test both the geometric
sampling rule and the actual RGBExp32 lighting that the engine interpolates.
"""
from pathlib import Path
import argparse
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid import daylight,contacts
from midground import ground
from room import Atlas,VMap
from second import daylight as yard
from sun import decode


def choke_edge(s):
    """Locate the road/ramp intersection in world space and both UV spaces."""
    i=11017
    g=daylight.terrain(s,i)
    # Road UVs are assigned on the original quad before displacement.
    corners=s.xyz[i]
    first=np.argmin(np.linalg.norm(corners[:,:2]-g[0,0,:2],axis=1))
    a,b,c,d=np.roll(corners,-first,axis=0)
    y,x=(np.indices(g.shape[:2])/(len(g)-1))[...,None]
    flat=((1-x)*a+x*d)*(1-y)+((1-x)*b+x*c)*y
    hits=[]
    for tri,uv in zip(yard.mesh(g),yard.mesh(flat)):
        gap=(tri-s.xyz[7852][0])@s.v.norm[7852]
        for j in range(3):
            if (gap[j]<0)==(gap[j-1]<0):continue
            t=gap[j]/(gap[j]-gap[j-1])
            at=np.column_stack((tri,uv))
            p=at[j]*(1.-t)+at[j-1]*t
            if s.lo[7852,1]<=p[1]<=s.hi[7852,1]:hits.append(p)
    pts=np.array(sorted(hits,key=lambda p:p[0]))
    x=np.arange(644.,700.,.05)
    assert pts[0,0]<x[0] and x[-1]<pts[-1,0]
    line=np.stack([np.interp(x,pts[:,0],col) for col in pts.T],axis=1)
    return line[:,:3],line[:,3:]


def silhouette(s):
    """Measure the shadow edge on either side of the same visible join."""
    from functools import lru_cache
    from scipy.ndimage import gaussian_filter1d,map_coordinates
    import struct
    v=s.v
    @lru_cache(maxsize=3)
    def red(mat):
        data=v.zip.read('materials/'+mat+'.vtf')
        assert struct.unpack_from('<I',data,52)[0]==2
        w,h=struct.unpack_from('<HH',data,16)
        return np.frombuffer(data,'u1')[-w*h*3:].reshape(h,w,3)[:,:,0]
    def edge(i,p):
        t=v.tinfo[v.faces[i]['tx'],:8].reshape(2,4)
        uv=p@t[:,:3].T+t[:,3]
        values=map_coordinates(red(v.mats[i]),(uv[:,1]-.5,uv[:,0]-.5),order=1,output='f')
        a,b=np.median(values[:45]),np.median(values[-45:])
        assert abs(b-a)>68,(i,a,b)
        levels=gaussian_filter1d((values-a)/(b-a),3.)
        steps=np.flatnonzero((levels[1:]>=.5)&(levels[:-1]<.5))
        assert len(steps)==1,(i,steps)
        j=steps[0]
        return np.interp(.5,levels[j:j+2],abs(p[j:j+2,0]))
    gaps=[]
    # Only the RED road crosses the roof shadow. BLU is shaded at the foot.
    ramp,road=choke_edge(s)
    gaps.append(abs(edge(7852,ramp)-edge(11017,road)))
    for sign,ids in [(1,(7862,7863,7857,7854,7852)),(-1,(9235,9228,9227,9237,9236))]:
        for y,i,j in [(1216,ids[0],ids[1]),(1320,ids[2],ids[3]),(1408,ids[3],ids[4])]:
            x=np.arange(698.,776.,.05)
            p=np.stack(np.broadcast_arrays(sign*x,sign*y,624.),axis=1)
            gaps.append(abs(edge(i,p)-edge(j,p)))
    print(f'Choke shadow offset {gaps[0]:.3f} HU at the road, {max(gaps[1:]):.3f} HU maximum at the six upper joins')
    assert max(gaps)<.5,gaps


def inspect(bsp):
    s=Atlas(bsp)
    silhouette(s)
    targets=((ground.BEVELS,ground.COURT),(yard.CHOKE,(11002,11017)))
    for ramps,faces in targets:
        triangles=np.array([s.xyz[k][[0,t,t+1]] for k in ramps
                            for t in range(1,len(s.xyz[k])-1)])
        checked=0
        for i in faces:
            face=bsp.faces[i]
            w,h=face['lsize']+1
            g=daylight.terrain(s,i)
            pts=contacts.terrain_point(g,h,w).reshape(-1,3)
            z=yard.terrain_height(triangles,pts[:,:2])
            q=pts.copy()
            contacts.overlap(s,i,q,ramps)
            assert np.array_equal(q[:,:2],pts[:,:2]),i
            assert np.max(abs(q[:,2]-np.maximum(pts[:,2],z)))<.005,i
            assert contacts.overlap(s,i,q,ramps)==0,i
            # The first covered lightmap row bleeds onto visible paving.
            # Exclude distant buried cells and the walls at either side.
            x=abs(pts[:,0])
            sample=(z-pts[:,2]>=.65)&(z-pts[:,2]<9.)
            sample&=(x<558 if i in ground.COURT else (x>657)&(x<836))
            if not sample.any():continue
            for channel,exposure in ((53,1.),(8,.91)):
                data=np.frombuffer(bsp.lumps[channel],'u1',w*h*4,offset=int(face['lofs']))
                light=decode(data.reshape(-1,4))[sample].mean(1)/exposure
                assert light.min()>235 and light.max()<520,(i,channel,light.min(),light.max())
            checked+=int(sample.sum())
        assert checked==(158 if ramps==ground.BEVELS else 16),checked
        print(len(ramps),'ramp faces,',checked,'edge samples checked in HDR and LDR')


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('bsp',type=Path,nargs='?',default=ROOT/'build/second/cp_process_f12.bsp')
    inspect(VMap(args.parse_args().bsp))
