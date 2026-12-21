"""Build passage-only dressing from Greenline Mid. Run in Greenline/passprops
with ../kit/python-portable/python.exe -B build.py. The installed map is read
only. No model or material is exported from the stock BSP or the game's VPKs.
"""
import ctypes
import os
import shutil
import sys
import json
import struct
from pathlib import Path
from itertools import product

if sys.platform=='win32':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation

HERE=Path(__file__).resolve().parent
if Path.cwd()!=HERE:
    raise RuntimeError('Run from Greenline/passprops')
ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT/'kit'),str(ROOT/'survey'),str(ROOT)]
from props import VMap, PROP, prop_leaves
from mesh import compile_one
from room import Atlas
import conduit
import finish
import hvac
import instruments


MID=ROOT/'build/cp_process_f12.bsp'
MODELS=HERE/'tf/models/greenline'


def twin(stem,prop):
    label=conduit.variant(stem,prop).rsplit('_',1)[1]
    return hvac.twin(stem.removeprefix('2pipe_'),label)


def line(stem,prop):
    key=conduit.variant(stem,prop)
    # Only the horizontal lines at (133,1311) need the upward-facing variant.
    if key in ('sp_line_straight_256_ceiling','sp_line_straight_256_riser'):
        m=conduit.conduit(key)
        m.name=key.replace('sp_line','pc_line')
        return m
    return key


def model_plan(records,names):
    """IDs in the stock revision 106 sprp. Do not select by abs(x):
    the sewer crosses x=0 and the teams differ in which props are solid.
    """
    plan={}
    def add(indices,expected,body):
        for i in indices:
            p=records[i]
            name=Path(names[p[6]]).stem
            assert name.startswith(expected) and i not in plan,(i,name)
            plan[i]=body(name,p) if callable(body) else body

    # Lighting belongs to the separate ceiling fixture pass.
    add([833,832,840,843,841,842],'exit_sign01','sp_exit')
    add([1014,1003],'handrail216','sp_rail_point')
    add([695,682,641,724],('mop_and_bucket','crank01'),'hide')
    add([*range(998,1003),*range(1015,1020)],
        ('binder','tv00','work_table','barrel'),'hide')  # Planted display, behind glass

    # Utility closets and the twin sets of observation desks.
    add([730,812,967,971,991,985],'computer_industrial','sp_service')
    # Use the same monochrome glass on every metered cabinet.
    # This includes the second pump panel and the cases by the two IT desks.
    screen=instruments.service()
    add([1052,968,992,731,733,984],'computer_industrial',screen)
    add([1159,1161,1186,1207,1212,1215],'sp_service_display',screen)
    # Both banks retain the two solid stock cabinets. Put the meters
    # on the inner leaves at y=-1880 and y=-1952, opposite RED's pair.
    add([639],'computer_industrial',finish.cabinet(inner=48.))
    add([642],'computer_industrial',finish.cabinet(inner=0.))
    add([969,989,573,658],'control_room_console01',instruments.console(0))
    add([970,988,574,657],'control_room_console',instruments.console(2))
    add([575,633],'terminal_chair','sp_taskseat')
    add([576,634],'computer_printer',finish.station(False))
    # The clipped end of the instrument bay and the raised lobby plinth
    # now hold passbotany's two plantings, in the old decoration footprints.
    add([577,635],'computer_low','hide')
    add([1013,1004],'water_machinery4','hide')
    add([1187,1148],'water_machinery3',hvac.separator())

    # Locker-height cases, shelving and small accessories. Keep the 80-unit
    # pitch of the two stacked cases under IT's upper landing.
    add([707,709,693,694,721,723,1078,1079,898,950],'miningcrate001',
        finish.case('case',22.31,36.98,39.12))
    add([722,1080],'miningcrate002',finish.case('case_square',26.82,23.48,43.32))
    add([708,710,838,691,692,839],'pallet001',finish.pallet())
    add([698,690],'water_barrel_cluster',finish.pack())
    add([718,927],'barrel_crate_half',finish.rack(True))
    add([719,926,1259,951],'barrel_crate',finish.rack(False))
    add([720,1077],'wood_pile',finish.shelf())
    add([696,681],'sink001',finish.utility())
    add([1260,1261,1266,1267],'oildrum',finish.drum())

    add([699,701,702,687,688,683,515,516,517,1350,678,679,680,677],'2pipe_',twin)
    add([700,703,704,715,716,717,976,977,978,686,685,684,1284,1285,1286,
         990,987,986],'3pipe_',line)
    add([1009,1010,1007,1008,1257,1258,1268,1269],'industrial_pipe01_256',hvac.steam(256))
    add([1011,1006],'industrial_pipe01_corner160',hvac.steam(160))
    add([1012,1005],'industrial_pipe01_corner128',hvac.steam(128))
    add([705,706,725,726,727,728,729,737,811,689,735,736,*range(1055,1061),
         892,893,896,897,962,963,964,965,966,972,973,974,928,929,930,932,
         980,981,982,983,184,185,187,188,189,190,192,193],
         ('vent_system_straight','vent_system_corner'),lambda stem,p:hvac.duct(stem))
    add([697,894,895,931,933],'vent_system_vent',hvac.grille(False))
    add([186,191],'vent_system_vent03',hvac.grille(True))
    return dict(sorted(plan.items()))


def compile_checked(m,bsp):
    # Rebuild changed models only. This keeps local iterations light.
    source=HERE/'stems'/(m.name+'.smd')
    old=source.read_bytes() if source.exists() else None
    m.finish()
    path=MODELS/(m.name+'.mdl')
    if not path.is_file() or source.read_bytes()!=old or '--force' in sys.argv:
        compile_one(m.name)
    data=path.read_bytes()
    assert data[:4]==b'IDST' and struct.unpack_from('<I',data,152)[0]&16
    for ext,off in [('.vvd',8),('.dx90.vtx',16)]:
        side=path.with_suffix(ext).read_bytes()
        assert side[off:off+4]==data[8:12]
    n,offset=struct.unpack_from('<II',data,204)
    for i in range(n):
        pos=offset+i*64
        start=pos+struct.unpack_from('<I',data,pos)[0]
        key=data[start:data.index(0,start)].decode('ascii')
        for ext in ('.vmt','.vtf'):
            rel='materials/models/greenline/'+key+ext
            assert rel in bsp.zip.NameToInfo or (HERE/'tf'/rel).is_file(),(key,ext)
    xyz=np.vstack([np.asarray(m.pos)[:,[1,0,2]]*[-1.,1.,1.],np.zeros(3)])
    expected=np.stack([xyz.min(0),xyz.max(0)])
    actual=np.array(struct.unpack_from('<6f',data,104)).reshape(2,3)
    assert np.abs(actual-expected).max()<.30,(m.name,expected,actual)
    print(m.name,len(m.tri),'tris',flush=True)
    return actual


def build():
    scene=VMap(MID)
    atlas=Atlas(scene)
    assert tuple(atlas.c[4451])==(1092.,320.,663.)
    ver,names,_,count,data=scene.parse_props()
    assert ver==10 and count>=1353
    rec=list(PROP.iter_unpack(data))
    plan=model_plan(rec,names)
    unique=[]
    swaps={}
    shadows=[]
    local={}
    for m in plan.values():
        if isinstance(m,str):continue
        if m.name in local:assert local[m.name].tri==m.tri
        local[m.name]=m
    (HERE/'tf').mkdir(exist_ok=True)
    instruments.materials()
    shutil.copyfile(ROOT/'kit/gameinfo.txt',HERE/'tf/gameinfo.txt')
    bounds={n:compile_checked(m,scene) for n,m in local.items()}
    for i,m in plan.items():
        p=rec[i]
        name=m if isinstance(m,str) else m.name
        if name not in bounds:
            base='sp_blank' if name=='hide' else name
            model=scene.zip.read('models/greenline/'+base+'.mdl')
            bounds[name]=np.array(struct.unpack_from('<6f',model,104)).reshape(2,3)
        origin=np.asarray(p[:3])
        angles=p[3:6]
        rot=Rotation.from_euler('ZYX',[p[4],p[3],p[5]],degrees=True)
        if p[9]==0:
            swaps[i]=name
        else:
            assert p[9]==6 and name!='hide'
            # Avoid coincident shoulders on the two matching 80-unit-pitch
            # control desks and on the 40-unit-pitch adjacent storage cases.
            # Offset only the cosmetic jacket by a fraction of a unit
            # where the map author stacked or intersected stock objects.
            if i in (574,657):origin+=rot.apply([0,.31,-.23])
            if i in (707,694):origin+=rot.apply([0,.44,.24])
            if i in (693,709):origin+=rot.apply([0,-.23,-.13])
            if i in (692,708):origin+=rot.apply([.18,0,0])
            if i in (735,705):origin+=rot.apply([0,.12,0])
            if i in (722,1080):origin+=rot.apply([.12,0.,-.11])
            if i in (718,927):origin+=rot.apply([-.20,0.,-.18])
            if i in (1005,1012):origin+=rot.apply([.13,0.,-.14])
            if i in (1008,1009):origin+=rot.apply([.12,0.,0.])
            vertices=rot.apply(np.array(list(product(*bounds[name].T))))
            lo=vertices.min(0)-.16
            hi=vertices.max(0)+.16
            assert prop_leaves(scene,origin+lo,origin+hi),(i,name)
            unique.append([name,origin.tolist(),list(angles),lo.tolist(),hi.tolist()])
        patches=getattr(m,'shadow',[])
        if name.startswith('pc_instrument'):
            desk=finish.Finish('proxy')
            desk.caster([-40.,-32.85,0],[40.,2.,36.])
            desk.caster([-40.,-32.85,36.],[40.,29.,42.])
            desk.caster([-40.,-29.,42.],[40.,8.,65.])
            patches=desk.shadow
        if patches:
            patches=rot.apply(np.asarray(patches).reshape(-1,3))+origin
            shadows.extend(patches.reshape(-1,3,3))

    # Assemble an in-memory static prop table and check all gameplay data.
    from assemble import prop_edits
    Path('unique.json').write_text(json.dumps(unique,indent=2)+'\n')
    gl,_=prop_edits(scene,['passprops'],swaps)
    old=scene.gl
    scene.gl=gl
    _,dictionary,_,total,newdata=scene.parse_props()
    scene.gl=old
    out=list(PROP.iter_unpack(newdata))
    assert len(out)==total==count+len(unique)
    for i,p in enumerate(rec):
        if i not in swaps:
            assert newdata[i*72:(i+1)*72]==data[i*72:(i+1)*72]
        else:
            assert p[9]==0 and out[i][9]==0 and p[:6]==out[i][:6]
            key='sp_blank' if swaps[i]=='hide' else swaps[i]
            assert dictionary[out[i][6]]=='models/greenline/'+key+'.mdl'
    assert all(p[9]==0 for p in out[count:])
    tri=np.asarray(shadows,'<f4')
    assert tri.shape[1:]==(3,3) and np.isfinite(tri).all()
    assert (np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>.00001).all()
    np.save('casters.npy',tri)
    Path('replacements.json').write_text(json.dumps(swaps,indent=2)+'\n')
    print(len(local),'new models',len(swaps),'non-solid substitutions',len(unique),
          'solid prop jackets',len(tri),'caster triangles')


if __name__=='__main__':build()
