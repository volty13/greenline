"""Validate the Process second-point build against the previous BSP and stock."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import tempfile
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
import yards as build
from room import Atlas,VMap
from validation import check
from validation.assets import check_assets,require
from passages import probes,replay
from second import daylight,shadows,choke,hardware
from secondpoint import point,capture
from secondground import ground


def overlays(base,new):
    changes=set()
    for pos in range(0,len(base.lumps[45]),352):
        before,after=(b.lumps[45][pos:pos+352] for b in (base,new))
        if before==after:continue
        oid,ti,n=struct.unpack_from('<ihH',after)
        if oid in point.retired():
            require(n&0x3fff==0 and before[:6]+before[8:]==after[:6]+after[8:],
                    f'Unexpected overlay edit {oid}')
        else:
            require(oid in point.repainted() and n&0x3fff==1,'Unknown projection')
            require(before[:4]+before[6:264]==after[:4]+after[6:264],f'Overlay target {oid}')
            require(new.names[new.tid[ti]].startswith('greenline/sq_'),f'Overlay material {oid}')
        changes.add(oid)
    require(changes==point.retired()|point.repainted(),'Overlay coverage')
    require({86,88}<=point.retired() and len(point.repainted())==6,
            'High logo panels are still visible')
    return changes


def control_points(base,new,stats):
    from secondpoint.verify import blank_deck,verify_bases
    expected={'cp_red1_prop':'1','cp_red2_prop':'1','prop_cap_C':'0',
              'cp_blu1_prop':'2','cp_blu2_prop':'2'}
    bases=[e for e in new.ents if e.get('model')=='models/props_gameplay/cap_point_base.mdl']
    require(len(bases)==5 and {e['targetname']:e['skin'] for e in bases}==expected,
            'Wrong control point model or starting skin')
    require(new.lumps[0]==base.lumps[0],'Control point logic or map entities changed')
    require(not any('cappoint_' in f.lower() for f in new.zip.namelist()),
            'Unexpected override of a floating team hologram')
    verify_bases(new.zip.read)
    blank_deck(new.zip.read('materials/greenline/sq_pad.vtf'),1024,1024)
    for i,side in [(1232,-1),(1267,1)]:
        axes=new.tinfo[new.faces[i]['tx'],:8].reshape(2,4)
        uv=axes@np.array([1664*side,2176*side,768,1])
        require(np.allclose(uv,np.rint(uv)),'Offset cap centre')
        blank_deck(new.zip.read('materials/'+new.mats[i]+'.vtf'),*np.rint(uv).astype(int))
    stats.append('5 control points, 3 base skins, 2 clear decks and original holograms')


def check_hardware(game,new,rows,stats):
    # Derive eligible slots independently from the pre-lighting models.
    # A missing replacement and an accidental change to a solid both fail.
    read=new.zip.read
    shapes,batches,_,_=hardware.layout(read,game)
    slots={i:spec['source'] for spec in rows.values() for i in spec['slots']}
    require(slots=={i:name for i,(name,_) in batches.items()} and len(slots)==747,
            'Incomplete metalwork lighting')
    for key,path in hardware.extras(rows).items():
        require(read(key)==path.read_bytes(),f'Stale model lighting asset {key}')
    spread=[]
    cabinet_slots=set()
    for key,row in rows.items():
        name=row['source']
        original=shapes[name]
        old_points=np.concatenate([a.vertices[:,:3] for a in original])
        new_points,blocks=hardware.unpack(read,key)
        if any(mat=='pc_chart' for mat,_ in blocks):
            cabinet_slots.update(row['slots'])
        def extent(verts):
            return np.stack((verts[:,:3].min(0),verts[:,:3].max(0)))
        require(np.max(abs(extent(old_points)-extent(new_points)))<.035,
                f'Hardware bounds or placement drifted on {key}')
        require({a.material for a in original}-hardware.BANDS.keys()==
                {label for label,_ in blocks}-{hardware.SHADER},f'Lost cutout or display on {key}')
        def area(vertices,indices):
            a,b,c=vertices[indices,:3].astype(float).transpose(1,0,2)
            return np.linalg.norm(np.cross(b-a,c-a),axis=1).sum()
        a=sum(area(part.vertices,part.indices) for part in original)
        b=sum(area(new_points,cells) for _,cells in blocks)
        require(abs(a-b)<max(.05,a*.001),f'Changed surface area on {key}')
        tone=[]
        for mat,idx in blocks:
            if mat!=hardware.SHADER:continue
            u,v=new_points[idx,6:].transpose(2,0,1)
            band=np.floor(v*32)
            require((np.ptp(band,axis=1)==0).all() and (band<30).all() and (band>=0).all(),
                    f'Colour bleeding on {key}')
            light=(v*32.-band)*64.
            require(light.min()>1.95 and light.max()<62.05 and u.min()>0 and u.max()<1.,
                    f'Invalid lighting coordinates on {key}')
            tone.append(light)
        spread.append(np.ptp(np.concatenate(tone))/60.)
    # A pump bank on BLU uses two different cabinet meshes. Check the final
    # lit models too, since the base mesh names disappear after this pass.
    require(cabinet_slots=={731,733,968,984,992,1052,1159,1161,1186,1207,1212,1215,1711,1712},
            'A service or pump cabinet is missing its Bamboo Glass panel')
    require(np.median(spread)>.1,'Static finishes have lost their shading')
    stats.append(f'{len(slots)} lit fittings, {len(rows)} lighting variants, dimensions and materials checked')
    return set(slots)


def check_tables(orig,base,new,s,keys,packs,stats,notes):
    require(hashlib.sha256(orig.raw).hexdigest()==build.STOCK,'Wrong Process revision')
    require(new.raw[:8]==orig.raw[:8] and new.raw[1032:1036]==orig.raw[1032:1036],'Header mismatch')
    require([a[2] for a in new.info]==[a[2] for a in orig.info],'Table versions')
    check.chunks(new)
    for k in range(64):
        if k not in check.RENDER_LUMPS:
            require(new.lumps[k]==orig.lumps[k],f'Original gameplay table {k} changed')
        if k not in {2,6,7,8,30,31,35,40,43,44,45,53,55,56,58}:
            require(new.lumps[k]==base.lumps[k],f'Unexpected edit of corridor table {k}')
        if k in (8,53):require(new.lumps[k].startswith(base.lumps[k]),'Earlier lightmaps changed')
    require(new.lumps[7]==new.lumps[58],'LDR and HDR face disagreement')
    require(np.array_equal(new.faces['style'],base.faces['style']),'Altered light style slots')
    alternate=[i for i in keys if tuple(new.faces[i]['style'])==(32,33,255,255)]
    require(len(alternate)==12,'Unexpected secondary lighting layer count')
    for i in alternate:
        f=new.faces[i]
        offset=int(f['lofs'])
        length=int(np.prod(f['lsize']+1))*4
        for chan in (8,53):
            data=new.lumps[chan]
            require(data[offset:offset+length]==data[offset+length:offset+2*length],
                    f'Quarry lighting changes on visibility switch {i}')
    changed=new.faces!=base.faces
    require(set(np.flatnonzero(changed))==keys.keys(),'Painted area differs from survey')
    touched={i for i in keys if orig.faces[i]!=base.faces[i]}
    cheeks={i for i in np.flatnonzero((s.low[:,0]>=559.97)&(s.high[:,0]<=912.03)&
            (s.low[:,1]>=1071.97)&(s.high[:,1]<=1680.03)&(s.low[:,2]>=540)&(s.high[:,2]<=880.03)&
            (s.model==0)&(abs(s.nrm[:,2])<.001))
            if base.mats[i] in ('greenline/gm_spandrel','greenline/gp_sun_wall')}
    require(len(cheeks)==42 and touched=={7810,7868,9164,9240,8798,8799}|cheeks,
            'Unexpected re-lighting outside the shared returns')
    for i in cheeks:
        require(keys[i]==('wall' if s.high[i,2]<=624.01 else 'band'),f'Choke panel coverage {i}')
    require(len(keys)-len(touched)==2366 and set(np.flatnonzero(new.mats=='greenline/gp_emblem'))=={2711,2716},
            'Unexpected number of second yard or IT receivers')
    require(np.all(new.mats[sorted(build.BILLBOARDS)]=='greenline/gl_void'),
            'Visible frame or backing at the upper billboard')
    wall=[5239,5240,5241,5242,9982,9983,9984,9985]
    require(all(keys[i]=='wall' and new.mats[i]!='greenline/gl_void' for i in wall),
            'Missing facade behind the old frame')
    require(len(base.gl)==len(new.gl),'Game section count')
    repl=build.replacements(packs)
    game,_=build.prop_edits(base,packs,repl)
    rows=json.loads((hardware.CACHE/'manifest.json').read_text(encoding='utf-8'))
    lit=check_hardware(game,new,rows,stats)
    game=hardware.attach(game,rows)
    for (name,version,source),(tag,v,payload) in zip(game,new.gl):
        require((name,version)==(tag,v),'Game section order changed')
        if name=='dprp':
            require(version==4 and len(source)-len(payload)==52*4988,'Detail sprite count')
            source=ground.prune_details(source)
        require(payload==source,f'Unexpected game section {name}')
    _,_,_,start,old=base.parse_props()
    _,_,_,end,records=new.parse_props()
    edited={i for i in range(start) if old[72*i:72*i+72]!=records[72*i:72*i+72]}
    require(edited==set(repl)|{i for i in lit if i<start},'Unplanned static prop edit')
    for i in edited:
        a,b=[check.PROP.unpack_from(block,i*72) for block in (old,records)]
        require(a[:6]==b[:6] and a[7:10]==b[7:10] and a[9]==0,f'Prop {i} moved or became solid')
    stats.append(f'{len(repl)} decorative replacements, {end-start} additions, 4988 detail sprites retired')
    painted=changed&(new.faces['disp']==-1)&(new.mats!='greenline/gl_void')
    check.check_corner_normals(base,new,stats,painted=painted)
    check.material_table(base,new,stats,extra_overlays=overlays(base,new))
    def inside(p):return np.isin(probes.floor_below(s,keys,p),sorted(keys.keys()-touched))
    check.lighting(base,new,stats,notes.append,ambient_area=inside)
    for channel in (55,56):
        before,xyz=probes.samples(base,channel)
        after,positions=probes.samples(new,channel)
        require(np.array_equal(positions,xyz),'Moved ambient probes')
        require(np.array_equal(np.any(before!=after,axis=1),inside(xyz)),'Unexpected ambient light changes')
    return edited


def check_paint(s,base,new,keys,packs,stats):
    tx=build.Finish(base)
    faces,records,p,n,f=daylight.project(s,base,keys,tx)
    tri=daylight.scene(s,base,keys,packs)
    sun,_=daylight.measure(p,n,tri,False)
    pages=shadows.layout(s,keys,tx,records,sun)
    for name,w,h,panels,group in pages:
        used=np.zeros((h,w),bool)
        for t in panels:
            x,y=t.left,t.top
            px,py=t.size
            require(0<=x<x+px<=w and 0<=y<y+py<=h,f'Chart bounds {name}')
            require(not used[y:y+py,x:x+px].any(),f'Chart overlap {name}')
            used[y:y+py,x:x+px]=True
    dims=np.frombuffer(new.lumps[2],'<i').reshape(-1,8)[new.tid[new.faces['tx']],4:6]
    for i,k in keys.items():
        t=tx.charts.get(i)
        name,w,h,*_=tx.meta[t.name if t else tx.lawns.get(i,k)]
        require(new.mats[i]==name and tuple(dims[i])==(w,h),f'Material or dimensions on {i}')
        axes=tx.axes(s,i,k)
        if t:
            axes=t.project(axes)
            xy=(s.xyz[i]-s.pivot[i])@axes[:,:3].T+axes[:,3]-[t.left,t.top]
            require((xy.min(0)>=15.98).all() and (xy.max(0)<=t.size-15.98).all(),
                    f'Clipped chart edge on {i}')
        mapped=new.tinfo[new.faces[i]['tx']]
        require(np.allclose(axes.ravel(),mapped[:8],atol=.0002,rtol=0),f'UV shift on {i}')
        require(np.array_equal(tx.pending[i],mapped[8:16]),f'Changed light axes on {i}')
    require(set(tx.lawns)==set(ground.COURT),'Incomplete road atlases')
    # Rebuild the two shared paving sheets independently from the previous
    # BSP. This checks all texels, including the untouched charts and mips.
    with tempfile.TemporaryDirectory(dir=daylight.CACHE) as private:
        paths=choke.recast(s,base,tx,keys,packs,Path(private))
        require(paths.keys()==choke.pages(base).keys(),'Missing choke sheet')
        for k,path in paths.items():
            require(new.zip.read(k)==path.read_bytes(),f'Incorrect choke lighting on {k}')
    stats.append('Choke roof shadows verified on both inclines and crowns')
    stats.append(f'{len(keys)} mapped faces, {len(tx.charts)} sunlit faces plus {len(tx.lawns)} terrain sections')


def verify(path):
    orig=VMap(build.REF)
    base=VMap(build.PRIOR)
    new=VMap(path)
    s=Atlas(orig)
    stats=[];notes=[]
    packs=tuple(build.active_packs())
    keys=build.select(s,base)
    edited=check_tables(orig,base,new,s,keys,packs,stats,notes)
    from passglass.verify import courtyard
    courtyard(new,stats)
    from passages.verify import readouts
    readouts(new)
    control_points(base,new,stats)
    stats.append('Bamboo Glass materials checked on the finished map, including all 14 electrical panels')
    check_paint(s,base,new,keys,packs,stats)
    road_sheets=choke.pages(base)
    for entry in base.zip.infolist():
        k=entry.filename
        vhv=build.VHV.fullmatch(k)
        if vhv and int(vhv[1]) in edited:
            require(k not in new.zip.NameToInfo,'Stale vertex lighting')
            continue
        if k in road_sheets:continue  # Compared in full by check_paint.
        if k==build.IT_PANEL:
            require(new.zip.read(k)==build.it_panel(base).read_bytes(),'Outdated IT wall')
            continue
        out=new.zip.getinfo(k)
        require((entry.file_size,entry.CRC)==(out.file_size,out.CRC),f'Earlier asset {k} changed')
    for name,file in build.files(packs):
        if name.startswith('materials/greenline/sg_court.'):continue
        require(new.zip.read(name)==file.read_bytes(),f'Outdated yard asset {name}')
    def approved(p):
        return max(abs(p[0]),abs(p[1]))<5200 or (p[1]>4000 and p[2]>2568)
    models,retired=check.props(orig,new,stats,notes.append,allowed=approved)
    sky={k for k in base.zip.namelist() if k.startswith('materials/skybox/')}
    check_assets(orig,new,models,retired,[],stats,notes.append,sky_files=sky,lamp_files=replay.LAMPS,
                 point_files=capture.OVERRIDES)
    for line in stats:print(line)
    for line in notes:print('REVIEW:',line)
    require(not notes,'Unresolved review notes')
    print('PASS. Collision, objectives, prior lightmaps and visibility unchanged.')
    print('SHA-256',hashlib.sha256(new.raw).hexdigest())


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('bsp',type=Path,nargs='?',default=build.CURRENT)
    verify(args.parse_args().bsp)
