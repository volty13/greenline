"""Build Greenline second-yard prop jackets in a private compiler directory.

Run kit/python-portable/python.exe -B secondprops/build.py in Greenline.
Both input BSPs are read only. The in-memory prop test verifies every original
solid and all previously modified sprp objects stay byte-identical.
"""
from pathlib import Path
import ctypes
import os
import sys
import shutil
import json
import subprocess
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'secondprops'
WORK=ROOT/'build/second/props'
WORK.mkdir(parents=True,exist_ok=True)
os.chdir(WORK)
if sys.platform=='win32':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
sys.path[:0]=[str(OUT),str(ROOT/'kit'),str(ROOT/'survey'),str(ROOT/'passprops'),str(ROOT)]

import numpy as np
from scipy.spatial.transform import Rotation
from source_map import VMap,TF
from props import PROP,prop_leaves
from validation.assets import check_mdl,world_box
from occlusion.fittings import model
from mesh import SRC
import metal
import landmarks
import perimeter
import finish


def placements(records,names):
    plan={}
    def add(ids,stem,part):
        for i in ids:
            label=Path(names[records[i][6]]).stem
            assert i not in plan and label.startswith(stem),(i,label,stem)
            plan[i]=part

    # Isolated debris behind the retaining wall and the lower ramp.
    add([605,667,600,630],('wood_patch','welding_machine'),'hide')
    add([604,666],'hand_truck',perimeter.service_cart())
    add([599,631],'tire001',perimeter.gasket())
    add([560,561,647,1228],'water_barrel_cluster3',finish.pack())
    add([562,566],'pallet001',perimeter.pallet())
    add([564,563,627,648],'oildrum',finish.drum())
    add([607,669,626,649],'barrel_crate',finish.rack(False))
    add([606,668],'barrel0',perimeter.barrel())
    # The long perimeter spans four stock sections in a straight line and
    # one folded return. Anchor it to the common datum, independently by side.
    add([746,664],'security_fence_section',perimeter.narrow(True))
    add([752,997,745,1229],'security_fence_section',perimeter.narrow(False))
    add([753,650],'security_fence256',perimeter.corner())
    add([747,748,749,750,751,565,1085,1222,1223,1224],'security_fence','continuous')
    # Existing vermilion mid safety rail stock gives all the roof edges an
    # identical cross-section, including the two extra runs over BLU forward.
    add([791,793,790,900,1021,1023,1025,1029],'handrail608','mp_guard608')
    add([792,901,1022,1024,1026,1028,1071,1072],'handrail216','mp_guard216')
    add([830,831,834,836],'security_fence_light',metal.shutter_lamp())
    add([616,617,848,849,785,786,1074,1076],'industrial_pipe01_c_',metal.elbow())
    add([787,1075,799,803],'industrial_pipe01_128',metal.steam(128))
    add([804,805,800,1217],'industrial_pipe01_256',metal.steam(256))
    add([801,802,806,807,912,916],'industrial_pipe01_l_128',metal.corner(128))
    add([913,917],'industrial_pipe01_l_160',metal.corner(160))
    add([624,625,1066,1067],'factory_pipe004',metal.downpipe())
    add([923,924,902,903,1233,1234,1220,1221,1328,1068],'factory_pipe005',metal.intake())
    add([1231,1232,1218,1219,1329,1330,1069,1070],'vent001',metal.grille())
    add([612,638,676,1054,925,904,1063],'roof_vent001',metal.ventilator())
    # Leave unobstructed sky behind the industrial yard. The two signal
    # structures stay on their original roof pads.
    add([613,614,636,637],('rocket_clamp','rocket003'),'hide')
    add([734],'radio_tower001',landmarks.mast())
    add([773],'satellite_dish001',landmarks.dish())
    return dict(sorted(plan.items()))


def compile_all(parts,prior):
    game=WORK/'tf'
    game.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',game/'gameinfo.txt')
    compiled=[]
    bounds={}
    def read(rel):
        if (game/rel).is_file():return (game/rel).read_bytes()
        return prior.zip.read(rel)
    def present(rel):
        return (game/rel).is_file() or rel in prior.zip.NameToInfo

    for stem,m in parts.items():
        key='models/greenline/'+stem+'.mdl'
        if stem.startswith('sy_'):
            smd=SRC/(stem+'.smd')
            old=smd.read_bytes() if smd.exists() else None
            m.finish()
            if old!=smd.read_bytes() or '--force' in sys.argv or not (game/key).is_file():
                cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(game),'-nop4',str(SRC/(stem+'.qc'))]
                p=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(game)),
                     creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
                log=(p.stdout+p.stderr).decode('utf-8','replace')
                (SRC/(stem+'.txt')).write_text(log)
                if p.returncode or 'ERROR:' in log:raise RuntimeError(log[-1700:])
            tri=model(game/key)
            assert len(tri)>0 and np.isfinite(tri).all()
            if getattr(m,'mesh_shadow',False):
                # Already in model space. The regular placement step transforms
                # these opaque faces for each instance in the offline bake.
                assert not m.rods and not m.shadow,stem
                m.shadow=tri
            print(stem,len(tri),'triangles',flush=True)
            compiled.append(stem)
        _,b=check_mdl(key,read,present)
        if stem.startswith('sy_'):
            xyz=np.vstack([np.asarray(m.pos)[:,[1,0,2]]*[-1.,1.,1.],np.zeros(3)])
            assert np.abs(np.array([xyz.min(0),xyz.max(0)])-b).max()<.30,(stem,b)
        bounds[stem]=b
    dest=OUT/'tf/models/greenline'
    dest.mkdir(exist_ok=True,parents=True)
    for name in compiled:
        for ext in ('.mdl','.vvd','.dx90.vtx'):
            src=game/'models/greenline'/(name+ext)
            if not (dest/src.name).is_file() or src.read_bytes()!=(dest/src.name).read_bytes():
                shutil.copyfile(src,dest/src.name)
    return bounds


def lights(stock,records):
    result=[]
    for i,j in [(830,777),(831,774),(834,770),(836,763)]:
        e=stock.ents[j]
        assert e['classname']=='env_sprite'
        p=records[i]
        rot=Rotation.from_euler('ZYX',[p[4],p[3],p[5]],degrees=True)
        xyz=np.fromstring(e['origin'],sep=' ')
        assert np.linalg.norm(np.asarray(p[:3])+rot.apply([0.,-65.,-8.])-xyz)<.01
        result.append(dict(prop=i,model='sy_gate',entity=j,hammerid=int(e['hammerid']),
                           origin=xyz.tolist(),fixture='Horizontal 31 by 23 ivory LED behind original glow'))
    return result


def build():
    stock=VMap(ROOT/'build/passages/stock.bsp')
    prior=VMap(ROOT/'build/passages/cp_process_f12.bsp')
    ver,names,_,n,data=stock.parse_props()
    _,existing,_,count,before=prior.parse_props()
    assert n==1353 and ver==10
    records=list(PROP.iter_unpack(data))
    old=list(PROP.iter_unpack(before))
    plan=placements(records,names)
    large=perimeter.boundary()
    joins=list(perimeter.links(records,names))
    units={m.name:m for m,_ in joins}
    units[large.name]=large
    for i,m in plan.items():
        assert names[records[i][6]]==existing[old[i][6]],(i,names[records[i][6]])
        if isinstance(m,str):
            if m not in ('hide','continuous'):units[m]=None
        else:units[m.name]=m
    bounds=compile_all(units,prior)
    swaps={}
    unique=[]
    shadows=[]
    def place(part,transform,add=True):
        stem=part if isinstance(part,str) else part.name
        origin=np.asarray(transform[:3])
        pitch,yaw,roll=transform[3:6]
        rot=Rotation.from_euler('ZYX',[yaw,pitch,roll],degrees=True)
        if add:
            a,b=world_box(bounds[stem],transform)
            assert prop_leaves(prior,a,b),(stem,transform)
            unique.append([stem,origin.tolist(),[pitch,yaw,roll],
                           (a-origin-.16).tolist(),(b-origin+.16).tolist()])
        if getattr(part,'shadow',None) is not None and len(part.shadow):
            xyz=rot.apply(np.asarray(part.shadow).reshape(-1,3))+origin
            shadows.extend(xyz.reshape(-1,3,3))
        lines=list(getattr(part,'rods',[]))
        if stem.startswith('mp_guard'):
            width=106.4 if stem.endswith('216') else 302.4
            for z in [8,15.71,23.43,31.3]:
                lines.append(([0.,-width,z],[0.,width,z],1.32 if z>30 else 1.))
            for y in np.linspace(-width,width,4 if width<200 else 9):
                lines.append(([0.,y,0.],[0.,y,32.],1.22))
        for lo,hi,r in lines:
            a,b=rot.apply([lo,hi])+origin
            w=np.cross(b-a,metal.SUN)
            w*=r/np.linalg.norm(w)
            shadows.extend([[a-w,a+w,b+w],[a-w,b+w,b-w]])
    for i,m in plan.items():
        p=records[i]
        if m=='continuous':
            assert p[9]==6
            continue
        if p[9]==0:
            swaps[i]=m if isinstance(m,str) else m.name
        else:
            assert p[9]==6 and m!='hide'
        if m!='hide':place(m,p[:6],p[9]!=0)
    place(large,[0.,2572.,753.,0.,0.,0.])
    place(large,[0.,-2572.,753.,0.,180.,0.])
    for m,transform in joins:
        place(m,transform)
    tri=np.asarray(shadows,'<f4')
    assert tri.shape[1:]==(3,3) and np.isfinite(tri).all()
    assert (np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>.00001).all()

    (OUT/'unique.json').write_text(json.dumps(unique,indent=2)+'\n')
    from assemble import prop_edits
    gl,_=prop_edits(prior,['secondprops'],swaps)
    prior.gl=gl
    _,dictionary,_,total,newdata=prior.parse_props()
    out=list(PROP.iter_unpack(newdata))
    assert len(out)==total==count+len(unique)
    for i,p in enumerate(old):
        if i not in swaps:
            assert newdata[i*72:(i+1)*72]==before[i*72:(i+1)*72]
        else:
            assert p[9]==0 and out[i][9]==0 and p[:6]==out[i][:6]
            key='sp_blank' if swaps[i]=='hide' else swaps[i]
            assert dictionary[out[i][6]]=='models/greenline/'+key+'.mdl'
    assert all(p[9]==0 for p in out[count:])
    np.save(OUT/'casters.npy',tri)
    (OUT/'replacements.json').write_text(json.dumps(swaps,indent=2)+'\n')
    (OUT/'lights.json').write_text(json.dumps(lights(stock,records),indent=2)+'\n')
    print(len(plan),'covered;',len(swaps),'nonsolid swaps;',len(unique),'jackets;',
          len(tri),'world shadow triangles;',len(bounds),'models including reused.')
    print('Jackets:',Counter(x[0] for x in unique))


if __name__=='__main__':build()
