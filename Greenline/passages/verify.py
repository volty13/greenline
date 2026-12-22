"""Independent offline checks for the corridor build against both predecessor BSPs."""
from pathlib import Path
import argparse
import hashlib
import re
import struct
import sys
from collections import Counter
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
import corridors as build
from room import Atlas,VMap
from validation import check
from validation.assets import check_assets,require
from validation.edges import shared_segments
from passages import finish,foliage,thresholds,replay,probes,inlays
from midcargo import verify as freight
from passmarks import wayfind
from sun import decode
from stitch import weights

def entities(base,new,stats):
    old=re.findall(br'\{.*?\}',base.lumps[0],re.S)
    blocks=re.findall(br'\{.*?\}',new.lumps[0],re.S)
    require(len(old)==len(blocks)==1024 and new.lumps[0].endswith(b'\0'),'Entity count or terminator changed')
    spots=set(finish.fixtures('spot'))
    glows=set(finish.fixtures('glow'))
    require(len(spots)==108 and len(glows)==10,'Incomplete lamp replacements')
    touched=set()
    for i,(before,after) in enumerate(zip(old,blocks)):
        if before==after:continue
        touched.add(i)
        if i in spots:
            require(base.ents[i]['classname']=='point_spotlight','Spot class mismatch')
            before=before.replace(b'"spawnflags" "3"',b'"spawnflags" "2"')
            before=re.sub(br'"renderamt" "\d+"',b'"renderamt" "0"',before)
        elif i in glows:
            require(base.ents[i]['classname']=='env_lightglow','Glow class mismatch')
            before=re.sub(br'"rendercolor" "[\d ]+"',b'"rendercolor" "0 0 0"',before)
        require(before==after,f'Changed entity output, key or identity at {i}')
    require(touched==spots|glows,'Inconsistent fixture set')
    stats.append(f'All {len(old)} entity slots retained. Only {len(spots)} retired beams and {len(glows)} glows edited')

def overlays(base,new,keys):
    changed=set()
    for pos in range(0,len(base.lumps[45]),352):
        before,after=[b.lumps[45][pos:pos+352] for b in (base,new)]
        if before==after:continue
        oid,ti,n=struct.unpack_from('<ihH',after)
        targets=struct.unpack_from(f'<{struct.unpack_from("<H",before,6)[0]&0x3fff}i',before,8)
        require(set(targets)&keys.keys(),f'Overlay outside the passages {oid}')
        if oid in wayfind.ids():
            require(n&0x3fff and before[:4]+before[6:264]==after[:4]+after[6:264],
                    f'Moved direction sign {oid}')
            route=next(r for r in wayfind.ROUTES if oid in (r.red[0],r.blue[0]))
            side=1 if oid==route.red[0] else -1
            require(new.names[new.tid[ti]]=='greenline/'+route.key,'Wrong guide material')
            require(np.allclose(struct.unpack_from('<3f',after,328),
                                np.array(route.center)*[side,side,1]),f'Misaligned sign {oid}')
        else:
            require(n&0x3fff==0 and before[:6]+before[8:]==after[:6]+after[8:],
                    f'Unexpected overlay {oid}')
        changed.add(oid)
    require({17,21,163,164}|wayfind.ids()<=changed,'Missing glass, spawn or route edits')
    return changed

def boundaries(s,base,new,keys,stats):
    contacts,_,_=thresholds.join_set(s,base,keys)
    f=new.faces
    info=new.tinfo[f['tx'],8:16].astype(float).reshape(-1,2,4)
    for channel in (53,8):
        data=decode(np.frombuffer(new.lumps[channel],'u1').reshape(-1,4))
        worst=0.
        for i,j,p,q in contacts:
            xyz=np.linspace(p,q,max(4,round(np.linalg.norm(q-p))))
            def at(k):
                uv=xyz@info[k,:,:3].T+info[k,:,3]-f['lmin'][k]
                a,w=weights(uv,np.broadcast_to(f['lsize'][k],uv.shape).astype(int),
                            np.full(len(uv),int(f['lofs'][k])//4,int))
                radiance=np.einsum('ijk,ij->ik',data[a],w)
                return 200*(radiance/316.)**(1/2.2)
            delta=np.max(abs(at(i)-at(j)),axis=1)
            worst=max(worst,float(np.median(delta)))
            require(np.median(delta)<3.,f'Unmatched threshold {i} to {j} on channel {channel}')
        stats.append(f'{len(contacts)} doorway seams on channel {channel}, worst median channel jump {worst:.2f}/255')

def materials(s,base,new,keys,stats):
    from passages import sunprint
    tx=finish.Finish(base)
    pages=sunprint.layout(s,keys,tx)
    newaxes=new.tinfo[new.faces['tx'],:8].astype(float).reshape(-1,2,4).copy()
    dims=np.frombuffer(new.lumps[2],'<i').reshape(-1,8)[new.tid[new.faces['tx']],4:6].copy()
    for name,w,h,panels in pages:
        used=np.zeros((h,w),bool)
        for panel in panels:
            x,y=panel.left,panel.top
            px,py=panel.size
            require(0<=x<x+px<=w and 0<=y<y+py<=h,f'Lighting chart bounds {name}')
            require(not used[y:y+py,x:x+px].any(),f'Lighting chart overlap {name}')
            used[y:y+py,x:x+px]=True
    for i,k in keys.items():
        panel=tx.highres.get(i)
        name,w,h,u,v=tx.meta[panel.name if panel else k]
        require(new.mats[i]==name,f'{i} expected {name}, got {new.mats[i]}')
        require(tuple(dims[i])==(w,h),f'Incorrect texdata size on {i}')
        if panel:
            xy=s.xyz[i]@newaxes[i,:,:3].T+newaxes[i,:,3]-[panel.left,panel.top]
            require((xy.min(0)>=15.98).all() and (xy.max(0)<=panel.size-15.98).all(),
                    f'Sunlight chart edge clipping on {i}')
            newaxes[i]=panel.restore(newaxes[i])
            dims[i]=tx.meta[k][1:3]
        require(np.allclose(newaxes[i],tx.axes(s,i,k),atol=.001,rtol=0),f'Axis shift {i}')
        if k in ('floor','mg_stone'):
            require(np.allclose(abs(newaxes[i,:,:2]),np.eye(2)*4),f'Inconsistent floor pitch on {i}')
    world=np.array([i for i in keys if not s.model[i] and keys[i]!='hidden'])
    a,b,p,q=shared_segments(world,s.xyz)
    kind=np.array([tx.alias.get(keys.get(i),keys.get(i,'')) for i in range(len(s.xyz))])
    mask=((s.v.norm[a]*s.v.norm[b]).sum(1)>.99999)&(kind[a]==kind[b])
    a,b,p,q=a[mask],b[mask],p[mask],q[mask]
    def delta(pt):
        def uv(ids):
            return np.einsum('ijk,ik->ij',newaxes[ids,:,:3],pt)+newaxes[ids,:,3]
        d=uv(a)-uv(b)
        return abs(d-dims[a]*np.rint(d/dims[a])).max(axis=1)
    err=np.maximum(delta(p),delta(q))
    bad=np.flatnonzero(err>.065)
    require(not len(bad),f'Panel discontinuities {[(int(a[i]),int(b[i]),round(float(err[i]),2)) for i in bad[:12]]}')
    stats.append(f'{len(a)} flat joins in the corridors. Worst alignment difference {err.max():.4f} texels')
    stats.append(f'{len(tx.highres)} sunlit faces share {len(pages)} daylight textures with mip padding')

def stripe_corners(s,keys,sampler,stats,mode):
    """Compare the stripe on each side of a bend in the actual lit BSP."""
    from passages import inlays
    paint=set(inlays.COURSES)|{'wall','band'}
    walls=[i for i in keys if keys[i] in paint and not s.model[i] and abs(s.nrm[i,2])<.03]
    # The only free ends are the two short garden walls.
    stops={(7208,7322),(9296,9324)}
    # The long inside wall has an 8-unit starter, a short mid section
    # and a long Last face. Verify the whole plane, both bends and the
    # short return to the jamb even if the source route boundary moves.
    rollout=set()
    for turn in finish.ROLLOUT:
        require(all(keys.get(i)=='landing' for i in turn),f'Unpainted rollout wall {turn}')
        for i,j in ((0,1),(3,4)):
            rollout.add(tuple(sorted((turn[i],turn[j]))))
    require(all(keys.get(i)==k for i,k in finish.STAIR_FINISH.items()),'Lobby door paint')
    rollout.update({(6887,7002),(6987,7161),(9941,10063),(9868,10066),
                    (6885,6987),(9863,10063),(6971,6986),(10060,10061)})
    for turn in finish.BOILER_TURNS:
        for i,j in zip(turn,turn[1:]):
            if abs(s.nrm[i]@s.nrm[j])<.001:
                rollout.add(tuple(sorted((i,j))))
    # At the two right lintels the painted stripe continues under a
    # mitred luminous sheet. Its final leg lies on the white court wall.
    # Check that the actual sheet covers the entire transition in height
    # and turns the corner, then compare the exposed height as elsewhere.
    from passcove.layout import RUNS
    from passcove.build import validate
    from occlusion.fittings import model,place
    boiler=next(run for run in RUNS if run.name=='boiler')
    first=boiler.legs[0]
    require(tuple(first.a[:2])==(2304,1584) and tuple(first.b[:2])==(2624,1584) and
            np.isclose(first.a[3],772.08) and np.isclose(first.right,-1.) and
            all(np.allclose(first.edge(1,d),boiler.legs[1].edge(0,d)) for d in (.65,2.35,3.8)),
            'Open rail at the top of the lobby stairs')
    leg=boiler.legs[-1]
    require(tuple(leg.a[:2])==(2624,1108) and tuple(leg.b[:2])==(2624,1088) and
            np.isclose(leg.a[2],827.92) and np.isclose(leg.a[3],772.08) and
            np.isclose(leg.left,-1.) and np.allclose(leg.edge(0,.65),boiler.legs[-2].edge(1,.65)),
            'Missing glazed corner over the boiler door')
    mesh=model(ROOT/'passcove/tf/models/greenline/pcv_boiler.mdl')
    validate(place(mesh,boiler.pivot(),[0,-90,0]),boiler)
    folded={6882,9870}
    checked=wrapped=grooves=0
    seen=set()
    def green(i,p,q,points):
        nonlocal grooves
        rgb=sampler.at(i,points)
        # A shaded vertical groove through the paint can fall to 39/255
        # at the sewer gate. Identify it by hue and check the absolute
        # elevation too, even when both adjoining faces are equally dark.
        paint=(rgb[:,1]>rgb[:,2]*1.65)&(rgb[:,1]>32)
        if keys[i] not in inlays.COURSES:return paint
        shift=96 if i in finish.BROOK_BANK else 0
        z_world=points[:,2]+shift
        expected=np.zeros(len(points),bool)
        for bottom,top in inlays.COURSES[keys[i]]:
            expected|=(z_world>=bottom)&(z_world<top)
            joint=(bottom+top)/2+2-shift
            if min(p[2],q[2])+2<=joint<=max(p[2],q[2])-2:
                # The physical highlight is one texel below the panel edge.
                # Check its position in the actual lit atlas, independently of
                # the two boundary heights. A flat painted strip fails here.
                z=joint+np.array([-2.,-.125,2.])
                sample=sampler.at(i,p+((z-p[2])/(q[2]-p[2]))[:,None]*(q-p))
                colour=(sample[:,2]+1)/(sample[:,1]+1)
                require(colour[1]-max(colour[0],colour[2])>.34,f'Missing bevel on {i} at {joint}')
                grooves+=1
                # Filtering the bright joint can make the single sample at
                # the crossing look neutral. Only bridge that isolated pixel.
                gap=abs(points[1:-1,2]-joint)<.65
                paint[1:-1]|=gap&paint[:-2]&paint[2:]
        require(np.array_equal(paint,expected),f'Unexpected stripe coverage at {i}')
        if i in folded and np.allclose(np.abs([p[:2],q[:2]]),leg.a[:2]):
            paint|=(points[:,2]>=leg.a[3])&(points[:,2]<leg.a[2])
        return paint
    for a,b,p,q in zip(*shared_segments(np.array(walls),s.xyz)):
        if abs(p[2]-q[2])<4 or s.v.norm[a]@s.v.norm[b]>.9999:continue
        # Keep a sample at every world half-unit centre even on fractional
        # piers. Check the first and last quarter-unit paint rows as well.
        # Avoid blending a wall sample with its neighbour across a boundary.
        lo,hi=sorted([p[2],q[2]])
        z=np.arange(np.ceil(lo-.5),np.ceil(hi-.5))+.5
        borders=[]
        for i in (a,b):
            shift=96 if i in finish.BROOK_BANK else 0
            for course in inlays.COURSES.get(keys[i],()):
                for edge in course:
                    borders.extend((edge-shift-.125,edge-shift+.125))
        z=np.unique(np.r_[z,borders])
        z=z[(z>lo)&(z<hi)]
        points=p+((z-p[2])/(q[2]-p[2]))[:,None]*(q-p)
        left=green(a,p,q,points)
        right=green(b,p,q,points)
        checked+=1
        pair=tuple(sorted((int(a),int(b))))
        if left.any()!=right.any():
            require(pair in stops,f'Unexpected end of painted stripe at {pair}')
            seen.add(pair)
        elif left.any():
            require(np.array_equal(left,right),f'Stripe height changes at {pair}')
            rollout.discard(pair)
            wrapped+=1
    require(not rollout,f'Unverified rollout corners {rollout}')
    require(seen==stops and wrapped>=316,'Missing painted turns or stripe ends')
    require(grooves==552,'Missing or misplaced painted panel joints')
    stats.append(f'{mode} {checked} corners, {wrapped} matching turns, {grooves} bevels, {len(seen)} intended ends')

def daylight(s,new,keys,stats):
    """Check the compiled images at their actual BSP positions on each team."""
    from passages import atria,inlays,joints
    require(all(keys[i]=='band' for i in finish.approach(s)),'Truss patch at the mid sign')
    last=new.zip.read('materials/greenline/gl_band.vtf')
    ceramic=np.frombuffer(last,'u1')[-1024*2048*3:].reshape(2048,1024,3)[1408:1680]
    for k,bands in inlays.COURSES.items():
        raw=new.zip.read('materials/greenline/gp_'+k+'.vtf')
        image=np.frombuffer(raw,'u1')[-1024*2048*3:].reshape(2048,1024,3)
        z=1024-(np.arange(2048)+.5)/4
        marked=np.zeros(len(image),bool)
        for bottom,top in bands:
            inside=(z>bottom)&(z<top)
            marked|=inside
            trim=(len(ceramic)-inside.sum())//2
            # Include the bright joint and both vertical recesses in this comparison.
            require(trim>=0 and np.array_equal(image[inside],ceramic[trim:len(ceramic)-trim]),
                    f'Interrupted panel joints or paint in {k} stripe')
            for line in range(512,1025,128):
                if bottom-42<=line<=top+42 and (line<=bottom-4 or line>=top+4):
                    row=(1024-line)*4
                    strip=image[np.arange(row-12,row+13)%2048]
                    gradient=np.linspace(*strip[[0,-1]].astype(float),len(strip))
                    require(np.abs(strip-gradient).max()<=1.,f'Double score next to {k} stripe')
        outside=image[~marked].astype(int)
        require((outside[:,:,1]-outside[:,:,2]).max()<=65,f'Excess paint outside {k} stripe')
    stats.append(f'{len(inlays.COURSES)} corridor finishes have Last’s recessed panel joints')
    require(inlays.RIBBONS['wing']==(776,840) and inlays.RIBBONS['loft']==(772,836),
            'IT band does not meet the two glass sills')

    sampler=joints.Sample(s,new,53)
    stripe_corners(s,keys,sampler,stats,'HDR')
    panes=atria.panes()
    require(set(panes)=={7485,7486,8778,8779,7473,8710,5958,9857,7285,9403},
            'Missing interior or courtyard pane')
    require(len(atria.openings())==32,'Unexpected number of indoor light paths')
    # The forward spawns at mid use the continuous wall texture again.
    # An alpha cut or a surviving shared frame would still show at eye height.
    require(not any('pv_supply' in k or 'pv_stock' in k for k in new.zip.namelist()),
            'Retired stockroom assets packed')
    _,names,_,count,records=new.parse_props()
    for j in range(count):
        rec=check.PROP.unpack_from(records,j*check.PROP.size)
        if names[rec[6]].endswith(('/pv_glass.mdl','/pv_sash.mdl')):
            require(abs(rec[0])!=1212. or abs(rec[1])!=388.,'Stockroom frame at mid spawn')
    for i,side in ((8506,1),(8341,-1)):
        require(keys[i]=='store',f'Mid spawn panel finish on {i}')
        y,z=np.meshgrid(np.arange(-444.,-332.)+.5,np.arange(616.,720.)+.5)
        points=np.column_stack((np.full(y.size,1216.),y.ravel(),z.ravel()))*[side,side,1]
        tex=sampler.texture(i)
        if tex.shape[2]==4:
            uv=sampler.vectors[i,:2]
            u,v=np.floor(points@uv[:,:3].T+uv[:,3]).astype(int).T
            require((tex[v%tex.shape[0],u%tex.shape[1],3]==255).all(),f'Hidden alpha cut at {i}')
        rgb=sampler.at(i,points)
        green=rgb[:,1]-rgb[:,2]>45
        require(green[(z.ravel()>618)&(z.ravel()<674)].all() and
                not green[z.ravel()>679].any(),f'Interrupted stripe on {i}')
    stats.append('Both mid spawn walls solid, stripe continuous across the former windows')
    for i,sign in ((7285,1),(9403,-1)):
        target=np.sort(np.array([[1664,1320,508],[1664,1560,602]])*[sign,sign,1],axis=0)
        require(np.array_equal(panes[i],target),f'Low garden frame alignment on {i}')
    require(all(keys[i]=='store' for i in finish.BROOK_BANK),'Missing band opposite the pine garden')
    for i,(lo,hi) in panes.items():
        mat=str(new.mats[i])
        vmt=new.zip.read('materials/'+mat+'.vmt').lower()
        require(b'"$alphatest" "1"' in vmt,'Glazing blocked on '+str(i))
        tex=sampler.texture(i)
        require(tex.shape[2]==4,'Opaque daylight atlas')
        # Map all four edges of the cut into the physical wall. Adjacent
        # panels share one atlas, so inspect only the actual face rectangle.
        uv=sampler.vectors[i,:2]
        def rectangle(a,b):
            points=np.stack((a,b))@uv[:,:3].T+uv[:,3]
            return np.rint(np.sort(points,axis=0)).astype(int)
        (u,v),(x,y)=rectangle(s.lo[i],s.hi[i])
        (left,top),(right,bottom)=rectangle(np.maximum(lo,s.lo[i]),np.minimum(hi,s.hi[i]))
        require(u<=left<right<=x and v<=top<bottom<=y,f'Clipped opening on {i}')
        alpha=tex[v:y,u:x,3]
        expected=np.full(alpha.shape,255,'u1')
        expected[top-v:bottom-v,left-u:right-u]=0
        require(np.array_equal(alpha,expected),f'Incorrect glazing alpha on {i}')
    for folder in (*finish.WINDOWS,'passglass','spawnlight'):
        require(all(new.mats[i]=='greenline/gl_void' for i in finish.manifest(folder,'hide')),
                f'Original panels behind {folder} still visible')
    omitted={tuple(p) for p in finish.manifest('passcanopy','omit')}
    require(not any(tuple(p) in omitted for _,p,*_ in finish.manifest('passlights','props')),
            'Fixture crosses a new skylight')
    require(not any((*p[:2],p[2]+4.25) in omitted for p,*_ in finish.manifest('passlights','emit')),
            'Stale light emitter at skylight')
    stats.append(f'{len(atria.openings())} light paths, both IT bands, all glazing masks and truss fillers checked')
    del sampler
    stripe_corners(s,keys,joints.Sample(s,new,8),stats,'LDR')
    for channel in (53,8):
        pairs=joints.inspect(s,keys,new,channel)
        require(len(pairs)>1100 and pairs[0][0]<3.,f'Surface colour break on {channel}: {pairs[:3]}')
        # A local step near the end of a shared edge can escape the median.
        _,tail,a,b,_=max(pairs,key=lambda p:p[1])
        require(tail<6.,f'Local colour step between {a} and {b} on {channel}: {tail:.2f}/255')
        stats.append(f'{len(pairs)} lit joins on channel {channel}, worst median colour jump '
                     f'{pairs[0][0]:.2f}/255, worst 95th percentile {tail:.2f}/255')

def desk_clearance(s,new,stats):
    """Test compiled case vertices against the actual partitions on both teams."""
    from scipy.spatial.transform import Rotation
    from passages.inlays import RIBBONS
    _,names,_,_,records=new.parse_props()
    gaps=[]
    sides=set()
    for row in check.PROP.iter_unpack(records):
        key=Path(names[row[6]]).stem
        if key not in ('pc_instrument_0','pc_instrument_2','pcv_gallery'):continue
        model='models/greenline/'+key
        charts=freight.charts(new.zip.read(model+'.mdl'),new.zip.read(model+'.vvd'))
        pts=np.concatenate([verts[:3].T for _,verts in charts])
        x,y,z=Rotation.from_euler('ZYX',[row[4],row[3],row[5]],degrees=True).apply(pts).T
        x,y,z=x+row[0],y+row[1],z+row[2]
        red=row[0]>0
        if key=='pcv_gallery':
            lo,hi=RIBBONS['wing' if red else 'loft']
            require(abs(z.min()-lo)<.1 and abs(z.max()-hi)<.1,
                    f'IT diffuser exposes lower stripe at {row[:3]}')
            require(row[14:17]==row[:3],'Lighting origin missing from mounted run')
            sides.add(red)
            continue
        # At Last the template desk sits partly within a 16-unit partition.
        # Check its far face, then the backwalls of the spawn and IT consoles.
        if abs(row[0])>4000:face=5892 if red else 10835
        elif abs(row[0])>2000:face=7340 if red else 9562
        else:face=7550 if red else 8765
        wall=s.xyz[face]
        require(np.ptp(wall[:,0])<.001 and wall[:,1].min()<=y.min()<=y.max()<=wall[:,1].max(),
                f'Unexpected wall behind {key} at {row[:3]}')
        dist=(x-wall[0,0])*np.sign(row[0]-wall[0,0])
        require(dist.min()>=1.,f'{key} too close to wall {face} at {row[:3]}')
        gaps.append(dist.min())
    require(len(gaps)==14 and len(sides)==2,'Missing wall desks or IT gallery')
    stats.append(f'Both IT fixtures match the band. All 14 desks clear the wall by at least {min(gaps):.2f} units')


def readouts(new):
    """Check each unscaled pane, including all four observation desk crops."""
    def image(name,w,h):
        stem=('materials/greenline/' if name=='gp_telemetry' else 'materials/models/greenline/')+name
        vmt=new.zip.read(stem+'.vmt').lower()
        require(stem[10:].encode() in vmt and b'$selfillum' not in vmt and b'$additive' not in vmt,
                f'Incorrect glass or unexpected glow on {name}')
        match=re.search(rb'"\$color2"\s*"\[([^\]]+)\]"',vmt)
        expected=1.035 if name in ('gp_telemetry','psd_route') else 1.
        require(match and list(map(float,match[1].split()))==[expected]*3,
                f'Wrong display brightness or colour cast on {name}')
        raw=new.zip.read(stem+'.vtf')
        require(struct.unpack_from('<HH',raw,16)==(w,h) and struct.unpack_from('<I',raw,52)[0]==2
                and raw[56]==max(w,h).bit_length(),f'Missing levels or incorrect screen on {name}')
        return np.frombuffer(raw,'u1')[-w*h*3:].reshape(h,w,3).astype('i2')

    for name,w,h in [('pc_scope_2',1024,512),('psx_standby',512,128),('pc_scope_0',1024,512),
                     ('psd_meter',1024,512),('sp_telemetry',1024,1024),('pc_level',256,256),
                     ('pc_water',512,256),('pc_chart',512,256),
                     ('psd_route',2048,1024),('gp_telemetry',2048,1024)]:
        art=image(name,w,h)
        strips=np.split(art,4 if name=='sp_telemetry' else 1)
        for k,panel in enumerate(strips):
            r,g,b=panel.transpose(2,0,1)
            level=panel.mean(2)
            lo,mid,hi=np.percentile(level,[3,50,97])
            normal=110<mid<165 if name=='pc_level' else 180<mid<226
            require(normal and 80<hi-lo<145 and level.std()>23 and level.min()>46,
                    f'Blank, noisy, clipped or dim readout on {name} row {k}')
            # The glass is warm white even on its brightest edge. Neutral
            # display gain lets the surrounding wall provide the cool shade.
            paper=(g-b<25)&(level>152)
            lime=(g>b+35)&(g>r+15)
            require((b<=r).all() and (b<=g).all() and .26<paper.mean()<.85,
                    f'Glass colour drift on {name} row {k}')
            require(.15<lime.mean()<(.55 if name=='pc_level' else .48),
                    f'Missing or excessive green on {name} row {k}')
            if name=='sp_telemetry':
                for earlier in strips[:k]:
                    require(np.abs(panel-earlier).mean()>12.,'Duplicated observation desk')
            if name=='psd_route':
                require(.16<lime.mean()<.23 and lime[260:348,1310:1480].mean()>.94
                        and paper[330:455,168:266].mean()>.93,
                        'Missing or reversed world chart in spawn')
            if name=='gp_telemetry':
                # Both ends of the green course meet the wall at z672. Check the
                # main spray against the softer and more open right-hand pane.
                edges=[8,15,28,w-29,w-16,w-9]
                rims=(g-b>55)[:,edges]
                ridge=714.-(np.argmax(rims,axis=0)+.5)*102./h
                require(np.max(np.abs(ridge-672.))<.5 and .34<lime.mean()<.45
                        and lime[100:510,:512].mean()>lime[100:510,-512:].mean()+.035,
                        'IT bamboo or green band is out of register')
                lo_y,hi_y=[round((714.-z)*h/102.) for z in (643.,637.)]
                patch=level[lo_y:hi_y,edges]
                groove=714.-(lo_y+np.argmax(patch,axis=0)+.5)*102./h
                require(np.max(np.abs(groove-640.))<.25 and
                        np.min(patch.max(axis=0)-np.median(patch,axis=0))>30.,
                        'IT highlight misses the groove at the edge of the glass')
            if name=='pc_chart':
                # Count the load profile above the sill, away from the bamboo.
                bars=level[[75,102,136,157],238:478]<151
                counts=np.sum(bars[:,1:] & ~bars[:,:-1],axis=1)
                require(counts.tolist()==[1,3,6,7] and lime[20:175,:220].mean()>.07
                        and lime[-24:,:].mean()>.78,
                        'Missing bamboo glass, green sill or electrical load profile')


def panel_geometry(new):
    for model,material,aspect in [
            ('psx_monitor','psx_standby',4.),('psx_uniform','psx_standby',4.),
            ('psd_meter','psd_meter',32.04/16.04),('psd_route','psd_route',247.44/155.22),
            ('pc_service_glass','pc_chart',31.92/15.42),('pc_cabinet','pc_chart',31.92/15.42),
            ('pc_cabinet_return','pc_chart',31.92/15.42),('pc_separator','pc_water',23.21/13.38),
            ('pc_separator','pc_level',1.)]:
        stem='models/greenline/'+model
        charts=dict(freight.charts(new.zip.read(stem+'.mdl'),new.zip.read(stem+'.vvd')))
        require('sp_telemetry' not in charts and material in charts,f'Original screen still on {model}')
        x,y,z,u,v=charts[material]
        require(np.ptp(u)>.97 and np.ptp(v)>.97 and np.isclose(u.min()+u.max(),1.,atol=.0002)
                and np.isclose(v.min()+v.max(),1.,atol=.0002),f'Clipped glass on {model}')
        # On the sloped chair screen part of the height lies along Y.
        if model=='psx_uniform':
            center=.5*np.array([x.min()+x.max(),y.min()+y.max(),z.min()+z.max()])
            require(np.max(abs(center-[31.04,0.,70.94]))<.01,
                    'Status display misses the middle of the six locker doors')
        width=np.hypot(np.ptp(x),np.ptp(y))
        height=np.ptp(z)
        if material=='psd_meter':width,height=np.ptp(x),np.hypot(np.ptp(y),height)
        require(abs(width/height-aspect)<.002,f'Stretched {material} on {model}')


def panels(s,new,stats):
    for i in (4451,4658):
        a=new.tinfo[new.faces[i]['tx'],:8].reshape(2,4)
        uv=s.xyz[i]@a[:,:3].T+a[:,3]
        expected=np.column_stack(((s.side[i]*s.xyz[i][:,1]-216.)*(2048./208.),
                                  (714.-s.xyz[i][:,2])*(1024./102.)))
        require(np.max(np.abs(uv-expected))<.003 and
                np.max(np.abs(np.ptp(uv,axis=0)-[2048.,1024.]))<.003,
                'Cropped or displaced IT bamboo at the stripe')
        require(new.mats[i]=='greenline/gp_telemetry' and a[0,1]*s.side[i]>0 and a[1,2]<0,
                'Misoriented or obsolete IT display')
    for style in (0,2):
        mesh=f'models/greenline/pc_instrument_{style}'
        material=f'pc_scope_{style}'
        charts=dict(freight.charts(new.zip.read(mesh+'.mdl'),new.zip.read(mesh+'.vvd')))
        require('sp_telemetry' not in charts and material in charts,'Wrong instrument glass')
        x,y,z,u,v=charts[material]
        width=np.linalg.norm(np.ptp(np.stack((x,y),axis=1)[v==0],axis=0))
        height=np.linalg.norm(np.ptp(np.stack((x,y,z),axis=1)[u==0],axis=0))
        require(np.isclose(width/height,2.,atol=.0002),f'Stretched display on {style}')
    panel_geometry(new)
    desk_clearance(s,new,stats)
    readouts(new)
    _,names,_,_,records=new.parse_props()
    counts=Counter(Path(names[row[6]]).stem for row in check.PROP.iter_unpack(records))
    for i in (731,733,968,984,992,1052,1159,1161,1186,1207,1212,1215):
        prop=check.PROP.unpack_from(records,i*check.PROP.size)
        require(names[prop[6]]=='models/greenline/pc_service_glass.mdl',
                f'Expected Bamboo Glass cabinet at {i}')
    require(not counts['sp_service_display'] and not counts['pc_service_idle'] and not any('pc_service_idle.' in file for file in new.zip.namelist()),
            'Obsolete cabinet dial still present')
    for label,local_y in [('pc_cabinet',0.),('pc_cabinet_return',48.)]:
        stem='models/greenline/'+label
        m=dict(freight.charts(new.zip.read(stem+'.mdl'),new.zip.read(stem+'.vvd')))
        panel=m['pc_chart']
        require(np.allclose(panel[:3].mean(axis=1),[4.96,local_y,80.5],atol=.01),
                f'Pump display on the wrong door of {label}')
        rows=[row for row in check.PROP.iter_unpack(records) if names[row[6]]==stem+'.mdl']
        require(len(rows)==1 and abs(rows[0][1]-local_y-(-1880. if local_y else -1952.))<.01,
                f'BLU pump chart misaligned on {label}')
    desks={'pc_instrument_2':8,'pc_instrument_0':6,'psx_monitor':2,'psx_uniform':2}
    for model,count in {**desks,'pc_service_glass':12,'psd_meter':2,'psd_route':2,'pc_separator':2}.items():
        require(counts[model]==count,f'Unexpected number of {model} in final BSP')
    from passcove.layout import RUNS
    require(all(counts['pcv_'+name]==2 for name,*_ in RUNS),'Missing upper wall lighting')
    watch=sum(count for name,count in counts.items() if name.startswith('sp_workstation_'))
    require(watch==12,'Unexpected observation station count')
    stats.append(f'{sum(desks.values())} desk and locker screens, {watch} observation desks, 14 cabinet graphs, 4 boiler readouts and 4 wall displays')
    mitres=sum(run.corners() for run in RUNS)
    require(mitres>=40,'Missing illuminated wall returns')
    stats.append(f'{len(RUNS)*2} upper glass runs with {mitres*2} lit corners')

def verify(path):
    orig=VMap(build.REF)
    base=VMap(build.PREVIOUS)
    new=VMap(path)
    require(hashlib.sha256(orig.raw).hexdigest()==build.STOCK,'Wrong Process revision')
    require(new.raw[:8]==orig.raw[:8] and new.raw[1032:1036]==orig.raw[1032:1036],'Header mismatch')
    require([a[2] for a in new.info]==[a[2] for a in orig.info],'Table versions')
    check.chunks(new)
    for k in range(64):
        if k not in check.RENDER_LUMPS:
            require(new.lumps[k]==orig.lumps[k],f'Original gameplay table {k} changed')
        if k not in {0,2,6,7,8,30,31,35,40,43,44,45,53,55,56,58}:
            require(new.lumps[k]==base.lumps[k],f'Unexpected edit of mid table {k}')
        if k in (8,53):
            require(new.lumps[k].startswith(base.lumps[k]),'Earlier lightmaps changed')
    require(new.lumps[7]==new.lumps[58],'LDR and HDR face disagreement')
    s=Atlas(orig)
    routes=finish.survey(s)
    keys=finish.select(s,routes)
    require(set(np.flatnonzero(new.faces!=base.faces))==keys.keys(),'Painted area differs from survey')
    require({i for i in keys if base.faces[i]!=orig.faces[i]}==finish.refinished(s),
            'Unplanned refinishing outside the truss, supply rooms, upper turns and lobby jambs')
    require([(a,b) for a,b,_ in base.gl]==[(a,b) for a,b,_ in new.gl],'Game section order changed')
    stats=[];notes=[]
    require(sum(name=='dprp' for name,_,_ in new.gl)==1,'Missing detail sprite table')
    for (name,version,source),(_,_,payload) in zip(base.gl,new.gl):
        if name=='dprp':
            require(version==4,'Unexpected detail sprite version')
            removed=foliage.verify_details(source,payload)
            stats.append(f'Removed {removed} grass sprites in the two enclosed lobby courts')
        elif name!='sprp':
            require(source==payload,f'Unexpected game section {name}')
    entities(base,new,stats)
    painted=(new.mats!='greenline/gl_void')&(new.faces!=base.faces)
    check.check_corner_normals(base,new,stats,painted=painted)
    check.material_table(base,new,stats,extra_overlays=overlays(base,new,keys))
    check.lighting(base,new,stats,notes.append,ambient_area=lambda p:probes.in_rooms(s,keys,p))
    for channel in (55,56):
        before,xyz=probes.samples(base,channel)
        after,positions=probes.samples(new,channel)
        require(np.array_equal(positions,xyz),'Moved ambient probes')
        selected=probes.in_rooms(s,keys,xyz)
        require(np.array_equal(np.any(before!=after,axis=1),selected),'Unexpected ambient light changes')
        intensity=decode(after[selected,:24].copy().reshape(-1,4))
        require(.19<intensity.mean()<.34 and np.isfinite(intensity).all(),'Ambient light level')
        # A previous pass also touched a narrow strip at the sewer and
        # flank entrances. A second application of its fill is visible on
        # player models even though the world lighting stays continuous.
        original,_=probes.samples(orig,channel)
        fill=intensity-.9*decode(original[selected,:24].copy().reshape(-1,4))
        require(fill.min()>.05 and fill.max()<.27,'Overlapping or missing corridor fill')
        stats.append(f'{selected.sum()} corridor samples on channel {channel}, mean {intensity.mean():.3f}')
    materials(s,base,new,keys,stats)
    boundaries(s,base,new,keys,stats)
    from passglass.verify import courtyard
    courtyard(new,stats)
    daylight(s,new,keys,stats)
    panels(s,new,stats)
    freight.check(new.zip,stats)
    repl=build.replacements()
    _,_,_,before,raw=base.parse_props()
    _,names,_,after,records=new.parse_props()
    changed={i for i in range(before) if raw[72*i:72*i+72]!=records[72*i:72*i+72]}
    require(set(repl)==changed,'Unplanned static prop edit')
    for i,name in repl.items():
        a,b=[check.PROP.unpack_from(block,i*72) for block in (raw,records)]
        require(a[:6]==b[:6] and a[7:10]==b[7:10] and a[9]==0,f'Prop {i} moved or became solid')
        stem='sp_blank' if name=='hide' else name
        require(names[b[6]]==f'models/greenline/{stem}.mdl',f'Swap {i} not installed')
    expected=sum(2*len(finish.manifest(folder,'props'))+len(finish.manifest(folder,'unique'))
                 for folder in finish.PACKS)
    require(after-before==expected,'Unexpected number of props')
    for i in range(before,after):
        p=check.PROP.unpack_from(records,i*72)
        x,y,z=p[:3]
        if x<0:x,y=-x,-y
        inside=(x<3600 and abs(y)<2850 or 4210<x<5080 and 610<y<1940 or
                2040<x<2440 and 2680<y<3160)
        require(p[9]==0 and 375<=z<=1500 and inside,
                f'Out of bounds or solid {i}')
    def approved(p):
        return max(abs(p[0]),abs(p[1]))<5200 or (p[1]>4000 and p[2]>2568)
    models,retired=check.props(orig,new,stats,notes.append,allowed=approved)
    observation=inlays.workstation_atlas()
    for entry in base.zip.infolist():
        k=entry.filename
        vhv=re.fullmatch(r'sp_(?:hdr_)?(\d+)\.vhv',k,re.I)
        if vhv and int(vhv[1]) in changed:
            require(k not in new.zip.NameToInfo,'Stale vertex lighting')
            continue
        if k in observation:
            require(new.zip.read(k)==observation[k],'Stale observation desk readouts')
            continue
        out=new.zip.getinfo(k)
        require((entry.file_size,entry.CRC)==(out.file_size,out.CRC),f'Earlier asset {k} changed')
    for name,file in build.files():
        require(new.zip.read(name)==file.read_bytes(),f'Outdated passage asset {name}')
    sky={k for k in base.zip.namelist() if k.startswith('materials/skybox/')}
    require(set(replay.LAMPS)<={'materials/sprites/glow_test02.vmt','materials/sprites/light_glow03.vmt'},
            'Unexpected sprite replacement')
    for k,data in replay.assets().items():
        require(new.zip.read(k)==data,'Replay lamp material changed')
    check_assets(orig,new,models,retired,[],stats,notes.append,sky_files=sky,lamp_files=replay.LAMPS)
    for line in stats:print(line)
    for warning in notes:print('REVIEW:',warning)
    print(f'{len(keys)} corridor faces, {len(changed)} prop replacements, {after-before} additions. '
          'Both approaches, supply rooms, boiler bays and rollout turns checked. Stock physics, entity logic and visibility intact.')
    require(not notes,'Unresolved review notes')
    print(f'PASS. SHA-256 {hashlib.sha256(new.raw).hexdigest()}')

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('bsp',type=Path,nargs='?',default=build.CURRENT)
    verify(args.parse_args().bsp)
