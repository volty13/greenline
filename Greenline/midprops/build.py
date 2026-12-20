"""Build the Process F12 (revision 106) mid metalwork and faceted limestone.

Run in Greenline/midprops with ../kit/python-portable/python.exe -B build.py.
No files in the original TF2 installation are modified.
"""
import json
from pathlib import Path
import struct
import sys
import numpy as np
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
if Path.cwd()!=HERE:
    raise RuntimeError('Run from Greenline/midprops')
sys.path[:0]=[str(HERE),str(HERE.parent/'kit'),str(HERE.parent/'survey')]
from source_map import VMap
from props import PROP,prop_leaves
from mesh import compile_one
from canopy import dome,chimney,rails,trunk,fence,entrance,surface,links,service
import limestone
import sunblocks


def choices(records,names):
    clean={232,233,238,239,780,781,782,783,835,837,899,920,
           1245,1246,1247,1250,1255,1256,1290,
           1292,1293,1296,1297,1298,1299,1300,1301}
    swaps={i:'hide' for i in clean}
    for i,p in enumerate(records):
        x,y,z=p[:3]
        kind=Path(names[p[6]]).stem
        if abs(x)>1350 or abs(y)>1680:continue
        end='east' if x>0 else 'west'
        if kind=='observatory_dome':
            swaps[i]='mp_dome_'+end
        if kind=='chimney006':
            swaps[i]='mp_stack_'+end
        if kind in ('handrail216','handrail608'):
            swaps[i]='mp_guard'+kind[8:]
            if i in (1274,1279):swaps[i]+='_to_corner'
        if kind in ('security_fence32','security_fence128','security_fence256','security_fence512'):
            swaps[i]='mp_screen'+kind[14:]
        if kind=='industrial_pipe01_256_01' and i in (1294,1295):
            swaps[i]='mp_trunk'
    for i in swaps:
        assert records[i][9]==0,('solid prop',i)
    assert len(set(swaps.values()))==13
    return swaps

def check(m):
    mdl=HERE/'tf/models/greenline'/f'{m.name}.mdl'
    b=mdl.read_bytes()
    assert b[:4]==b'IDST' and struct.unpack_from('<I',b,152)[0]&16
    bounds=np.array(struct.unpack_from('<6f',b,104)).reshape(2,3)
    p=np.asarray(m.pos)[:,[1,0,2]]*[-1.,1.,1.]
    # StudioMDL includes the bone origin in model bounds even for offset props.
    want=np.stack([np.minimum(p.min(0),0),np.maximum(p.max(0),0)])
    assert np.max(np.abs(bounds-want))<.32,(m.name,bounds,want)
    crc=struct.unpack_from('<I',b,8)
    for ext,off in [('.vvd',8),('.dx90.vtx',16)]:
        sidecar=mdl.with_suffix(ext).read_bytes()
        assert struct.unpack_from('<I',sidecar,off)==crc
    n,offset=struct.unpack_from('<II',b,204)
    for j in range(n):
        pos=offset+j*64
        start=pos+struct.unpack_from('<I',b,pos)[0]
        key=b[start:b.index(0,start)].decode('ascii')
        root=next((x for x in (HERE,HERE.parent/'survey')
                   if (x/'tf/materials/models/greenline'/f'{key}.vmt').is_file()),None)
        assert root, (key,m.name)
        assert (root/'tf/materials/models/greenline'/f'{key}.vtf').read_bytes()[:4]==b'VTF\0'
    return bounds

def build():
    scene=VMap()
    ver,names,sub,count,data=scene.parse_props()
    assert ver==10 and count==1353
    assert struct.unpack_from('<I',scene.raw,1032)[0]==106
    records=list(PROP.iter_unpack(data))
    swaps=choices(records,names)
    sunblocks.emit(records,swaps)
    print(Counter(swaps.values()),flush=True)
    surface()
    units=[dome(1,records[738]),dome(-1,records[1270]),trunk(),
           rails(216),rails(608),rails(216,join=True),chimney(True),chimney(False)]
    units.extend(fence(length) for length in (32,128,256,512))
    assert {m.name for m in units}==set(swaps.values())-{'hide'}
    rocks=list(limestone.make(scene,names,records))
    rocks.extend(limestone.outcrop(side) for side in (-1,1))
    rocks.extend(links(side) for side in (-1,1))
    individuals=[(m,p,0) for m,p in rocks]
    lamp=entrance()
    individuals.extend([(lamp,[15.6339,993.32,679.935],270.),(lamp,[-17.,-995.26,682.737],90.)])
    door=service()
    for sign in (-1,1):
        individuals.append((door,[1024.*sign,656.*sign,544.],180. if sign>0 else 0.))
        for x,y,yaw in ((1116,256,90),(1116,-256,270),(1116,1024,270)):
            individuals.append((door,[sign*x,sign*y,912.],(yaw+(0 if sign>0 else 180))%360))
    units.extend([m for m,p in rocks]+[lamp,door])
    for m in units:m.finish()
    with ThreadPoolExecutor(max_workers=2) as pool:
        for name in pool.map(compile_one,[m.name for m in units]):
            print(name,flush=True)
    bounds={m.name:check(m) for m in units}
    unique=[]
    from scipy.spatial.transform import Rotation
    for m,p,yaw in individuals:
        rot=Rotation.from_euler('Z',yaw,degrees=True)
        a,b=rot.apply(bounds[m.name])
        lo=np.minimum(a,b); hi=np.maximum(a,b)
        assert prop_leaves(scene,lo+p,hi+p)
        unique.append([m.name,p,[0,yaw,0],lo.tolist(),hi.tolist()])
    # Check that both roof axes land precisely above the glazed cylinders.
    for i in [738,1270]:
        p=records[i]
        m=next(m for m in units if m.name==swaps[i])
        xyz=np.asarray(m.pos)[:,[1,0,2]]*[-1.,1.,1.]
        world=Rotation.from_euler('Z',p[4],degrees=True).apply(xyz)+p[:3]
        center=.5*(world.max(0)+world.min(0))
        assert np.allclose(center[:2],[np.sign(p[0])*1024,0],atol=.01)
    Path('unique.json').write_text(json.dumps(unique,indent=2)+'\n')
    Path('replacements.json').write_text(json.dumps(swaps,indent=2,sort_keys=True)+'\n')
    print(len(swaps),'non-solid swaps,',len(unique),'new casings,',len(units),'models validated.')

if __name__=='__main__':build()
