r"""Indoor propagation room beside the main spawn rollout.

Run with kit\python-portable\python.exe -B spawngarden\build.py.
The existing world face stays lightmapped around the panes.json cut.
"""
from pathlib import Path
import json
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import shutil
import struct
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(HERE), str(BASE), str(BASE/'kit')]
from room import Atlas, TF, VMap
from props import prop_leaves
from validation.assets import check_mdl, check_vtf
from occlusion.fittings import model, place
from passflank.build import panel, solid, swatch
from passit.build import cluster

# Local right, depth, up correspond to world -Y, +X, +Z on RED.
# The sculpted upper sill stays well below the cove at Z=748.
PIVOT = [4475., 880., 664.]
ANGLES = [0, 180, 0]
BLU = np.array([-1., -1., 1.])
TEMP = BASE/'build/passages/spawnlab/work'


def surface_materials():
    from textiles import write_model_texture, uv, gauss, sm, sat, mix
    x,y = uv(256,64)
    colors = [[.985,1.,1.025], [.87,1.,1.07], [1.035,1.,.945], [.736,1.,.035],
              [.662,.838,.193], [.408,.531,.149], [1.015,.996,.969], [.832,.902,1.]]
    write_model_texture('psb_enamel',255*x[...,None]*np.asarray(colors)[np.int32(y*8)],
                        clamp=True,plus={'$color2':'[1.23 1.24 1.25]'})
    x,y = uv(512,256)
    gap = np.minimum.reduce([224*x,224*(1-x),128*y,128*(1-y),abs(224*x-72),abs(224*x-152)])
    rim = gauss(gap/3.6)
    ray = x+.41*y
    flash = sm(.60,.614,ray)*sm(.82,.618,ray)*sm(.87,.03,y)
    tint = mix((132,214,177),(248,255,255),sat(.23+flash+.6*rim))
    alpha = 14.+58.*rim+29.*flash
    write_model_texture('psb_optic',np.dstack((tint,alpha)),clamp=True,plus={
        '$translucent':1, '$envmap':'greenline/gl_atrium','$envmaptint':'[.081 .093 .086]'})


def framing(sash,pane):
    # A continuous chamfer wraps the corners. The charcoal seal sits behind
    # the white folded lip, and the dividers sandwich the clear sheet.
    def ring(inset,d):
        return np.array([[x,d,z] for x,z in (
            (inset,inset),(224-inset,inset),(224-inset,128-inset),(inset,128-inset))])
    edges = [(-3.,-.04),(-2.2,-.54),(-.6,-.54),(.1,-.38),(.1,-.19),
             (.7,-.22),(1.6,-.22),(1.6,1.32),(2.14,1.32),(2.14,5.1)]
    for j,value in enumerate((158,219,192,132,88,48,59,39,65)):
        a,b = ring(*edges[j]),ring(*edges[j+1])
        for k,g in enumerate((1.1,.95,.79,1.02)):
            line = [k,(k+1)%4]
            swatch(sash,[a[line],b[line]],value*g,1 if j>=4 else 0)
    for cx in (72.,152.):
        solid(sash,(cx-1.3,-.1,1.64),(cx+1.3,4.7,126.36),46,1)
        solid(sash,(cx-.99,-.22,1.66),(cx+.99,-.08,126.34),59,1)
        solid(sash,(cx+.73,-.235,1.66),(cx+.97,-.21,126.34),98,1)
    panel(pane,'psb_optic',[[(x,2.,z) for x in (2.,222.)] for z in (2.,126.)])


def geometry():
    from mesh import Mesh
    class Fitted(Mesh):
        def grid(self,mat,p,uv,*args,**kwargs):
            if mat=='pf_finish':
                mat='psb_enamel'
            super().grid(mat,np.asarray(p,float)+[-112.,5.,-64.],uv,*args,**kwargs)
    surface_materials()
    sash,pane,garden = [Fitted('psb_'+key) for key in ('sash','glass','garden')]
    framing(sash,pane)
    from nursery import studio
    studio(garden)
    return sash,pane,garden


def compile_mesh(piece,temp):
    from mesh import SRC
    stats = piece.finish()
    cmd = [str(TF/'bin/x64/studiomdl.exe'),'-game',str(temp/'tf'),'-nop4',str(SRC/(piece.name+'.qc'))]
    job = subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(temp/'tf')),
                         creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log = (job.stdout+job.stderr).decode('utf-8','replace')
    if job.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-2400:])
    def lookup(key):
        return temp/'tf'/key
    rel = 'models/greenline/'+piece.name+'.mdl'
    check_mdl(rel,lambda key:lookup(key).read_bytes(),lambda key:lookup(key).is_file())
    compiled = model(lookup(rel))
    assert np.isfinite(compiled).all() and len(compiled)
    print(piece.name,stats['n'],'triangles,',len(compiled),'compiled',flush=True)
    return place(compiled,PIVOT,ANGLES)


def verify(stock,lo,hi):
    s = Atlas(stock)
    # Verify both recesses are empty except for the non-rendering spawn volume.
    inside = ((s.high[:,0]>4480.1)&(s.low[:,0]<4881.)&(s.high[:,1]>581.)
              &(s.low[:,1]<1018.)&(s.high[:,2]>579.)&(s.low[:,2]<1011.))
    assert not np.any(inside & ~np.char.startswith(s.skins,'tools'))
    data = stock.lumps[4]
    panes = json.loads((HERE/'panes.json').read_text())
    for item,flip in zip(panes,(np.ones(3),BLU)):
        rect = np.sort(np.array([item['min'],item['max']])*flip,axis=0)
        assert np.allclose(rect,[[4480.,768.,600.],[4480.,992.,728.]])
        face, = item['faces']
        assert np.all(s.low[face]<=rect[0]) and np.all(s.high[face]>=rect[1])
        assert s.model[face]==0 and s.nrm[face,0]<-.999
        bounds = np.sort((np.stack((lo,hi))+PIVOT)*flip,axis=0)
        leaves = prop_leaves(stock,*bounds)
        assert leaves
        targets = {int(stock.leaves[i]['cluster']) for i in leaves}
        for eye in ((4354,902,638),(4386,753,641),(4420,993,657),(4282,981,633),(4380,1150,646)):
            c = cluster(stock,eye*flip)
            assert c>=0,(eye,flip)
            ptr = struct.unpack_from('<i',data,4+8*c)[0]
            seen = bytearray()
            while len(seen)<=max(targets)//8:
                if data[ptr]:
                    seen.append(data[ptr])
                    ptr += 1
                else:
                    seen.extend(bytes(data[ptr+1]))
                    ptr += 2
            assert any(seen[t//8] & (1<<(t%8)) for t in targets),(eye,c,targets)
        print(face,len(leaves),'leaves visible at all five test positions')


def build(temp):
    (temp/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt',temp/'tf/gameinfo.txt')
    old = Path.cwd()
    try:
        os.chdir(temp)
        pieces = geometry()
        posed = [compile_mesh(piece,temp) for piece in pieces]
        assert np.allclose(posed[1][...,0],4482.)
        assert np.min(posed[0][...,0])>4479.4 and np.min(posed[2][...,0])>=4480.
        assert np.min(posed[2][:,:,0].max(axis=1))>4480.25
        world = np.concatenate(posed).reshape(-1,3)
        assert np.all(world>=[4479.4,581.,579.]) and np.all(world<=[4881.,1018.,1011.])
        lo = np.floor(np.minimum(world.min(0)-PIVOT,0.)-.5)
        hi = np.ceil(np.maximum(world.max(0)-PIVOT,0.)+.5)
        verify(VMap(BASE/'build/passages/stock.bsp'),lo,hi)
        for f in (temp/'tf/materials/models/greenline').glob('psb_*.vtf'):
            check_vtf(f.read_bytes(),f.name)
        for f in (temp/'tf').rglob('psb_*'):
            if f.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):
                continue
            out = HERE/f.relative_to(temp)
            out.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(f,out)
        props = [[p.name,PIVOT,ANGLES,lo.tolist(),hi.tolist()] for p in pieces]
        (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n')
        np.save(HERE/'casters.npy',np.concatenate((posed[0],posed[0]*BLU)).astype('f'))
    finally:
        os.chdir(old)


if __name__ == '__main__':
    build(TEMP)
