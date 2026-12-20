r"""Two closed garden rooms in the dead space beside and above the IT ramp.

Run with the kit Python and a private build/passages/stock.bsp. StudioMDL
and all intermediate files stay in build/passages/itgarden. The side bay
uses the source wall's lightmapped surface around a rectangular alpha cut.
"""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
TEMP=BASE/'build/passages/itgarden'
sys.path[:0]=[str(HERE),str(BASE),str(BASE/'kit')]
from source_map import TF,VMap
from props import prop_leaves
from validation.assets import check_mdl,check_vtf
from occlusion.fittings import model,place

# Local X travels to the right of a viewer looking into the opening.
# Local Y increases into the bay. Each origin sits 4 units inside the hall.
HIGH=('pi_fan',[1536.,692.,808.],90,384.,64.,96.,-4.)
RAMP=('pi_well',[1788.,856.,768.],180,304.,192.,137.,0.)


def verify_faces(v):
    panes=json.loads((HERE/'panes.json').read_text())
    hide=json.loads((HERE/'hide.json').read_text())
    assert sorted(hide)==[2557,2559,7489,7530,8763,8782]
    for sign,ids,item in zip((1,-1),((7530,7489,2557),(8763,8782,2559)),panes):
        bounds=np.array([item['min'],item['max']])*[sign,sign,1]
        assert np.all(np.sort(bounds,axis=0)==[[1792,704,672],[1792,1008,864]])
        parts=[v.poly(i)*[sign,sign,1] for i in item['faces']]
        for i,p in zip(item['faces'],parts):
            assert (p[:,0]==1792.).all() and (v.norm[i]==[-sign,0,0]).all()
            assert p[:,1].min()<=704 and p[:,1].max()>=1008
        assert parts[0][:,2].min()<672 and parts[1][:,2].max()>864
        assert parts[0][:,2].max()==736==parts[1][:,2].min()
        four=0 if sign==1 else 4
        for j,i in enumerate(ids):
            p=v.poly(i)*[sign,sign,1]+[0.,0.,four]
            assert (p[:,1]==(684 if j==2 else 688)).all()
            assert p[:,2].min()==776 and p[:,2].max()==840
            assert p[:,0].min()==(1536 if j==1 else 1344)
            assert p[:,0].max()==(1536 if j==0 else 1728)


def cluster(v,point):
    i=0
    while i>=0:
        node=v.nodes[i]
        plane=v.planes[node['plane']]
        i=int(node['ch'][int(np.dot(plane[:3],point)<plane[3])])
    return int(v.leaves[-1-i]['cluster'])


def check_vis(v,leaves,sign):
    # Read the stock RLE PVS. The observers include both landings,
    # the ramp, the doorway and a point right at the lower floor.
    blob=v.lumps[4]
    targets={int(v.leaves[i]['cluster']) for i in leaves}
    for eye in ((1740,1044,737),(1402,612,612),(1692,788,612),
                (1430,1020,548),(1640,1150,772),(1732,887,660)):
        c=cluster(v,np.multiply(eye,[sign,sign,1]))
        assert c>=0,(eye,sign)
        p=struct.unpack_from('<i',blob,4+8*c)[0]
        seen=bytearray()
        while len(seen)<=max(targets)//8:
            if blob[p]:
                seen.append(blob[p])
                p+=1
            else:
                seen.extend(bytes(blob[p+1]))
                p+=2
        assert any(seen[t//8] & (1<<(t%8)) for t in targets),(eye,c,targets)


def compile_mesh(mesh):
    from mesh import SRC
    mesh.finish()
    cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(mesh.name+'.qc'))]
    run=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log=(run.stdout+run.stderr).decode('utf-8','replace')
    (SRC/(mesh.name+'.txt')).write_text(log)
    if run.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-2400:])
    rel='models/greenline/'+mesh.name+'.mdl'
    check_mdl(rel,lambda key:(TEMP/'tf'/key).read_bytes(),lambda key:(TEMP/'tf'/key).is_file())
    compiled=model(TEMP/'tf'/rel)
    assert np.isfinite(compiled).all() and len(compiled)
    print(mesh.name,len(compiled),'triangles',flush=True)
    return compiled


def build():
    from mesh import Mesh
    import lightwell
    v=VMap(TEMP.parent/'stock.bsp')
    verify_faces(v)
    lightwell.common()
    props=[]
    unique=[]
    casters=[]
    for spec in (HIGH,RAMP):
        name,origin,yaw,w,h,depth,dz=spec
        class Bay(Mesh):
            def grid(self,mat,p,uv,*args,**kw):
                super().grid(mat,np.asarray(p)+[-w*.5,4.,-h*.5],uv,*args,**kw)
        # This separation exposes the real canopy and frame triangles to
        # the corridor light baker without the glass or the room envelope.
        plants=Bay(name)
        shell=Bay(name+'_room')
        glass=Bay(name+'_pane')
        lightwell.room(plants,shell,glass,w,h,depth,spec==HIGH)
        compiled={item.name:compile_mesh(item) for item in (plants,shell,glass)}
        for sign in (1,-1):
            p=np.multiply(origin,[sign,sign,1])+[0.,0.,dz if sign==-1 else 0.]
            ang=[0,(yaw+(180 if sign<0 else 0))%360,0]
            world={key:place(value,p,ang) for key,value in compiled.items()}
            casters.append(world[name])
            # Share PVS bounds, including the front lip at the floor-facing
            # wall, to avoid independent culling of the deep backing planes.
            g=np.concatenate(list(world.values())).reshape(-1,3)
            q=g*[sign,sign,1]-[0.,0.,dz if sign<0 else 0.]
            lim=([1340.,585.,745.],[1732.,690.,950.]) if spec==HIGH else (
                 [1790.,700.,636.],[1932.,1012.,945.])
            assert np.all(q>=lim[0]) and np.all(q<=lim[1]),(q.min(0),q.max(0))
            lo=np.floor(np.minimum(g.min(0)-p,0.)-.5)
            hi=np.ceil(np.maximum(g.max(0)-p,0.)+.5)
            leaves=prop_leaves(v,p+lo,p+hi)
            assert leaves
            check_vis(v,leaves,sign)
            print(name,sign,len(leaves),'leaves, visible from all six observers')
            for key in compiled:
                entry=[key,p.tolist(),ang,lo.tolist(),hi.tolist()]
                if spec==HIGH:
                    unique.append(entry)
                elif sign>0:
                    props.append(entry)
    for f in (TEMP/'tf/materials/models/greenline').glob('pi_*.vtf'):
        check_vtf(f.read_bytes(),f.name)
    for f in (TEMP/'tf').rglob('pi_*'):
        if f.suffix not in {'.vmt','.vtf','.mdl','.vvd','.vtx'}:continue
        output=HERE/f.relative_to(TEMP)
        output.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,output)
    np.save(HERE/'casters.npy',np.concatenate(casters).astype('f'))
    for key,data in [('props',props),('unique',unique)]:
        (HERE/(key+'.json')).write_text(json.dumps(data,indent=2)+'\n')


if __name__=='__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    build()
