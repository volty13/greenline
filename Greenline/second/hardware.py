"""Receive light on Greenline's static metalwork in Process.

The source objects use a one-dimensional colour ramp to describe the enamel,
metal and highlights. Retain the ramp along U and use its second dimension
for the amount of light reaching each point. Repeated parts share a bake only
when their illumination agrees. The collision objects are never edited.
"""
from pathlib import Path
import json
from dataclasses import dataclass
from collections import defaultdict
import hashlib
import struct
import numpy as np
from occlusion.fittings import u,place
from props import PROP

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'build/second/coats'
# These are the material ramps written by the original Greenline compilers.
# Exclude baked images, control screens, the insides of lights and glazing.
BANDS={'mc_enamel':0,'sp_ceramic':8,'sp_porcelain':16,'sp_pearl':17,
       'mp_pearl':18,'sp_vermilion':19,'fx_satin':20,'fx_porcelain':25}
STRIPS={'mc_enamel':8,'sp_ceramic':8,'fx_satin':5,'fx_porcelain':5}
SHADER='ph_lacquer'

def unpack(read,name):
    """Single-body, single-LOD models compiled for this map."""
    mdl,vvd,vtx=[read('models/greenline/'+name+suffix) for suffix in ('.mdl','.vvd','.dx90.vtx')]
    assert u(mdl,8)==u(vvd,8)==u(vtx,16) and u(vvd,12)==1 and u(vvd,48)==0
    assert u(mdl,232)==1 and u(vtx,28)==1
    verts=np.frombuffer(vvd,'<f4',12*u(vvd,16),u(vvd,56)).reshape(-1,12)[:,4:]
    body=u(mdl,236)
    part=body+u(mdl,body+12)
    mesh=part+u(mdl,part+76)
    body=u(vtx,32)
    model=body+u(vtx,body+4)
    lod=model+u(vtx,model+4)
    assert u(vtx,lod)==u(mdl,part+72)
    blocks=[]
    for j in range(u(vtx,lod)):
        block=mesh+116*j
        start=u(mdl,block+12)
        tex=u(mdl,208)+64*u(mdl,block)
        ptr=tex+u(mdl,tex)
        label=mdl[ptr:mdl.index(0,ptr)].decode('ascii')
        tx=lod+u(vtx,lod+4)+j*9
        for g in range(u(vtx,tx)):
            group=tx+u(vtx,tx+4)+25*g
            nv,vo,ni,io,ns,so=struct.unpack_from('<6I',vtx,group)
            remap=np.ndarray((nv,),dtype='<u2',buffer=vtx,offset=group+vo+4,strides=(9,))
            indices=np.frombuffer(vtx,'<u2',ni,group+io)
            for k in range(ns):
                h=group+so+k*27
                count,first=struct.unpack_from('<2I',vtx,h)
                assert vtx[h+18]==1 and count%3==0
                ix=remap[indices[first:first+count]].astype(np.int32)+start
                blocks.append((label,ix.reshape(-1,3)))
    return verts,blocks

def bisect(x,ids,limit):
    """Split long edges in local space, with shared new vertices on each edge."""
    for _ in range(22):
        p=x[ids,:3]
        d=p-np.roll(p,-1,axis=1)
        d=np.sum(d*d,axis=2)
        split=np.max(d,axis=1)>limit**2
        if not split.any():break
        row=np.argmax(d[split],axis=1)
        a,b,c=np.take_along_axis(ids[split],(row[:,None]+np.arange(3)[None,:])%3,axis=1).T
        edges,idx=np.unique(np.sort(np.stack((a,b),axis=1),axis=1),axis=0,return_inverse=True)
        mid=idx.ravel()+len(x)
        x=np.concatenate((x,x[edges].mean(1)))
        ids=np.concatenate([ids[~split],np.stack((a,mid,c),1),np.stack((mid,b,c),1)])
    return x,ids

@dataclass
class Panel:
    material:str
    vertices:np.ndarray
    indices:np.ndarray

def fittings(read,name,spacing=24.):
    """Preserve UVs and topology on every surface except opaque ramp paint."""
    # The long perimeter cables and antenna struts read at a much
    # greater distance than the vents and pipes at player height.
    if name in ('sy_perimeter','sy_mast'):spacing=64.
    if name.startswith('mp_screen'):spacing=40.
    verts,groups=unpack(read,name)
    panels=[]
    if not any(k in BANDS for k,_ in groups):return panels
    for mat,ids in groups:
        unique,refs=np.unique(ids,return_inverse=True)
        pts=verts[unique]
        cells=refs.reshape(-1,3)
        if mat in BANDS:
            if mat in STRIPS:
                # The last-point pipe couplings interpolate from porcelain
                # to silver over a narrow chamfer. Assign each full bevel
                # to silver, so interpolation never crosses a palette row.
                bands=np.floor(pts[cells,7]*STRIPS[mat]).astype(int)
                if mat=='fx_porcelain':
                    assert set(np.unique(bands))<={0,2}
                    indices=cells+len(pts)*(bands.max(1)[:,None]!=0)
                    unique,remap=np.unique(indices,return_inverse=True)
                    cells=remap.reshape(-1,3)
                    count=len(pts)
                    pts=pts[unique%count]
                    pts[:,7]=np.where(unique<count,.1,.5)
                else:
                    assert (np.ptp(bands,axis=1)==0).all(),(name,mat)
            pts,cells=bisect(pts,cells,spacing)
        panels.append(Panel(mat,pts,cells))
    return panels

def instances(gl):
    from source_map import VMap
    class PropTable:
        parse_props=VMap.parse_props
    src=PropTable()
    src.gl=gl
    _,dictionary,_,_,stream=src.parse_props()
    items=defaultdict(list)
    for i,rec in enumerate(PROP.iter_unpack(stream)):
        path=dictionary[rec[6]]
        if rec[9] or not path.startswith('models/greenline/') or not rec[8]:continue
        model=Path(path).stem
        # The six Mid cargo shells and their trim have per-side light atlases.
        if model=='sp_blank' or (model.startswith('mc_') and model[3:].isdigit()):continue
        items[model].append((i,rec))
    return items

def basis(angles):
    return place(np.eye(3,dtype='f'),np.zeros(3),angles)

def unit(n):
    return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),.0001)

def layout(read,gl):
    shapes={}
    origins=[]
    normals=[]
    batches={}
    sources=instances(gl)
    index=0
    for name,copies in sorted(sources.items()):
        panels=fittings(read,name)
        if not panels:continue
        shapes[name]=panels
        samples=np.concatenate([row.vertices[:,:6] for row in panels if row.material in BANDS])
        for pid,row in copies:
            b=basis(row[3:6])
            origins.append(samples[:,:3]@b+np.array(row[:3],'f'))
            normals.append(unit(samples[:,3:]@b))
            batches[pid]=(name,slice(index,index+len(samples)))
            index+=len(samples)
    return shapes,batches,np.concatenate(origins),np.concatenate(normals)

def geometry(s,base,read,gl,keys):
    from passages import light
    from second import daylight
    from mid import daylight as mid
    # Substitute the real metal surfaces for their coarse caster boxes. A
    # box protruding over its own pipe would put the entire pipe in shadow.
    doors={i:'shutter' for i in np.flatnonzero(s.typ=='func_door')}
    groups=[light.scene(s,base,keys|doors,omit=('passprops','spawnprops','spawnconsole',
                                        'spawnpipes','midprops'))]
    for folder in ('secondtrim','secondgrove','secondglass'):
        for file in ('casters.npy','extras.npy'):
            path=ROOT/folder/file
            if path.exists():groups.append(np.load(path,allow_pickle=False))
    for i in np.flatnonzero(s.v.faces['disp']>=0):
        if s.hi[i,2]>=380:groups.append(daylight.mesh(mid.terrain(s,i)))
    for name,rows in instances(gl).items():
        verts,groups_by_mat=unpack(read,name)
        # Leaves, glass, lit displays and wire mesh transmit light. Detailed
        # handrails and hardware are actual occluders at this scale.
        idx=[v for mat,v in groups_by_mat if mat in BANDS]
        if not idx:continue
        body=verts[np.concatenate(idx),:3]
        for pid,row in rows:groups.append(place(body,row[:3],row[3:6]))
    return np.ascontiguousarray(np.concatenate(groups),'f')

def trace_light(s,base,read,gl,keys,p,n):
    from passages import light,atria
    tri=geometry(s,base,read,gl,keys)
    # Use the same area emitters, sky patches and finite interior apertures
    # as the surrounding walls. A sealed display never admits infinite sky.
    with atria.Windows(tri,False) as windows:
        return light.measurements(atria.exterior(tri),p,n,False,windows)

def inputs(base,assets):
    return lambda name:assets[name].read_bytes() if name in assets else base.zip.read(name)

def levels(batches,p,n,sun,ao,taps,glass):
    from passages import light,cove
    from mid import daylight as mid
    from second import daylight
    from sun import roof
    sky,room,lamps=taps.T
    window,foliage,beam,warm=glass.T
    # Sky visibility alone cannot distinguish an overhang from a room.
    # Start with the area the prop belongs to, then let exterior light in
    # through actual openings on the approaches and in forward spawn.
    exterior=np.zeros(len(p),bool)
    for name,r in batches.values():
        exterior[r]=name.startswith(('mc_','mp_','sy_'))
    outside=np.where(exterior,1.,np.clip((np.sqrt(sky)-.24)*2.,0.,1.))
    up=n[:,2].clip(0,1)
    direct=sun*np.maximum(0.,n@mid.SUN)**.53
    x,y,z=p.T
    bowl=(abs(x)>2800)&(abs(x)<3840)&(abs(y)<2304)&(y*x>0)&(z>415)&(z<1220)
    # Last has its own symmetrical roof and projected cross rails. Sunlight
    # from there falls on upper rails, risers and the tops of the tanks.
    q=np.flatnonzero(bowl)
    top=roof(abs(x[q]),abs(y[q]),z[q])
    facing=(n[q,2]-.146*n[q,0]*np.sign(x[q])+.4*n[q,1]*np.sign(y[q])).clip(0,1)
    direct[q]=np.maximum(direct[q],top*facing**.64)
    direct=np.maximum(direct,beam).clip(0,1)
    # Light from actual lenses, the continuous coves, and the two small
    # shielded lamps under the upper control point. Leave room for glints
    # already in the paint ramp before adding the direct term.
    local=light.penumbra(p,n)+cove.spill(p,n)
    local+=daylight.lights(p,n).mean(1)
    hall=.535+.071*room+.165*(1.-np.exp(-1.72*window))
    hall+=.036*(1.-np.exp(-3.2*foliage))+.155*(1.-np.exp(-1.92*warm))
    hall+=.356*(1.-np.exp(-2.*lamps))
    hall[bowl]+=.061
    yard=.353+.062*np.minimum(sky,1.)+.019*up
    shade=hall+outside*(yard-hall)+np.minimum(.18,.67*local)
    # Multiply the ambient term only. Occluded sides still pick up bounce
    # and a directly illuminated face must stay distinct from the recess.
    shade-=(.182+.063*outside)*np.minimum(.97,ao)
    value=shade+(.91+.14*outside-shade)*direct**.79
    assert np.isfinite(value).all()
    return np.clip(value,.038,1.).astype('f')

def soften(shapes,batches,values):
    """Filter ray variation in small neighbourhoods, never across a wall."""
    from scipy.spatial import cKDTree
    out=values.copy()
    for model,parts in shapes.items():
        vertices=np.concatenate([a.vertices[:,:6] for a in parts if a.material in BANDS])
        pos=vertices[:,:3]
        normal=unit(vertices[:,3:])
        d,idx=cKDTree(pos).query(pos,k=12,distance_upper_bound=7.)
        idx=np.minimum(idx,len(pos)-1)
        w=np.exp(-(d/4.)**2)
        w*=np.clip((np.sum(normal[idx]*normal[:,None],axis=-1)-.37)*1.6,0.,1.)
        w=w/np.maximum(np.sum(w,axis=1,keepdims=True),.001)
        for name,r in batches.values():
            if name!=model:continue
            val=values[r]
            sample=val[idx]
            edge=np.maximum(.02,1.-np.abs(sample-val[:,None])/.23)
            weight=w*edge
            out[r]=(.25*val+(sample*weight).sum(1))/(.25+weight.sum(1))
    return out

def clusters(batches,values):
    """Combine reuse of identical hardware only within a small error budget."""
    groups=defaultdict(list)
    for pid,(name,r) in batches.items():
        sample=values[r]
        opts=groups[name]
        same=None
        best=.042
        for j,(members,ref) in enumerate(opts):
            delta=abs(sample-ref)
            rms=np.sqrt(np.mean(delta**2))
            if rms>=best or delta.max()>.25 or np.mean(delta>.122)>.014:continue
            best,same=rms,j
        if same is None:
            opts.append(([pid],sample.copy()))
        else:
            ids,mean=opts[same]
            ids.append(pid)
            mean+=(sample-mean)/len(ids)
    return [(name,ids,shade) for name,all_rows in groups.items() for ids,shade in all_rows]

def palette(read):
    # The brightest entries have headroom above paper white. Source's
    # $color2 is in linear space. Convert each original ramp once here.
    import textiles
    gain=1.42
    table=np.zeros((32,64,256,3),'f')
    values=np.clip((np.arange(64)-1.5)/60.,0,1)
    tint=textiles.color(values,[(0.,(.444,.507,.617)),(.34,(.690,.759,.869)),
            (.6,(.919,.937,.963)),(.8,(1.064,1.035,1.007)),(1.,(1.195,1.12,1.047))])
    for key,first in BANDS.items():
        path='materials/models/greenline/'+key
        raw=read(path+'.vtf')
        w,h=struct.unpack_from('<HH',raw,16)
        assert w==256 and u(raw,52)==2
        a=np.frombuffer(raw,'u1')[-w*h*3:].reshape(h,w,3)
        vmt=read(path+'.vmt').decode('ascii')
        mult=np.ones(3,'f')
        if '$color2' in vmt:
            mult=np.fromstring(vmt.split('$color2')[1].split('[')[1].split(']')[0],sep=' ')
        bands=STRIPS.get(key,1)
        for j in range(bands):
            line=a[int((j+.5)*h/bands)]
            if key=='sp_vermilion':line=a[0]
            table[first+j]=line[None,:,:]*(mult/gain)**(1/2.2)*tint[:,None,:]
    old=textiles.MATROOT
    try:
        textiles.MATROOT=CACHE/'tf/materials'
        name='models/greenline/'+SHADER
        textiles.vtf(name,np.rint(table.reshape(-1,256,3)),clamp=True,mip=False)
        textiles.write_vmt(name,'UnlitGeneric',{'$basetexture':name,'$model':1,'$nocull':1,
                          '$noshadow':1,'$color2':f'[{gain} {gain} {gain}]'})
    finally:
        textiles.MATROOT=old

SUFFIXES=('.mdl','.vvd','.dx90.vtx')

def files_for(key):
    return ['models/greenline/'+key+s for s in SUFFIXES]

def build_part(mesh,parts,shade,key):
    # The QC compiler turns Source vertices by +90 degrees, and strip
    # indices are clockwise. Undo both transforms before recompiling.
    m=mesh.Mesh(key)
    offset=0
    for part in parts:
        src=part.vertices
        label=part.material
        pos=src[:,[1,0,2]]*[1,-1,1]
        normal=unit(src[:,[4,3,5]]*[1,-1,1])
        uv=src[:,6:].copy()
        if label in BANDS:
            band=BANDS[label]
            if label in STRIPS:
                count=STRIPS[label]
                band=band+np.clip(np.floor(uv[:,1]*count),0,count-1)
            if label=='sp_vermilion':
                uv[:,0]+=np.clip(uv[:,1],0,1)**1.3*.38
            uv[:,0]=uv[:,0].clip(.002,.998)
            uv[:,1]=(band+(2.+60.*shade[offset:offset+len(src)])/64.)/32.
            offset+=len(src)
            label=SHADER
        label+='\n'
        rows=[mesh.vertex(a,b,c) for a,b,c in zip(pos,normal,uv)]
        m.pos.extend([pos.min(0),pos.max(0)])
        m.tri.extend(label+rows[i]+rows[k]+rows[j] for i,j,k in part.indices)
    assert offset==len(shade)
    m.finish()
    marker=mesh.SRC/(key+'.sha')
    digest=hashlib.sha256()
    for ext in ('.smd','.qc'):digest.update((mesh.SRC/(key+ext)).read_bytes())
    stamp=digest.hexdigest()
    outputs=[mesh.BASE/f for f in files_for(key)]
    if not (marker.is_file() and all(p.is_file() for p in outputs)
            and marker.read_text()==stamp):
        mesh.compile_one(key)
        marker.write_text(stamp,encoding='ascii')
    baked,mat=unpack(lambda k:(mesh.BASE/k).read_bytes(),key)
    lo,hi=np.min(m.pos,0),np.max(m.pos,0)
    expected=np.stack([[ -hi[1],lo[0],lo[2]],[-lo[1],hi[0],hi[2]]])
    actual=np.stack([baked[:,:3].min(0),baked[:,:3].max(0)])
    assert np.max(abs(actual-expected))<.035,(key,actual,expected)
    assert SHADER in dict(mat) and np.isfinite(baked).all()
    return len(baked),sum(len(idx) for _,idx in mat)

def compile_all(shapes,clusters):
    import os,shutil
    from concurrent.futures import ThreadPoolExecutor
    (CACHE/'tf').mkdir(parents=True,exist_ok=True)
    (CACHE/'stems').mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',CACHE/'tf/gameinfo.txt')
    # mesh is shared by the standalone asset builds. Leave its output
    # directories exactly as we found them when invoked inside yards.py.
    old=Path.cwd()
    try:
        os.chdir(CACHE)
        import mesh
    finally:
        os.chdir(old)
    before=mesh.BASE,mesh.SRC
    rows={}
    try:
        mesh.BASE,mesh.SRC=CACHE/'tf',CACHE/'stems'
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs=[]
            for name,ids,shade in clusters:
                key='ph_%04d'%ids[0]
                jobs.append((key,name,ids,pool.submit(build_part,mesh,shapes[name],shade,key)))
            for key,name,ids,job in jobs:
                nv,nt=job.result()
                rows[key]=dict(source=name,slots=ids,vertices=nv,triangles=nt)
                if len(rows)%50==0:print('Lighting',len(rows),'of',len(jobs),'models',flush=True)
    finally:
        mesh.BASE,mesh.SRC=before
    return rows

def extras(rows):
    paths=['materials/models/greenline/'+SHADER+suffix for suffix in ('.vmt','.vtf')]
    for key in rows:paths.extend(files_for(key))
    return {f:CACHE/'tf'/f for f in paths}

def attach(gl,rows):
    """Substitute only the model index, leaving transforms and leaves intact."""
    game=[]
    for tag,version,blob in gl:
        if tag!='sprp':
            game.append((tag,version,blob))
            continue
        count=u(blob,0)
        assert version==10 and count+len(rows)<1024
        stop=4+128*count
        table=bytearray(blob[:stop])
        payload=bytearray(blob[stop:])
        first=4+2*u(payload,0)
        num=u(payload,first)
        first+=4
        assert first+PROP.size*num==len(payload)
        struct.pack_into('<I',table,0,count+len(rows))
        changed=set()
        for index,(key,spec) in enumerate(rows.items(),count):
            assert key=='ph_%04d'%spec['slots'][0] and key.isascii()
            table.extend(struct.pack('128s',files_for(key)[0].encode('ascii')))
            for pid in spec['slots']:
                assert 0<=pid<num and pid not in changed
                changed.add(pid)
                at=first+pid*PROP.size
                record=PROP.unpack_from(payload,at)
                assert record[9]==0 and record[8]>0 and record[19]&64
                src=4+record[6]*128
                assert blob[src:src+128].split(b'\0')[0].decode('ascii')==files_for(spec['source'])[0]
                struct.pack_into('<H',payload,at+24,index)
        game.append((tag,version,bytes(table+payload)))
    return game

def bake(s,base,gl,keys,assets):
    read=inputs(base,assets)
    shapes,batches,p,n=layout(read,gl)
    sun,ao,taps,glass=trace_light(s,base,read,gl,keys,p,n)
    values=soften(shapes,batches,levels(batches,p,n,sun,ao,taps,glass))
    groups=clusters(batches,values)
    print(len(batches),'props,',len(values),'lighting samples,',len(groups),'shared finishes',flush=True)
    palette(read)
    rows=compile_all(shapes,groups)
    result=attach(gl,rows)
    manifest=CACHE/'manifest.json'
    manifest.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8')
    return result,extras(rows)
