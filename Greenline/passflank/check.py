"""Verify the assembled seating bay against the actual corridor viewpoints.

The proof uses the exported SMD vertex order and the packed RGB(A) textures,
including optical tint. Engine cubemap and map lights are excluded.
"""
import os
import sys
import ctypes
import json
from pathlib import Path
from collections import defaultdict
if sys.platform=='win32':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import HERE,TEMP,BASE
from garden.preview import texture,draw,project
from occlusion.fittings import model,place
from validation.assets import check_mdl
from assemble import prop_edits
from props import VMap,PROP


def load():
    entries=json.loads((HERE/'props.json').read_text())
    assert [ent[0] for ent in entries]==['pf_sash','pf_glass','pf_alcove']
    raw=defaultdict(list)
    for name,pivot,angles,lo,hi in entries:
        src=(TEMP/'stems'/(name+'.smd')).read_text().split('triangles\n')[1].splitlines()
        for i in range(0,len(src)-1,4):
            raw[src[i]].extend(src[i+1:i+4])
        path=f'models/greenline/{name}.mdl'
        check_mdl(path,lambda k:(HERE/'tf'/k).read_bytes(),lambda k:(HERE/'tf'/k).is_file())
        xyz=place(model(HERE/'tf'/path),pivot,angles)
        assert len(xyz)==(len(src)-1)//4
        assert np.all(xyz>=np.add(pivot,lo)) and np.all(xyz<=np.add(pivot,hi))
        if name=='pf_alcove':
            assert np.all(xyz[...,0]>=3455.99) and np.all(xyz[...,1]>2304.)
    v=VMap(BASE/'build/cp_process_f12.bsp')
    orig=v.parse_props()
    v.gl,_=prop_edits(v,['passflank'],{})
    result=v.parse_props()
    assert result[3]==orig[3]+6 and result[4].startswith(orig[4])
    assert all(p[9]==0 for p in PROP.iter_unpack(result[4][len(orig[4]):]))
    mats={}
    for k,data in raw.items():
        d=np.fromstring('\n'.join(data),sep=' ',dtype='f').reshape(-1,3,9)
        d[:,:,:3]=d[:,:,1:4]+np.array([128.,-6.,96.])
        d[:,:,3]=d[:,:,7]
        d[:,:,4]=1.-d[:,:,8]
        mats[k]=d[:,:,:5]
    return mats


def view(mats,name,eye,yaw,pitch,scale):
    edges=np.array([[[x,0.,z,0.,0.] for x in (13.,243.)] for z in (21.,167.)])
    bounds=project(edges,eye,yaw,pitch,scale,0.,0.)
    low,high=bounds[...,:2].min((0,1)),bounds[...,:2].max((0,1))
    w,h=np.ceil(high-low+8).astype(int)
    print(name,w,h,flush=True)
    ss=1 if "--quick" in sys.argv else 2
    depth=np.zeros((h*ss,w*ss),'f')
    buf=np.zeros((h*ss,w*ss,3),'u1')
    buf[:]=[65,73,81]
    for k in sorted(mats,key=lambda key:key=='pf_pane'):
        p=mats[k]
        d=project(p,eye,yaw,pitch,scale*ss,*(ss*(4.-low)))
        # All of the interior should be in front of this proof camera.
        assert (d[...,2]>0).all(),(name,k)
        draw(buf,depth,texture(k),d)
    image=Image.fromarray(buf).resize((w,h),Image.Resampling.LANCZOS)
    image.save(TEMP/(name+'.png'))


def coverage(mats):
    # Check every ray entering the clear pane hits solid seating bay geometry,
    # including grazing views from both returns. Exclude mullions and pane.
    for i,eye in enumerate([(171,-416,111),(20,-396,68),(74,-228,82),(255,-25,64),
                            (8,-26,64),(200,-70,66),(186,-37,145),(32,-38,30)]):
        x,y,z=eye
        depth=np.zeros((136,220),'f')
        buf=np.zeros((136,220,3),'u1')
        for mat,pts in mats.items():
            if mat in ('pf_finish','pf_liner','pf_pane'):continue
            u,d,h,s,t=np.moveaxis(pts,2,0)
            vz=(d-y)/(-y)
            p=np.stack([x+(u-x)/vz-18.,162.-z-(h-z)/vz,1./vz,s/vz,t/vz],-1)
            draw(buf,depth,texture(mat),p)
        assert np.all(depth>0),(i,(depth==0).sum())
    print('No ray gaps through the glass at eight viewpoints')


if __name__=='__main__':
    os.chdir(HERE)
    m=load()
    view(m,'flankgarden',(171,-416,111),97.,-1.,1850.)
    view(m,'flankend',(20,-396,68),54.,1.,1180.)
    if '--quick' in sys.argv:sys.exit(0)
    view(m,'flankbay',(74,-228,82),73.,-2.,900.)
    view(m,'door',(215,-139,71),90.,0.,496.)
    view(m,'passage',(55,-130,59),90.,0.,468.)
    coverage(m)
