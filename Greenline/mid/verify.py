"""Verify the mid preview against revision 106 and the released last points.

Run from Greenline with the kit Python, passing either the working or packed BSP.
Uses the actual BSP tables for all topology, collision, lightmap and asset tests.
"""
from pathlib import Path
import argparse
import hashlib
import re
import struct
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
import middle
from room import Atlas,VMap
from validation import check
from validation.assets import check_assets,require,in_last
from validation.edges import shared_segments
from midcargo import verify as freight

def region(p):
    x,y,z=np.asarray(p,dtype=float).T
    return (np.abs(x)<=1650)&(np.abs(y)<=2300)&(z>=320)&(z<=2110)

def finishes(new,stats):
    """Inspect the actual embedded textures, before any lighting by the engine."""
    require(not any('gm_vanes' in name.lower() for name in new.zip.namelist()),
            'Retired green window fins still packed')
    def rgb(key,width,height):
        blob=new.zip.read(f'materials/greenline/{key}.vtf')
        require(struct.unpack_from('<HH',blob,16)==(width,height),f'Wrong size for {key}')
        return np.frombuffer(blob,'u1')[-width*height*3:].reshape(height,width,3)
    stripe=rgb('gm_spandrel',1024,2048)[1408:1680]
    require(not np.ptp(stripe,axis=1).any(),'Vertical markings in the continuous lime stripe')
    require(stripe[130,0,1]>185 and stripe[130,0,2]<20,'Missing lime stripe')
    floor=rgb('gm_pad',2048,2048)
    # Test each player's view of the lettering using its orange chroma. The
    # same metric works on the sunny side and in the shade of the container.
    template=Image.new('L',(590,88))
    font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',52)
    ImageDraw.Draw(template).text((295,44),'CAPTURE  ZONE',font=font,fill=255,
                                  anchor='mm',stroke_width=1)
    expected=np.asarray(template.crop(template.getbbox()).resize((212,23),Image.Resampling.LANCZOS))
    scores=[]
    for side in (-1,1):
        x=1024+544*side
        pixels=floor[918:1130,x-11:x+12][::side,::side].transpose(1,0,2)
        tone=1.-pixels[:,:,2]/np.maximum(pixels[:,:,0],1)
        scores.append(np.corrcoef(expected.ravel(),tone.ravel())[0,1])
        require(scores[-1]>.90,f'Capture-zone lettering reversed or missing on side {side}')
    stats.append(f'Continuous lime stripe, no window fins, pad label matches {scores[0]:.3f} and {scores[1]:.3f}')

def overlays(last,new):
    altered=set()
    for pos in range(0,len(last.lumps[45]),352):
        a,b=[v.lumps[45][pos:pos+352] for v in (last,new)]
        if a==b:continue
        oid,tx,n=struct.unpack_from('<ihH',b)
        require(region(struct.unpack_from('<3f',b,328)),f'Overlay {oid} is outside mid')
        if oid in (4,5):
            mat=new.names[new.tid[tx]]
            require(mat=='greenline/gm_number'+('7' if oid==4 else '5') and
                    a[:4]+a[6:]==b[:4]+b[6:],f'Unexpected building number {oid}')
        else:
            require(n&0x3fff==0 and a[:6]+a[8:]==b[:6]+b[8:],f'Unexpected overlay {oid}')
        altered.add(oid)
    return altered

def check_panels(atlas,keys,tx,pages,new,axes,dims):
    """Undo the atlas layout using the installed BSP texture axes. Check
    the actual paving phase before testing all the face-to-face joins.
    """
    exits={7838,7862,7895,9190,9235,9264,7863,9228,7995,7996,7998,8691,8696,8697}
    require(len([i for i,k in keys.items() if k=='stairface'])==16,'Incorrect stair risers')
    stone={i for i,k in keys.items() if k=='mg_stone'}
    require(len(stone)==62 and exits<=stone,'Missed part of the mid paving')
    require({1081,8705,8706,3516,4469,8598,8274,8254,8626}<=set(tx.charts),
            'Missing fine shadow on the shutter returns')
    round_walls={i for i,k in keys.items() if k in ('wall','band') and middle.surfaces._curved(atlas,i)}
    require(len(round_walls)==58 and round_walls=={i for i,p in tx.charts.items() if p.curved},
            'Incomplete daylight projection around the two towers')
    middle.field.fit(atlas,tx)
    require(len(tx.lawns)==10 and all(new.mats[i]=='greenline/'+k and new.faces[i]['disp']!=-1
                                     for i,k in tx.lawns.items()),'Missing courtyard displacement daylight')
    for key in set(tx.lawns.values()):
        vmt=new.zip.read(f'materials/greenline/{key}.vmt').lower()
        require(b'$envmap' not in vmt and b'dirt' in vmt,'Reflective ground on a flank')
    lighting=new.zip.read('materials/models/greenline/gm_roofangle.vtf')
    require(struct.unpack_from('<HH',lighting,16)==(256,64),'Roof trim lighting size')
    ramp=np.frombuffer(lighting,'u1')[-256*64*3:].reshape(64,256,3).astype(int)
    require(np.min(ramp[-1]-ramp[0])>20 and np.min(np.diff(ramp,axis=0))>=0,
            'Roof seams no longer have a continuous shade-to-sun range')
    for name,group,w,h,panels in pages:
        paths='materials/greenline/'+name
        data=new.zip.read(paths+'.vtf')
        require(struct.unpack_from('<HH',data,16)==(w,h),'Bad atlas dimensions')
        occupied=np.zeros((h//4,w//4),bool)
        if group=='stone':
            vmt=new.zip.read(paths+'.vmt').lower()
            require(b'$envmap' not in vmt and b'concrete' in vmt,'Reflective exterior paving')
        for panel in panels:
            x,y=panel.left,panel.top
            dx,dy=panel.size
            area=occupied[y//4:(y+dy)//4,x//4:(x+dx)//4]
            require(not area.any() and area.size==dx*dy//16,'Overlapping shadow charts')
            area[:]=True
            for i in panel.faces:
                require(new.mats[i]=='greenline/'+name,f'Wrong projected material on {i}')
                uv=atlas.xyz[i]@axes[i,:,:3].T+axes[i,:,3]-[x,y]
                require(np.min(uv)>15.8 and np.min(panel.size-uv)>15.8,
                        f'Missing mipmap gutter on {i}')
                axes[i]=panel.restore(axes[i])
                expected=tx.axes(atlas,i,keys[i])
                require(np.allclose(axes[i],expected,atol=.002,rtol=0),f'UV shift on {i}')
                dims[i]=tx.meta[keys[i]][1:3]
                if i in stone:
                    require(np.allclose(axes[i],[[4,0,0,0],[0,4,0,0]]),
                            f'Misaligned paving on {i}')
    require(all(i in tx.charts for i in stone),'Stone missing from daylight pass')
    cuts=[i for i,k in keys.items() if k=='drumcut']
    require(len(cuts)==32 and all(new.mats[i]=='greenline/ma_drumcut' for i in cuts),
            'Uncut tower wall behind the glazing')

def edges(atlas,keys,new,last):
    """Check both ends of all coplanar joins, including split T joints."""
    faces=np.array([i for i,k in keys.items() if k!='hidden' and atlas.model[i]==0
                    and new.faces[i]['disp']==-1])
    i,j,a,b=shared_segments(faces,atlas.xyz)
    axes=new.tinfo[new.faces['tx'],:8].astype(float).reshape(-1,2,4)
    dims=np.frombuffer(new.lumps[2],'<i').reshape(-1,8)[new.tid[new.faces['tx']],4:6]
    tx=middle.Exterior(last)
    pages=middle.detail.layout(atlas,keys,tx)
    check_panels(atlas,keys,tx,pages,new,axes,dims)
    groups=np.array([keys.get(k,'') for k in range(len(new.faces))])
    same=groups[i]==groups[j]
    wall=np.isin(groups[i],['wall','band','drumcut'])&np.isin(groups[j],['wall','band','drumcut'])
    aligned=(atlas.v.norm[i]*atlas.v.norm[j]).sum(1)>.99999
    test=(same|wall)&aligned&(np.linalg.norm(b-a,axis=1)>1.)
    i,j,p,q=i[test],j[test],a[test],b[test]
    def project(f,pt):
        return np.einsum('ijk,ik->ij',axes[f,:,:3],pt)+axes[f,:,3]
    period=np.minimum(dims[i],dims[j])
    def delta(pt):
        diff=project(i,pt)-project(j,pt)
        return abs(diff-period*np.rint(diff/period))
    err=np.maximum(delta(p),delta(q)).max(1)
    bad=np.flatnonzero(err>.065)
    if len(bad):
        print('UV review:',[(int(i[t]),int(j[t]),str(groups[i[t]]),str(groups[j[t]]),round(float(err[t]),4)) for t in bad[:12]])
    require(len(bad)==0,f'{len(bad)} discontinuous planar joins')
    return f'{len(i)} matching coplanar joins, worst texture error {err.max():.4f} texels'

def verify(path,reference):
    orig=VMap()
    last=VMap(reference)
    new=VMap(path)
    require(hashlib.sha256(orig.raw).hexdigest()==middle.STOCK,'Unexpected Process version')
    require(new.raw[:8]==orig.raw[:8] and new.raw[1032:1036]==orig.raw[1032:1036],'Header mismatch')
    require([a[2] for a in new.info]==[a[2] for a in orig.info],'Incorrect table versions')
    check.chunks(new)
    stats=[]
    notes=[]
    for idx in range(64):
        if idx not in check.RENDER_LUMPS:
            require(orig.lumps[idx]==new.lumps[idx],f'Original gameplay table {idx} changed')
        if idx not in {0,2,6,7,8,30,31,35,40,43,44,45,53,55,56,58}:
            require(last.lumps[idx]==new.lumps[idx],f'Unexpected edit of last table {idx}')
        if idx in (8,53):
            require(new.lumps[idx].startswith(last.lumps[idx]), 'Earlier lightmaps changed')
    require(last.lumps[7]==last.lumps[58] and new.lumps[7]==new.lumps[58],'HDR/LDR surfaces differ')
    require(new.lumps[0]==middle.entities(last,True) and len(new.ents)==len(orig.ents),'Unexpected entity edits')
    check.entities(orig,last,stats,lambda _:None)
    require([(a,b) for a,b,_ in orig.gl]==[(a,b) for a,b,_ in new.gl],'Game section order changed')
    for (name,version,source),(_,_,payload) in zip(orig.gl,new.gl):
        if name=='sprp':continue
        if name=='dprp':
            require(version==4,'Unknown sprite layout')
            source=middle.ground.prune_details(source)
        require(source==payload,f'Unexpected game section {name}')
    s=Atlas(orig)
    keys=middle.surfaces_for(s)
    touched=np.flatnonzero(new.faces!=last.faces)
    require(np.array_equal(touched,sorted(keys)),'Changed face set differs from planned mid surfaces')
    require(not set(touched).intersection(s.ids),'Last surface changed')
    require(all(new.mats[i].startswith('greenline/') for i in keys),'Stock material on a mid face')
    painted=(new.mats!='greenline/gl_void')&(new.faces['disp']==-1)&(new.faces!=last.faces)
    check.check_corner_normals(last,new,stats,painted=painted)
    check.material_table(last,new,stats,extra_overlays=overlays(last,new))
    check.lighting(last,new,stats,notes.append,ambient_area=region)
    stats.append(edges(s,keys,new,last))
    finishes(new,stats)
    freight.check(new.zip,stats)
    swaps=middle.replacements(last,True)
    _,_,_,nlast,old=last.parse_props()
    _,_,_,nnew,data=new.parse_props()
    changed={i for i in range(nlast) if old[i*72:(i+1)*72]!=data[i*72:(i+1)*72]}
    require(changed==set(swaps),'Unplanned prop replacement')
    for i in changed:
        a,b=[check.PROP.unpack_from(d,72*i) for d in (old,data)]
        require(a[:6]==b[:6] and a[7:10]==b[7:10] and a[9]==0,f'Prop {i} moved or became solid')
    def approved(p):
        return in_last(p) or region(p) or (p[1]>4000 and p[2]>2568)
    models,retired=check.props(orig,new,stats,notes.append,allowed=approved)
    sky=set()
    for name,file in middle.source_assets():
        require(new.zip.read(name)==file.read_bytes(),f'Incorrect or outdated payload {name}')
        if name.startswith('materials/skybox/'):
            sky.add(name)
            if name.endswith('.vmt'):
                alias=name.replace('gl_cirrus','sky_trainyard_01')
                require(new.zip.read(alias)==new.zip.read(name),f'Missing playback sky {alias}')
                sky.add(alias)
    require(len(sky)==18,'Incomplete skyline')
    for entry in last.zip.infolist():
        k=entry.filename
        vhv=re.fullmatch(r'sp_(?:hdr_)?(\d+)\.vhv',k,re.I)
        if vhv and int(vhv[1]) in changed:
            require(k not in new.zip.NameToInfo,'Stale vertex lighting')
            continue
        out=new.zip.getinfo(k)
        require((entry.file_size,entry.CRC)==(out.file_size,out.CRC),f'Earlier asset {k} changed')
    check_assets(orig,new,models,retired,[],stats,notes.append,sky_files=sky)
    for line in stats:print(line)
    for warning in notes:print('REVIEW:',warning)
    print(f'{len(keys)} mid faces, {len(changed)} prop replacements, {nnew-nlast} additions, '
          'stock visibility and physics intact, all earlier lightmaps and last faces retained')
    print(f'PASS with {len(notes)} review notes. SHA-256 {hashlib.sha256(new.raw).hexdigest()}')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bsp',type=Path,nargs='?',default=middle.OUTPUT)
    parser.add_argument('--last',type=Path,default=middle.BASE)
    args=parser.parse_args()
    verify(args.bsp,args.last)
