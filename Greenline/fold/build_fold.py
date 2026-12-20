"""Clip-free return sheets for the lime corner posts on Last.
Run ../kit/python-portable/python.exe -B build_fold.py from Greenline/fold.
"""
from pathlib import Path
import struct,sys,json
import numpy as np
BASE=Path(__file__).parent.resolve()
assert BASE == Path.cwd(), 'Run this script from Greenline/fold'
sys.path[:0]=[str(BASE.parent/'kit'),str(BASE.parent),str(BASE.parent/'validation')]
from source_map import VMap
from mesh import Mesh,compile_one
from textiles import MODEL,write_vmt
from validation.assets import check_mdl
from props import prop_leaves
from coatings import LOWER
MAT='fx_postskin'
def joints(x,left):
    # Keep these two world-space joint cuts synchronized with coatings.jamb.
    return (np.full_like(x,LOWER),
            644.-.61248*(x-2920.)+.44365*(left-848.))
def back_sheet(y0):
    p=np.array([[[2903.92,y0+20*s,z] for s in (1,-1)] for z in (576.,1216.)])
    left=np.minimum(p[:,:,1],2560.-p[:,:,1])
    return p,np.stack(((210.+left-1024.)/512.,(1280.-p[:,:,2])/1024.),axis=2)
def bevel(y0):
    # Join the flange corner to the chamfer just before the vertical reveal.
    # No coplanar overlap. The original bump and collision planes stay intact.
    t=np.linspace(0.,1.,13)
    x=2944.+11.10*t
    left=1048.+51.10*t
    y=left if y0<1280 else 2560.-left
    lo,hi=joints(x,left)

    # Reuse the jamb's painted chamfer, projected onto the bevel along rays
    # from the establishing view. The UVs stay fixed on the actual mesh.
    # Keep the lower reveal level with the return tile across the entire
    # chamfer. Only the diagonal above it uses the projected calibration.
    scale=(2920.-848.-1856.)/(2920.-848.+left-x)
    sx=2920.+scale*(x-2920.)
    sy=sx-1856.
    slo,shi=joints(sx,sy)
    # Match the front's 0.285-unit hairline to the chamfer's 0.387 stroke.
    # A symmetric narrow band on each side avoids skewing either line where
    # the projection changes scale at the skirting and upper wall.
    def levels(lower,upper,band):
        foot=np.full_like(t,480.)
        skirt=np.full_like(t,536.)
        return np.vstack((foot,np.linspace(skirt,lower,5)[:-1],
                         lower-band,lower,lower+band,
                         np.linspace(lower,upper,9)[1:-1],
                         upper-band,upper,upper+band,1216.+upper-hi))
    z=levels(lo,hi,1.25)
    sz=levels(slo,shi,1.25*(t+(1.-t)*(.387/.285)))
    p=np.stack(np.broadcast_arrays(x,y,z),axis=-1)
    uv=np.stack(np.broadcast_arrays((418.+np.sqrt(2.)*(sx-2944.))/512.,
                                    (1280.-sz)/1024.),axis=-1)
    assert np.allclose(p[:,0,0],2944.) and np.allclose(p[:,-1,0]-left[-1],1856.)
    assert np.allclose(z[6],LOWER) and np.allclose(sz[6],LOWER)
    assert np.allclose(sz[16],644.+scale*(z[16]-644.))
    assert np.all(np.diff(sz,axis=0)>0.) and np.all(np.diff(z,axis=0)>0.)
    if y0>1280:
        p,uv=p[:,::-1],uv[:,::-1]
    return p,uv
def write_sheet(v,y0):
    stem='fx_return_near' if y0<1280 else 'fx_return_far'
    m=Mesh(stem)
    origin=np.array([2924.,y0,896.])
    planes=[back_sheet(y0),bevel(y0)]
    for world,uv in planes:
        p=world-origin
        # StudioMDL converts the SMD axes to Source by a 90 degree yaw.
        m.grid(MAT,p[:,:,[1,0,2]]*[1,-1,1],uv)
    m.finish()
    compile_one(stem)
    root=BASE/'tf'
    _,box=check_mdl('models/greenline/'+stem+'.mdl',lambda n:(root/n).read_bytes(),lambda n:(root/n).is_file())
    path=root/'models/greenline'/(stem+'.vvd')
    b=path.read_bytes()
    n=struct.unpack_from('<I',b,16)[0]
    offset=struct.unpack_from('<I',b,56)[0]
    t=np.frombuffer(b,dtype='<f',count=12*n,offset=offset).reshape(-1,12)
    world=t[:,4:7]+origin
    expected=np.vstack([p.reshape(-1,3) for p,_ in planes])
    expected_uv=np.vstack([uv.reshape(-1,2) for _,uv in planes])
    nearest=np.linalg.norm(world[:,None,:]-expected[None,:,:],axis=2).argmin(axis=1)
    assert n==len(expected)==len(set(nearest))
    assert abs(world-expected[nearest]).max()<.0001
    assert abs(t[:,10:12]-expected_uv[nearest]).max()<2e-6
    outer=world[:,0]>2924.
    normal=np.array([51.1,-11.1 if y0<1280 else 11.1,0.])
    assert np.allclose(t[outer,7:10],normal/np.linalg.norm(normal),atol=2e-5)
    assert np.all(t[~outer,7]<-.999)
    assert prop_leaves(v,box[0]+origin,box[1]+origin)
    assert prop_leaves(v,box[0]+origin*[-1,-1,1],box[1]+origin*[-1,-1,1])
    print(stem, n, 'vertices across two planes', 'uv error', abs(t[:,10:12]-expected_uv[nearest]).max())
    return [stem,origin.tolist(),[0,0,0],(box[0]-.06).round(3).tolist(),(box[1]+.06).round(3).tolist()]
def finish():
    # Calibrated against the neighbouring LightmappedGeneric face in the
    # local HDR capture. The unlit model path has a different transfer curve.
    write_vmt(MODEL+MAT,'UnlitGeneric',{'$basetexture':'greenline/gl_post','$model':1,'$nocull':1,'$noshadow':1,'$color2':'[1.84 1.82 1.81]'})
def main():
    finish()
    v=VMap()
    entries=[write_sheet(v,y) for y in (1068.,1492.)]
    (BASE/'props.json').write_text(json.dumps(entries,indent=2)+'\n',encoding='ascii')
if __name__=='__main__':main()
