"""Verify compiled window geometry after build.py, without running TF2."""
import ctypes as ct
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).parent.resolve()))
from survey import HERE, WINDOWS, VMap, miter, rotation, verify_joints
from props import prop_leaves
from occlusion.fittings import model, place
from occlusion import trace

CONNECTED={'mw_return','mw_wrap','mw_terrace','mw_oriel_a','mw_oriel_b','mw_oriel_c'}

def check_rays(triangles,points,directions):
    """Trace against only the compiled hull and glazing of this room."""
    run=ct.CDLL(str(trace.DLL)).gl_sun
    u,w=ct.c_size_t,ct.c_void_p
    run.argtypes=[w,u,w,w,u,w,w,u,u]
    run.restype=ct.c_int
    tri,p,rays=[np.ascontiguousarray(q,'f') for q in (triangles,points,directions)]
    assert tri.shape[1:]==(3,3) and p.shape[1:]==rays.shape[1:]==(3,)
    normal=np.zeros_like(p)
    out=np.empty(len(p),'f')
    status=run(tri.ctypes.data,len(tri),p.ctypes.data,normal.ctypes.data,len(p),
               out.ctypes.data,rays.ctypes.data,len(rays),6)
    assert status==0,status
    assert not out.any(),('Light leak near',p[out>0][:5])

def check_rooms():
    verify_joints()
    vm=VMap()
    rooms={}
    entries={name:spec for name,*spec in json.loads((HERE/'props.json').read_text())}
    rng=np.random.default_rng(42)
    for name,p,yaw,w,h,depth,_ in WINDOWS:
        key='gallery' if name in CONNECTED else name
        triangles,samples,leaves=rooms.setdefault(key,([],[],{}))
        # The long return is described on the far side of the court.
        mirror=np.array([-1,-1,1] if name=='mw_return' else [1,1,1])
        for tag in (name,name+'_lens'):
            origin,angles,lo,hi=entries[tag]
            pts=model(HERE/'tf/models/greenline'/f'{tag}.mdl')
            world=place(pts,origin,angles)
            assert (world>=np.add(origin,lo)).all() and (world<=np.add(origin,hi)).all()
            triangles.append(world*mirror)
            if name=='mw_wing':
                # Active corridor at x >= 1280 and z <= 960 under the wing.
                clear=(world[:,:,0].max(axis=1)<1280.)|(world[:,:,2].min(axis=1)>960.)
                assert clear.all(),('Wing crosses corridor',world[~clear][:2])
            if name in CONNECTED-{'mw_return','mw_wrap'}:
                assert world[:,:,1].max()<1184.,'Terrace crosses the rear wall'
            # Matching BSP leaves prevent a partial room from appearing on
            # approach, including when a door changes the visible clusters.
            for side in (-1,1):
                bounds=(np.array([lo,hi])+origin)*mirror*[side,side,1]
                ids=set(prop_leaves(vm,*np.sort(bounds,axis=0)))
                assert ids and ids==leaves.setdefault(side,ids),(tag,side,ids)
        x,y,z=rng.uniform([4.75,5.5,4.75],[w-4.75,depth-6.,h-4.75],(3600,3)).T
        if name=='mw_wing':
            z=np.where(y>54.,np.maximum(z,54.1),z)
        local=miter(np.stack([x,y,z],axis=1),name,w)-[w*.5,0,h*.5]
        samples.append((local@rotation(yaw).T+p)*mirror)
    rays=rng.normal(size=(121,3))
    rays/=np.linalg.norm(rays,axis=1,keepdims=True)
    for label,(triangles,samples,leaves) in rooms.items():
        points=np.concatenate(samples)
        check_rays(np.concatenate(triangles),points,rays)
        print(label,len(points)*len(rays),'rays enclosed, leaves per side',
              len(leaves[1]),len(leaves[-1]))

if __name__=='__main__':
    check_rooms()
