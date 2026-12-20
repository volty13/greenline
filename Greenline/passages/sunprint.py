"""Resolve daylight at the doors without blurring the indoor lightmaps.

Each exposed planar run shares one chart across all its brush seams. The
shader still lights it in both HDR and LDR. Only visibility of the solar
disk is stored in the fine surface texture. The light/shade ratio comes
from the actual stitched lightmap at the same point on the surface.
"""
from collections import defaultdict
from pathlib import Path
import hashlib
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt,maximum_filter,gaussian_filter
from mid import daylight,detail
from validation.edges import shared_segments
from stitch import weights
from passages import inlays,atria
import textiles

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'build/passages/shade/fine'
# The crown of the ramp is shared with mid. Match both the irradiance
# and the baked shadow colour in that existing pavement exactly.
PAVING={7842,7852,7854,9236,9237,9265}
# Ramps at both ends of the truss, the two IT levels, crossings to lobby,
# glazed lightwell and stair mouths. Expand from the sunlit part of each
# surface over the entire connected plane, including T junctions.
CUTS={
    7852,7854,9236,9237,7798,7801,7893,9133,9137,9157,
    7226,7287,7285,8762,8764,8775,7170,7150,7151,157,7143,7165,
    679,1636,8789,8791,9553,9123,8948,7225,7289,
    1070,1743,1804,2238,3118,3348,4590,
}
FAMILIES={'floor':'tile','mg_stone':'stone','riser':'stone',
          **dict.fromkeys(inlays.RIBBONS,'wall'),
          'band':'wall','white':'frame','trim':'edge'}

def patches(s,keys,tx):
    parent={i:i for i,k in keys.items() if not s.model[i] and k in FAMILIES}
    assert CUTS<=parent.keys()
    chosen=CUTS|atria.candidates(s,keys)|atria.panes().keys()
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return int(i)
    a,b,*_=shared_segments(np.array(list(parent)),s.xyz)
    for i,j in zip(a,b):
        if keys[i]!=keys[j] or np.linalg.norm(s.v.norm[i]-s.v.norm[j])>1.e-5:continue
        if s.v.faces[i]['planenum']!=s.v.faces[j]['planenum']:continue
        if not np.allclose(tx.axes(s,i,keys[i]),tx.axes(s,j,keys[j]),atol=.00002):continue
        r,t=find(i),find(j)
        parent[max(r,t)]=min(r,t)
    groups=defaultdict(list)
    for i in parent:groups[find(i)].append(i)
    for i,g in groups.items():
        if chosen.isdisjoint(g):continue
        n=s.v.norm[i].copy()
        xyz=np.concatenate([s.xyz[j] for j in g])
        # Source snaps a few T junctions along the IT consoles up to
        # 0.181 units off the floor. Use the actual BSP lightmap plane.
        plane=s.v.planes[s.v.faces[i]['planenum']]
        distance=float(plane[3]*(1 if plane[:3]@n>0 else -1))
        assert np.max(abs(xyz@n-distance))<.205,(g,np.ptp(xyz@n))
        uv=tx.axes(s,i,keys[i]).astype('f')*.5
        xy=xyz@uv[:,:3].T+uv[:,3]
        lo=(np.floor(xy.min(0)/4.)*4.-detail.PAD).astype(int)
        hi=(np.ceil(xy.max(0)/4.)*4.+detail.PAD).astype(int)
        yield detail.Panel(tuple(g),keys[i],uv,lo,hi-lo,n,distance)

def layout(s,keys,tx):
    sheets=defaultdict(list)
    for panel in patches(s,keys,tx):
        name='windows' if not atria.panes().keys().isdisjoint(panel.faces) else FAMILIES[panel.material]
        sheets[name].append(panel)
    pages=[]
    # Sort tall panels first, trying heights left by the shorter strips
    # already packed in each sheet. Store only whole, padded planar runs.
    for group,items in sheets.items():
        items.sort(key=lambda t:(-t.size[1],-t.size[0],t.faces[0]))
        number=0
        while items:
            width=4096 if (max(t.size[0] for t in items)>2048 or
                           sum(np.prod(t.size) for t in items)>6800000) else 2048
            height=np.zeros(width,np.int32)
            candidates={0}
            name='gp_sun_'+group+('_'+str(number) if number else '')
            packed=[];rest=[]
            for t in items:
                w,h=map(int,t.size)
                top,left=min((int(height[x:x+w].max()),x) for x in candidates if x+w<=width)
                if top+h>4096:
                    rest.append(t)
                    continue
                t.top,t.left=top,left
                height[left:left+w]=top+h
                candidates.add(left+w)
                t.name=name
                packed.append(t)
                for i in t.faces:tx.highres[i]=t
            assert packed
            w=1<<(max(candidates)-1).bit_length()
            h=1<<(int(height.max())-1).bit_length()
            tx.meta[name]=('greenline/'+name,w,h,2.,2.)
            pages.append((name,w,h,packed))
            items=rest
            number+=1
    return pages

def support(faces,records,solar,fine):
    # Broaden the *support*, never the shadow edge itself. A few spare
    # luxels outside each cut let the fine texture reproduce the penumbra
    # while fully enclosed regions retain their ordinary diffuse albedo.
    mask=np.zeros_like(solar)
    for i,j,count in records:
        if i not in fine:continue
        sl=slice(j,j+count)
        w,h=faces[i]['lsize']+1
        sun=solar[sl].reshape(h,w)
        near=maximum_filter((sun>.001).astype('f'),size=9)
        mask[sl]=gaussian_filter(near,1.,mode='nearest').ravel()
    return mask

def art(base,tx,material):
    if material in inlays.RIBBONS:
        source=inlays.paint(base,material)
    else:
        name,w,h,*_=tx.meta[material]
        vtf=base.zip.read('materials/'+name+'.vtf')
        assert vtf[52:56]==b'\x02\x00\x00\x00'
        source=np.frombuffer(vtf,'u1')[-w*h*3:].reshape(h,w,3)
    h,w=source.shape[:2]
    return source.reshape(h//2,2,w//2,2,3).mean((1,3),dtype='f')

def transmission(s,panel,xyz,scene,windows,key,external,internal):
    """Resolve the actual light mask, independent of material and exposure."""
    ids=set(panel.faces)
    cast_out=not ids.isdisjoint(external)
    cast_in=not ids.isdisjoint(internal)
    sig=hashlib.sha256(key)
    sig.update(repr((panel.faces,panel.low,panel.size,panel.uv,cast_out,cast_in)).encode())
    target=CACHE/'masks'/(sig.hexdigest()[:20]+'.npy')
    if target.exists():
        return np.load(target,allow_pickle=False)
    n=panel.normal
    result=np.zeros(xyz.shape[:2],'f')
    if cast_out:
        result=detail.cast_fine(daylight,scene,xyz,n)
        if panel.material!='band':
            result*=max(0.,n@daylight.SUN)**.53
    if cast_in:
        local=windows.sample(xyz.reshape(-1,3),n,fine=True).reshape(result.shape)
        local=gaussian_filter(local,.84,mode='nearest')
        result=np.maximum(result,local)
    if panel.material!='band':
        result=np.clip(result*1.12,0.,1.)**.84
    target.parent.mkdir(exist_ok=True,parents=True)
    data=result.astype('f')
    tmp=target.with_suffix('.partial.npy')
    np.save(tmp,data,allow_pickle=False)
    tmp.replace(target)
    return data

def paint(s,panel,source,scene,light,offset,axes,faces,windows,maskinfo):
    if panel.faces[0] in PAVING:
        assert set(panel.faces)<=PAVING
        return detail.paint(panel,source,scene,daylight)
    w,h=map(int,panel.size)
    u,v=panel.low
    x=np.arange(w)+u
    y=np.arange(h)+v
    albedo=source[y[:,None]%source.shape[0],x[None,:]%source.shape[1]]
    uv=panel.uv
    n=panel.normal
    inv=np.linalg.inv(np.vstack((uv[:,:3],n))).astype('f')
    first=inv@np.array([.5+u-uv[0,3],.5+v-uv[1,3],panel.distance],'f')
    xyz=first+np.arange(w,dtype='f')[None,:,None]*inv[:,0]+np.arange(h,dtype='f')[:,None,None]*inv[:,1]
    # The source texture and its illumination use distinct, face-local axes.
    # Calculate both sides of each material join using their actual grids.
    index=Image.new('I',(w,h),-1)
    draw=ImageDraw.Draw(index)
    for i in panel.faces:
        shape=s.xyz[i]@uv[:,:3].T+uv[:,3]-panel.low
        draw.polygon([tuple(pt) for pt in shape],fill=i)
    owner=np.asarray(index)
    gap=owner<0
    assert not gap.all()
    ratio=np.ones((h,w,3),'f')
    for i in panel.faces:
        where=np.flatnonzero(owner==i)
        for start in range(0,len(where),81920):
            sel=where[start:start+81920]
            loc=xyz.reshape(-1,3)[sel]
            t=axes[i]
            coords=loc@t[:,:3].T+t[:,3]-faces['lmin'][i]
            ids,blend=weights(coords,np.broadcast_to(faces['lsize'][i],coords.shape).astype(int),
                              np.full(len(sel),offset[i],int))
            samples=np.einsum('ijk,ij->ik',light[ids],blend)
            ratio.reshape(-1,3)[sel]=np.clip(samples[:,3:]/samples[:,:3],.06,1.)**(1/2.2)
    # Pad the material chart with its real edge illumination. This avoids
    # sampling the far side of the door jamb through the lower mip levels.
    extended=distance_transform_edt(gap,return_distances=False,return_indices=True)
    visible=transmission(s,panel,xyz,scene,windows,*maskinfo)
    scale=ratio+(1.-ratio)*visible[...,None]
    scale[gap]=scale[extended[0][gap],extended[1][gap]]
    albedo*=scale
    pixels=np.clip(np.rint(albedo),0,255).astype('u1')
    windows_by_face=atria.panes()
    if windows_by_face.keys().isdisjoint(panel.faces):return pixels
    alpha=np.full((h,w),255,'u1')
    for i in panel.faces:
        if i not in windows_by_face:continue
        lo,hi=windows_by_face[i]
        opening=np.all((xyz>=lo-.03)&(xyz<=hi+.03),axis=2)
        assert opening.any()
        alpha[opening]=0
    return np.dstack((pixels,alpha))

def render(s,base,tx,pages,tri,records,faces,light,windows,solar,glass):
    saved=textiles.MATROOT
    assets={}
    offset={i:j for i,j,count in records}
    axes=np.frombuffer(tx.info,'<f').reshape(-1,18)[faces['tx'],8:16].astype(float).reshape(-1,2,4)
    sources={k:art(base,tx,k) for k in FAMILIES}
    stamp=hashlib.sha256(tri)
    for path in (Path(__file__),Path(detail.__file__),Path(daylight.__file__),ROOT/'occlusion/trace.rs',
                 Path(atria.__file__),Path(atria.__file__).with_suffix('.rs')):
        stamp.update(path.read_bytes())
    stamp.update(atria.openings())
    stamp.update(bytes([windows.quick]))
    external={i for i,j,c in records if np.max(solar[j:j+c])>0.}
    internal={i for i,j,c in records if np.max(glass[j:j+c,2])>0.}
    maskinfo=(stamp.digest(),external,internal)
    for data in sources.values():stamp.update(data.tobytes())
    for i,j,count in records:
        if i in tx.highres:
            stamp.update(light[j:j+count].tobytes())
            stamp.update(axes[i].tobytes())
    stamp.update(repr(pages).encode())
    try:
        textiles.MATROOT=CACHE/stamp.hexdigest()[:16]/'materials'
        for name,w,h,items in pages:
            mat='greenline/'+name
            dest=textiles.MATROOT/(mat+'.vtf')
            if not dest.exists():
                print('Fine daylight',name,w,h,len(items),'panels',flush=True)
                color=np.zeros((h,w,4 if name.startswith('gp_sun_windows') else 3),'u1')
                for t in items:
                    x,y=t.left,t.top
                    tw,th=t.size
                    color[y:y+th,x:x+tw]=paint(s,t,sources[t.material],tri,light,offset,axes,
                                               faces,windows,maskinfo)
                textiles.vtf(mat,color,clamp=True)
            # Retain exactly the same material properties on both sides
            # of the light cut and at the joins with existing finishes.
            key=items[0].material
            old=tx.meta['wall' if FAMILIES[key]=='wall' else key][0]
            vmt=base.zip.read('materials/'+old+'.vmt').replace(old.encode(),mat.encode())
            if name.startswith('gp_sun_windows'):
                vmt=vmt.replace(b'}',b'\t"$alphatest" "1"\n\t"$alphatestreference" "0.5"\n}')
            assets['materials/'+mat+'.vmt']=vmt
            assets['materials/'+mat+'.vtf']=dest.read_bytes()
    finally:
        textiles.MATROOT=saved
    return assets
