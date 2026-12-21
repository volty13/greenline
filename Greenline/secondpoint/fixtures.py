"""Fit the two under-deck lights per team using the existing opal corridor slot."""
from pathlib import Path
import json
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from source_map import VMap
from props import PROP,prop_leaves
from occlusion.fittings import model,place
from assemble import mirror


def build():
    v=VMap(ROOT/'build/passages/cp_process_f12.bsp')
    _,names,_,_,raw=v.parse_props()
    props=list(PROP.iter_unpack(raw))
    hide={}
    for pair,stock in (((601,671),'computer_industrial01'),((602,670),'computer_industrial04'),
                       ((245,241),'walllight001a'),((828,240),'walllight001a')):
        for i in pair:
            p=props[i]
            assert names[p[6]].endswith('/'+stock+'.mdl') and p[9]==0
            hide[i]='hide'
    # The VTX/VVD triplet used for checks must match that of the previous map.
    key='models/greenline/pl_slot'
    root=ROOT/'passlights/tf'
    for suffix in ('.mdl','.dx90.vtx','.vvd'):
        assert v.zip.read(key+suffix)==(root/(key+suffix)).read_bytes()
    mesh=model(root/(key+'.mdl'))
    records=[]
    cast=[]
    lights=[]
    for y,dy in ((2048,-1),(2304,1)):
        p=[1664,y,731.75]
        a=[90,-90*dy,0]
        pos=place(mesh,p,a)-p
        lo=np.floor(pos.min((0,1))).tolist()
        hi=np.ceil(pos.max((0,1))).tolist()
        assert lo[0]==-49 and hi[0]==49 and lo[2]==-9 and hi[2]==9
        assert np.isclose((pos[:,:,1]*dy).max(),2.05,atol=.001)
        red=['pl_slot',p,a,lo,hi]
        records.append(red)
        for tag,org,ang,mn,mx in (red,mirror(red)):
            assert prop_leaves(v,np.add(org,mn),np.add(org,mx))
            geo=place(mesh,org,ang)
            assert geo[:,:,2].min()>720 and geo[:,:,2].max()<748
            cast.append(geo)
            side=1 if org[0]>0 else -1
            lights.append([org[0],org[1]+6.5*dy*side,org[2],44.*side,0.,0.,.42,96.,0.])
    for k,data in (('replacements',hide),('props',records),('lights',lights)):
        (HERE/(k+'.json')).write_text(json.dumps(data,indent=2)+'\n')
    np.save(HERE/'casters.npy',np.concatenate(cast).astype('<f4'))
    print(len(hide),'retired nonsolids,',len(lights),'slots,',sum(map(len,cast)),'caster triangles')


if __name__=='__main__':
    build()
