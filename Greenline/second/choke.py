"""Continue the second yard's roof shadows over the existing choke paving."""
import struct
import numpy as np
from mid import daylight as mid,detail
from midground import ground
from passages import sunprint
from second import daylight
import textiles

# Each crossing consists of two inclines and a shared level crown. The split
# at the truss is between material sheets, even across the same horizontal plane.
PAVING=((7852,7842),(7854,),(9236,9265),(9237,),
        (7838,7862,7895),(7857,7863),(9190,9235,9264),(9227,9228))


def pages(base):
    # The number of wall sheets in front of this paving varies with the
    # coverage of the roof shadows. Read the actual packing from the BSP.
    result={}
    for group in PAVING:
        material=base.mats[group[0]]
        if group[0] in sunprint.PAVING:
            assert material=='greenline/gp_sun_stone'
        else:
            assert material.startswith('greenline/gm_stone_')
        assert all(base.mats[k]==material for k in group)
        result.setdefault('materials/'+material+'.vtf',[]).append(group)
    return result


def charts(s,base,tx,page):
    # Recover the padded charts from the input BSP, so the receiving faces
    # keep their existing texture projection and lightmap addressing.
    for group in pages(base)[page]:
        i=group[0]
        axes=base.tinfo[base.faces['tx'][list(group)],:8].reshape(-1,2,4)
        uv=ground.axes(s,i,'mg_stone',*tx.meta['mg_stone'][3:])*.5
        assert np.all(axes==axes[0]) and np.array_equal(axes[0,:,:3],uv[:,:3])
        assert all('materials/'+base.mats[k]+'.vtf'==page for k in group)
        points=np.concatenate([s.xyz[k] for k in group])
        normal=s.v.norm[i]
        distance=float(np.mean(points@normal))
        if i in sunprint.PAVING:
            plane=s.v.planes[s.v.faces[i]['planenum']]
            distance=float(plane[3]*(1 if plane[:3]@normal>0 else -1))
        assert np.max(abs(points@normal-distance))<.01
        xy=points@uv[:,:3].T+uv[:,3]
        lo=(np.floor(xy.min(0)/4.)*4.-detail.PAD).astype(int)
        hi=(np.ceil(xy.max(0)/4.)*4.+detail.PAD).astype(int)
        panel=detail.Panel(group,'mg_stone',uv,lo,hi-lo,normal,distance)
        panel.left,panel.top=np.rint(axes[0,:,3]-uv[:,3]+lo).astype(int)
        assert np.array_equal(panel.project(uv*2),axes[0])
        yield panel


def recast(s,base,tx,keys,packs,dest):
    # The yard adds eaves and equipment after the corridor is built. Include
    # those casters up both inclines and over their crowns. Exclude just the
    # two interpenetrating ground meshes from the ramp's ray tests.
    sky=daylight.scene(s,base,keys,packs,skip=(11002,11017))
    albedo=sunprint.art(base,tx,'mg_stone')
    saved=textiles.MATROOT
    assets={}
    try:
        textiles.MATROOT=dest/'materials'
        for page in pages(base):
            src=base.zip.read(page)
            w,h=struct.unpack_from('<HH',src,16)
            assert src[52:56]==bytes([2,0,0,0]) and w==h==4096
            out=np.frombuffer(src,'u1')[-w*h*3:].reshape(h,w,3).copy()
            for panel in charts(s,base,tx,page):
                x,y=panel.left,panel.top
                dx,dy=panel.size
                assert 0<=x<x+dx<=w and 0<=y<y+dy<=h
                out[y:y+dy,x:x+dx]=detail.paint(panel,albedo,sky,mid)
            name=page.removeprefix('materials/').removesuffix('.vtf')
            assets[page]=textiles.vtf(name,out,clamp=True)
    finally:
        textiles.MATROOT=saved
    return assets
