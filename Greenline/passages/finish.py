"""Material assignments for Process F12's six mirrored connector routes."""
import json
from pathlib import Path
import struct
from collections import Counter
import numpy as np
from middle import Exterior, surfaces_for
from passages import from_mid, from_last, inlays, reserve

ROOT=Path(__file__).resolve().parents[1]
WINDOWS=('passit','passwater','passflank','passcanopy','passvista','spawnroof','spawngarden','passbrook')
BROOK_BANK={7208,7209,9295,9296}
LIGHTS=('passlights','spawnlight')
PACKS=('passprops',*LIGHTS,'passglass','passmarks','passbotany',*WINDOWS,
       'spawnconsole','spawnprops','spawnpipes','passcove')

def manifest(folder,key,default=()):
    file=ROOT/folder/(key+'.json')
    data=json.loads(file.read_text()) if file.exists() else default
    if folder=='passlights' and key in ('props','emit'):
        # A roof opening replaces its old light, including the baked emitter.
        omit={tuple(p) for p in manifest('passcanopy','omit')}
        if key=='props':
            return [prop for prop in data if tuple(prop[1]) not in omit]
        return [light for light in data
                if (*light[0][:2],light[0][2]+4.25) not in omit]
    return data

def opposite(entry):
    """Place the paired model before computing its PVS leaves and lighting origin."""
    from assemble import mirror
    from passcove.layout import elevation
    other=mirror(entry)
    if entry[0].startswith('pcv_'):
        other[1][2]+=elevation(entry[0][4:],-1)
    return other

def fixtures(key):
    return [entry for folder in LIGHTS for entry in manifest(folder,key)]

def approach(s):
    """Reclaim the four planar wall runs across the old truss boundary."""
    # Each jamb contained three old steel-door fillers. The wall is flat, so
    # the whole course, including the 16u strip above, shares one projection.
    ok=(((s.ct[:,0]==608)&(s.nrm[:,0]==1))|((s.ct[:,0]==864)&(s.nrm[:,0]==-1)))
    ok&=(s.high[:,1]>1072)&(s.high[:,1]<=1320)&(s.low[:,1]>=1072)
    ok&=(s.skins!='metaltrim02')&(s.lo[:,2]>=624)
    chosen={int(i) for i in np.flatnonzero(ok) if s.typ[i]=='world'}
    assert len(chosen)==52 and {7764,7765,7779,9143,9144,9156}<=chosen,chosen
    return chosen

# The rollout crosses the original Last cut at x=2688 half way along
# one plane. Carry its finish onto the two door returns and lintels.
ROLLOUT=((6244,6228,6226,6227,6230,6229),(10213,10210,10211,10212,10222,10221))
# Wrap the upper stripe around both lintels and the three walls of
# the boiler recess. The lower stripe ends at the original door trims,
# then resumes at the opposite jamb on both sides of the raised floor.
# Both ends have an extra 16-unit wall fragment on RED.
BOILER_TURNS=((6885,6987,6985,6986,6971,6978,6975,6981,6973,6999,7000,7002,6882),
              (9863,10063,10062,10061,10060,10086,10085,10087,10058,10064,10065,10066,9870))
# Use one sheet across each door. On the right, the glass folds onto
# the white court wall and continues to the skylight. Keep that backing
# uniform on both sides of the short coplanar cut at Y=1088.
STAIR_FINISH={6984:'stair',7001:'stair'}
for left,*middle,right in BOILER_TURNS:
    STAIR_FINISH[left]='landing'
    STAIR_FINISH.update(dict.fromkeys(middle,'stair'))
    STAIR_FINISH[right]='return'
STAIR_RETURN=STAIR_FINISH.keys()-{6987,10063,7002,10066,6885,9863,6882,9870}
LAST_RETURN={i for run in ROLLOUT for i in run[3:]}

def refinished(s):
    return approach(s)|reserve.supply(s)|LAST_RETURN|STAIR_RETURN

def survey(s):
    left=from_mid.select(s)
    right=from_last.select(s)
    assert not left.keys() & right.keys()
    routes=left|right
    spawn=reserve.select(s)
    assert routes.keys().isdisjoint(spawn)
    routes.update(spawn)
    assert not routes.keys() & (set(s.ids)|set(surfaces_for(s)))
    routes.update(dict.fromkeys(approach(s),'choke'))
    supplies=reserve.supply(s)
    assert supplies<=surfaces_for(s).keys()
    routes.update(dict.fromkeys(supplies,'supply'))
    for turn in ROLLOUT:
        assert all(routes[i]=='upper' for i in turn[:3])
        assert all(i in s.ids and s.skins[i].startswith('concretewall012') for i in turn[3:])
    routes.update(dict.fromkeys(LAST_RETURN,'upper'))
    assert all(i in s.ids and s.skins[i].startswith('concretewall012') for i in STAIR_RETURN)
    routes.update(dict.fromkeys(STAIR_RETURN,'lobby'))
    # These two original lamp strips still belonged to the stock hall
    # beyond the former cut at x=2688. Keep its painted ceiling intact.
    for i in (11962,11963):
        assert s.skins[i]=='blue003' and i in s.ids
        routes[i]='upper'
    # Ignore the three collapsed stock triangles on the stair stringers.
    for i in list(routes):
        if s.v.faces[i]['lofs']<0 and s.v.faces[i]['area']<=0.01:
            del routes[i]
    return dict(sorted(routes.items()))

def material(s,i,route):
    skin=str(s.skins[i])
    nz=s.v.norm[i,2]
    x,y,z=s.ct[i]
    rise=np.ptp(s.xyz[i][:,2])
    if route=='choke' and abs(s.nrm[i,0])==1 and s.ct[i,0] in (608,864) and skin!='metaltrim02':
        return 'band'
    if i in (4451,4658):return 'telemetry'
    if skin=='steeldoor001' and s.typ[i]=='func_brush':return 'hatch'
    if i in (2711,2716):return 'emblem'
    if skin in ('white001','blue003') or skin.startswith('dust_gradient'):return 'hidden'
    if s.typ[i]=='func_door':
        # All moving slats use the same world pitch, including the shorter
        # forward shutters. Local door origins are accounted for in axes().
        return 'shutter' if s.v.faces[i]['area']>10000 and abs(nz)<.01 else 'trim'
    # The exposed side of each sloping roof girder is only 8 units thick.
    # A horizontal panel bevel cuts a diagonal streak through the flange.
    if route=='flank' and skin=='wall011h' and s.lo[i,2]>=748:return 'white'
    if route=='supply':
        if skin.startswith('concretefloor'):return 'mg_stone'
        if skin.startswith('concretewall'):return 'store'
        if skin=='metaldoor001':return 'ceiling'
        if skin=='metaltrim01':return 'trim'
        return 'white'
    if route in ('home','forward'):
        # Include the 8-unit inset border of the old spawn logo in the same
        # floor projection. Keep the door reveals and ceiling trim plain.
        if nz>.95 and z<=680.1:return 'floor'
        if skin.startswith(('metaltrim','computerwall004','ibeam')):return 'white'
        if nz<-.80:return 'ceiling'
        if abs(nz)>.02:return 'white'
        return 'return' if route=='home' else 'forward'
    if skin.startswith('metaltruss'):return 'truss'
    if skin.startswith('metalgrate'):return 'grate'
    if skin.startswith('metaltrack'):return 'riser' if rise<=16.1 else 'trim'
    if route=='lobby' and skin=='ground_04':return 'white'
    if i in STAIR_FINISH:return STAIR_FINISH[i]
    # Leave the divider behind the direction sign white. The two lime
    # arrows belong against the light panel, well clear of the ribbon.
    if i in (506,1528):return 'wall'
    if i in (7008,10070):return 'trim'
    if skin=='floorplate01' and nz>.95:
        return 'trim' if route in ('sewer','it') else 'floor'
    if skin.startswith('computerwall'):
        return 'trim' if skin.endswith(('004','007')) else 'white'
    if skin.startswith(('ibeam','steeldoor','metaltrim','floorplate')):
        if skin=='metaltrim02' and z>820:return 'trim'
        return 'white'
    if skin.startswith('wood_bridge'):
        return 'mg_stone' if nz>.80 else 'white'
    if skin.startswith(('imetal','metalpanel')):
        if nz>.80 and s.lo[i,2]<=745:return 'mg_stone'
        return 'white' if nz>-.8 else 'ceiling'
    if nz<-.30:return 'ceiling'
    if nz>.80:
        return 'mg_stone' if s.lo[i,2]<=750 else 'white'
    if abs(nz)>.02:return 'white'
    if skin.startswith(('concretefloor','ground_04','floor_tile')) and rise<=18.05:
        return 'riser'
    if skin.startswith('glass'):raise ValueError(f'Unresolved window {i}')
    if skin.startswith('officedoor'):return 'white'
    if route=='choke':return 'band'
    if route=='sewer':return 'wash'
    # Keep the landing aligned with the upper course of the adjoining
    # split-level panel. The lower chamfer carries the lobby course.
    if i in (6890,9872,6885,9863):return 'wing'
    if i in (7158,7159,9936,9937):return 'wall'
    if i in (7144,7147,9916,9917):return 'white'
    # Keep a clean reveal around the miniature court. Its opposite wall
    # uses the same low ribbon as the storage room one floor higher.
    if i in BROOK_BANK:return 'store'
    if i in (7284,7285,9402,9403):return 'wing'
    if route=='upper':return 'wing'
    if route=='it':
        # The low dogleg and the underpass return to the last-point datum.
        # High bays turn at the bridge pier beneath the clerestory.
        if (y<512 or (y>1280 and z<675)):return 'return'
        return 'wing'
    if route=='lobby' and y>=1392 and s.lo[i,2]>=703.95 and x!=2624:return 'wing'
    return 'return'

def select(s,routes):
    hide={i for pack in ('passglass','spawnlight',*WINDOWS) for i in manifest(pack,'hide')}
    assert hide<=routes.keys(),hide-routes.keys()
    keys={i:('hidden' if i in hide else material(s,i,r)) for i,r in routes.items()}
    # Keep one paving pitch on both inclines. Continue last's white
    # porcelain into the lobby, including the IT crossover on level 2.
    for i,k in keys.items():
        if k=='mg_stone' and routes[i] in ('lobby','upper','flank','it'):
            keys[i]='floor'
        # The BLU clerestory is exactly four units lower than RED. Match
        # the glass sill and head along that entire gallery, even at turns.
        if k=='wing':
            # The two narrow lobby returns share the IT bridge stripe.
            if routes[i] in ('lobby','upper') and i not in (6875,8527):keys[i]='landing'
            elif s.side[i]<0:keys[i]='loft'
    for i,k in keys.items():
        assert k=='hidden' or s.v.faces[i]['lofs']>=0,(i,k)
    return keys

class Finish(Exterior):
    def __init__(self,v):
        super().__init__(v)
        for k,values in inlays.SPECS.items():
            name='greenline/gp_'+k
            assert name not in v.names
            self.lookup.pop(k,None)
            self.meta[k]=(name,*values)
        self.meta['riser']=self.meta['mg_stone']
        self.alias={'riser':'mg_stone'}
        self.highres={}
        self.unlit={'telemetry','hidden'}

    def axes(self,s,i,k):
        _,w,h,su,sv=self.meta[k]
        if k in ('telemetry','hatch','emblem'):
            # Right and up are defined in the viewing plane, even on BLU.
            # The panels are made in world space, but the door mesh is local.
            n=s.v.norm[i]
            u=np.array([-n[1],n[0],0.])
            width,height=np.ptp(s.xyz[i]@u),np.ptp(s.xyz[i][:,2])
            p=s.c[i]
            a=np.zeros((2,4),'f')
            a[0,:3]=u*(w/width)
            a[1,2]=-h/height
            a[:,3]=[w/2,h/2]-a[:,:3]@(p-s.pivot[i])
        elif k in (*inlays.COURSES,'riser','ceiling','white','trim'):
            # The same projection and origin on a whole plane, even where an
            # old brush cut or func_brush changes the local model origin.
            n=s.v.norm[i]
            a=np.zeros((2,4),'f')
            if abs(n[2])>.55:
                a[0,0]=su
                a[1,1]=sv
            else:
                u=np.array([-n[1],n[0]])
                u/=np.linalg.norm(u)
                if u[np.argmax(abs(u))]<0:u*=-1
                a[0,:2]=u*su
                a[1,2]=-sv
                a[1,3]=(624 if k=='riser' else 1024)*sv
                if i in BROOK_BANK:a[1,3]-=96*sv
            if k=='ceiling' and abs(s.c[i,0])>2048:a[:,:3]*=s.flip[i]
            a[:,3]+=a[:,:3]@s.pivot[i]
        elif k in ('floor','wall'):
            import design
            a=design.axes(s,i,k,su,sv)
        else:
            a=super().axes(s,i,k)
        return a

    def tx(self,s,i,k,lm):
        old=int(self.v.faces[i]['tx'])
        flags=int(self.v.tflags[old])&~(0x800|0x10)
        a=self.axes(s,i,k)
        material=self.alias.get(k,k)
        if i in self.highres:
            panel=self.highres[i]
            a=panel.project(a)
            material=panel.name
        data=self.entry(material)
        return self.put(struct.pack('<16fii',*a.ravel(),*lm,flags,data))
