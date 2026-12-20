"""Verify the assembled lightwell against the coordinates of the RED booth."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
import math
import json
import re
import struct
import numpy as np
from PIL import Image,ImageDraw
from preview import triangles

HERE=Path.cwd()
MATS=HERE/'tf/materials'
MODEL=HERE/'tf/models/greenline'


def unpack(b,at,fmt='<I'):
    return struct.unpack_from(fmt,b,at)[0]


def validate():
    all_models=json.loads(Path('props.json').read_text())
    for name,o,a,lo,hi in all_models:
        assert name.startswith('gd_')
        base=MODEL/name
        mdl=base.with_suffix('.mdl').read_bytes()
        vvd=base.with_suffix('.vvd').read_bytes()
        vtx=base.with_suffix('.dx90.vtx').read_bytes()
        assert mdl[:4]==b'IDST' and vvd[:4]==b'IDSV'
        assert unpack(mdl,8)==unpack(vvd,8)==unpack(vtx,16)
        assert not base.with_suffix('.phy').exists()
        assert unpack(mdl,152) & 16
        n=unpack(vvd,16)
        verts=np.frombuffer(vvd,offset=unpack(vvd,56),count=12*n,dtype='<f4').reshape(n,12)
        assert np.isfinite(verts[:,4:]).all()
        assert a==[0,-90,0]
        world=verts[:,[5,4,6]]*[1.,-1.,1.]
        assert (world>=lo).all() and (world<=hi).all()
        x,y,z=(world+o).T
        # Distance to a convex solid is the max of the opposing exterior plane distances,
        # except at the front/return join where the miter is a few tenths wider.
        projected=np.maximum(3840.-x,(4948.-x-np.minimum(y,2560.-y))/math.sqrt(2.))
        assert projected.max()<13.4 and projected.min()>-.03,(name, projected.min(),projected.max())
        assert z.min()>614. and z.max()<981.
        count=unpack(mdl,204)
        textures=unpack(mdl,208)
        for i in range(count):
            off=textures+64*i
            tex=mdl[off+unpack(mdl,off):].split(b'\0')[0].decode('ascii')
            assert tex.startswith('gd_')
            vmt=(MATS/'models/greenline'/(tex+'.vmt')).read_text()
            for typ,path in re.findall('"\\$(basetexture|envmap)"\\s+"([^"]+)"',vmt):
                local=MATS/(path+'.vtf')
                other=HERE.parent/'shell/tf/materials'/(path+'.vtf')
                assert local.is_file() or (typ=='envmap' and other.is_file()),(tex,typ,path)
        print(f'{name:17s} {n:>5} vertices, {count} materials, max projection {projected.max():.2f}u')

    # Parallel center rays sampled at 4 points per unit, preserving transparency.
    # This measures the separate opaque geometric contribution through each pane.
    models=triangles()
    for side in (-1,0,1):
        a,b=((16.,328.) if side==0 else (14.*math.sqrt(2.),78.*math.sqrt(2.)))
        pix=4
        w=round((b-a)*pix)
        h=72*pix
        mask=Image.new('L',(w,h))
        draw=ImageDraw.Draw(mask)
        for name,tri in models.items():
            if name in ('gd_mirror','gd_falloff','gd_veil'):continue
            tri=tri[(tri[:,:,2].max(axis=1)>628.)&(tri[:,:,2].min(axis=1)<700.)]
            x,y,z=tri[:,:,:3].transpose(2,0,1)
            if side==0:
                u=1452.-y
                offset=3840.-x
            elif side>0:
                u=(x-3840.-y+1108.)/math.sqrt(2.)
                offset=(4948.-x-y)/math.sqrt(2.)
            else:
                u=(x-3840.+y-1452.)/math.sqrt(2.)
                offset=(y-x+2388.)/math.sqrt(2.)
            sel=(u.max(axis=1)>a)&(u.min(axis=1)<b)&(offset.min(axis=1)<15.)&(offset.max(axis=1)>0.)
            for p in np.stack(((u[sel]-a)*pix,(z[sel]-628.)*pix),axis=-1):
                draw.polygon(p.ravel().tolist(),255)
        spans=[(638,646),(648,656),(650,693)]
        fractions=[]
        for start,end in spans:
            scan=np.array(mask)[(start-628)*pix:(end-628)*pix]
            fractions.append(round(1-float(np.mean(scan))/255.,3))
        print('Window',side,'open fraction',dict(zip(spans,fractions)))


if __name__=='__main__':
    validate()

