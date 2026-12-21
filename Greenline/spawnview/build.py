"""Fit the receiving bay behind the shared glazing beside the forward spawn racks."""
from pathlib import Path
import json,os,shutil
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from room import Atlas,VMap
from props import prop_leaves
from occlusion.fittings import model,place
from passvista import build as glazing
from validation.assets import check_vtf

TEMP=HERE/'.stage'

def build():
    from spawnview.supply import receiving
    source=ROOT/'passvista'
    props=json.loads((source/'props.json').read_text())
    assert [row[0] for row in props]==['pv_sash','pv_glass','pv_city']
    props[2][0]='pv_supply'
    glazing.TEMP=TEMP
    chamber=glazing.vista('pv_supply')
    receiving(chamber)
    glazing.compile_mesh(chamber)
    texture=TEMP/'tf/materials/models/greenline/pv_stock.vtf'
    check_vtf(texture.read_bytes(),texture.name)
    s=Atlas(VMap(ROOT/'build/passages/stock.bsp'))
    shift=np.array([-320.,-580.,44.])
    # The nearest shelf edge is at y=-464. The oil drum reaches z=608.3.
    # The frame must be clear of both, even at the rolled lower lip.
    for name,p,r,lo,hi in props:
        p[:]=(p+shift).tolist()
        loc=TEMP if name=='pv_supply' else source
        geo=place(model(loc/'tf/models/greenline'/(name+'.mdl')),p,r).reshape(-1,3)
        assert np.all(geo>=np.add(lo,p)) and np.all(geo<=np.add(hi,p))
        if name=='pv_sash':
            assert geo[:,1].min()>-462 and geo[:,1].max()<-321
            assert geo[:,2].min()>610 and geo[:,2].max()<740
        if name=='pv_supply':
            assert geo[:,0].min()>1221.9
        # The back wall sits in the solid between rooms.
        reach=(s.high>[1216.1,-601,490]).all(1)&(s.low<[1556,-178,930]).all(1)
        assert not reach.any(),np.flatnonzero(reach)
        for flip in (np.ones(3),np.array([-1,-1,1])):
            bounds=np.sort((np.array([lo,hi])+p)*flip,axis=0)
            assert prop_leaves(s.v,*bounds)
    panes=[]
    for i,side in ((8506,1),(8341,-1)):
        lo,hi=np.sort(np.array([[1216,-444,616],[1216,-332,720]])*[side,side,1],axis=0)
        assert np.all(s.lo[i]<=lo) and np.all(s.hi[i]>=hi)
        panes.append({'faces':[i],'min':lo.tolist(),'max':hi.tolist()})
    for f in (TEMP/'tf').rglob('pv_*'):
        if f.suffix not in {'.vmt','.vtf','.mdl','.vvd','.vtx'}:continue
        out=HERE/f.relative_to(TEMP)
        out.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,out)
    for k,data in (('panes',panes),('props',props)):
        (HERE/(k+'.json')).write_text(json.dumps(data,indent=2)+'\n')
    casters=np.load(source/'casters.npy',allow_pickle=False)
    red=casters[casters[:,0,0]>0]+shift
    assert len(red)*2==len(casters)
    np.save(HERE/'casters.npy',np.concatenate((red,red*[-1.,-1.,1.])).astype('f'))
    print('Two recessed windows, shelf clearance and exterior bounds checked')

if __name__=='__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    build()
