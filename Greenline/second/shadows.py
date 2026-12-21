"""Shared chart space for high-frequency sunlight on the second yards.

All spatial sampling is in world coordinates. Chart edges across splits in a
wall use the same texture phase and the same rays. Player collision, render
geometry, displacement vertices and visibility are never changed here.
"""
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import hashlib
import numpy as np
import textiles
from mid import daylight as mid,detail
from validation.edges import shared_segments
from secondground import ground
from second import daylight,solar

CACHE=daylight.CACHE/'fine'
PAD=16
TEAM={-1:'sy_south',1:'sy_north'}


@dataclass
class Chart:
    faces:tuple
    material:str
    uv:np.ndarray
    low:np.ndarray
    size:np.ndarray
    normal:np.ndarray
    distance:float
    scale:float
    name:str=''
    left:int=0
    top:int=0

    def project(self,uv):
        a=uv*self.scale
        a[:,3]+=[self.left,self.top]-self.low
        return a


def charts(s,keys,tx,records,sun):
    normals=s.v.norm
    uv={}
    extent={}
    for i,offset,size in records:
        if s.v.faces[i]['disp']!=-1:continue
        n=normals[i]
        if n@mid.SUN<.002:continue
        k=keys[i]
        lighting=sun[offset:offset+size]
        extent[i]=lighting.min(),lighting.max()
        a=tx.axes(s,i,k).astype('f')
        a[:,3]-=a[:,:3]@s.pivot[i]
        uv[i]=a
    parent={i:i for i in uv}
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return int(i)
    a,b,p,q=shared_segments(np.array(list(parent)),s.xyz)
    for i,j in zip(a,b):
        if keys[i]!=keys[j] or normals[i]@normals[j]<.999999:continue
        if abs((s.xyz[i][0]-s.xyz[j][0])@normals[i])>.035:continue
        if not np.allclose(uv[i],uv[j],atol=.00002,rtol=0):continue
        m,k=find(i),find(j)
        parent[max(m,k)]=min(m,k)
    runs=defaultdict(list)
    for i in parent:runs[find(i)].append(i)
    for i,faces in runs.items():
        k=keys[i]
        darkest=min(extent[j][0] for j in faces)
        brightest=max(extent[j][1] for j in faces)
        coords=np.concatenate([s.xyz[j] for j in faces])
        normal=normals[i].copy()
        near=coords[:,2].min()<1040 and abs(coords[:,1]).min()<3220
        foreground=near and k in ('sg_track','sg_tread','mg_stone','sg_apron','sq_pad','sg_edge')
        if not foreground and (darkest>=.998 or brightest<=.002):continue
        dist=float(np.mean(coords@normal))
        # F12 contains a handful of displaced vertices up to 0.25 units
        # on two landings at height 576. The ray origin sits 0.42 above.
        assert np.max(abs(coords@normal-dist))<.26
        z=coords[:,2].min()
        # Keep exposed roof plates in the same chart as their chamfers.
        # Per-brush interpolation leaves a dark seam across upper landings
        # and a stair-step where a narrow parapet shadows the next panel.
        remote=(abs(coords[:,0]).min()>2660 or abs(coords[:,1]).min()>2940
                or abs(coords[:,0]).max()<580 or z>=930)
        thin=sum(s.v.faces[j]['area'] for j in faces)<.15*np.prod(np.ptp(
            coords@uv[i][:,:3].T,axis=0)/tx.meta[k][3])
        density=2 if near and not remote else 1
        if k in ('floor','mg_meadow','hatch') or (thin and k in ('sg_edge','trim')):density=1
        if k.startswith(('sq_pad','sq_front','sq_service','sq_panel')):density=4
        scale=min(1.,density/tx.meta[k][3])
        while True:
            plane=uv[i]*scale
            xy=coords@plane[:,:3].T+plane[:,3]
            low=(np.floor(xy.min(0)/4.)*4.-PAD).astype(int)
            high=(np.ceil(xy.max(0)/4.)*4.+PAD).astype(int)
            if np.max(high-low)<=4096:break
            scale*=.5
        yield Chart(tuple(faces),k,plane,low,high-low,normal,dist,scale)


def layout(s,keys,tx,records,sun):
    groups=defaultdict(list)
    for chart in charts(s,keys,tx,records,sun):
        k=chart.material
        kind={'sg_track':'stone','sg_tread':'stone','mg_stone':'stone','sg_apron':'stone',
              'stairface':'stone','floor':'tile','mg_meadow':'grass','trim':'edge',
              'white':'edge','sg_edge':'edge','hatch':'matte','ceiling':'matte'}.get(k,'metal')
        if k.startswith('sq_'):kind='ceramic'
        if k=='trim':kind='trim'
        if k=='canopy':kind='awning'
        if k=='shutter':kind='shutter'
        groups[kind].append(chart)
    pages=[]
    for group,items in groups.items():
        items.sort(key=lambda t:(-t.size[1],-t.size[0],t.faces[0]))
        number=0
        while items:
            width=4096 if (max(t.size[0] for t in items)>2048 or
                           sum(np.prod(t.size) for t in items)>6800000) else 2048
            height=np.zeros(width,np.int32)
            candidates={0}
            name='sy_'+group+'_'+str(number)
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
                for i in t.faces:tx.charts[i]=t
            assert packed
            w=1<<(max(candidates)-1).bit_length()
            h=1<<(int(height.max())-1).bit_length()
            tx.meta[name]=('greenline/'+name,w,h,2.,2.)
            pages.append((name,w,h,packed,group))
            items=rest
            number+=1
    for i in ground.COURT:
        name=TEAM[int(np.sign(s.c[i,1]))]
        tx.lawns[i]=name
        tx.meta[name]=('greenline/'+name,4096,2048,2.,2.)
    total=sum(w*h for _,w,h,_,_ in pages)+2*4096*2048
    print(len(tx.charts),'flat receivers,',len(pages)+2,'texture pages,',
          round(total/1.e6,1),'Mpx',flush=True)
    return pages


def chart_points(panel):
    w,h=map(int,panel.size)
    u,v=panel.low
    uv=panel.uv
    inv=np.linalg.inv(np.vstack((uv[:,:3],panel.normal))).astype('f')
    first=inv@np.array([.5+u-uv[0,3],.5+v-uv[1,3],panel.distance],'f')
    return first+np.arange(w,dtype='f')[None,:,None]*inv[:,0]+np.arange(h,dtype='f')[:,None,None]*inv[:,1]


def terrain_points(s,i):
    target,p=ground.sample(s,i,mid.terrain(s,i))
    n=mid.normalized(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
    if np.mean(n[...,2])<0:n=-n
    n=mid.normalized(n+np.array([0.,0.,.08],'f'))
    assert n[...,2].min()>.70
    daylight.crossings(s,i,p,n)
    return target,p,n


def stamp_visibility(tri):
    h=hashlib.sha256(memoryview(tri).cast('B'))
    for src in (Path(mid.__file__),Path(detail.__file__),solar.SRC,
                Path(solar.__file__),solar.trace.SRC):
        h.update(src.read_bytes())
    return h


def visibility(scene,key,xyz,n):
    h=key.copy()
    for x in (xyz,n):
        h.update(repr(x.shape).encode())
        h.update(memoryview(np.ascontiguousarray(x)).cast('B'))
    file=CACHE/'rays'/(h.hexdigest()[:28]+'.npy')
    if file.exists():return np.load(file,allow_pickle=False)
    direct=detail.cast_fine(scene,None,xyz,n)
    file.parent.mkdir(parents=True,exist_ok=True)
    part=file.with_suffix('.partial.npy')
    np.save(part,direct,allow_pickle=False)
    part.replace(file)
    return direct


def source(tx,base,assets,k,scale=1.):
    path,w,h,*_=tx.meta[k]
    name='materials/'+path+'.vtf'
    data=assets[name].read_bytes() if name in assets else base.zip.read(name)
    assert data[52:56]==bytes([2,0,0,0])
    assert tuple(np.frombuffer(data,'<u2',2,16))==(w,h)
    pixels=np.frombuffer(data,'u1')[-w*h*3:].reshape(h,w,3)
    if scale==1:return pixels
    d=int(1./scale)
    return pixels.reshape(h//d,d,w//d,d,3).mean((1,3),dtype='f')


def extend(scale,gap):
    from scipy.ndimage import distance_transform_edt
    edge=distance_transform_edt(gap,return_distances=False,return_indices=True)
    scale[gap]=scale[edge[0][gap],edge[1][gap]]


def interpolate(rgb,uv,offset,size):
    from stitch import weights
    ids,blend=weights(uv,np.broadcast_to(size,uv.shape).astype(int),
                      np.full(len(uv),offset,int))
    values=np.einsum('ijk,ij->ik',rgb[ids],blend)
    return (np.clip(values[:,3:]/values[:,:3],.05,1.)**(1./2.2)).astype('f')


def chart_image(s,panel,src,scene,key,faces,rgb,offset,axes):
    from PIL import Image,ImageDraw
    w,h=map(int,panel.size)
    u,v=panel.low
    uv=panel.uv
    xyz=chart_points(panel)
    daylight.crossings(s,panel.faces[0],xyz)
    visible=visibility(scene,key,xyz,panel.normal)
    index=Image.new('I',(w,h),-1)
    draw=ImageDraw.Draw(index)
    for i in panel.faces:
        shape=s.xyz[i]@uv[:,:3].T+uv[:,3]-panel.low
        draw.polygon([tuple(pt) for pt in shape],fill=int(i))
    owner=np.asarray(index)
    gap=owner<0
    assert not gap.all()
    shade=np.ones((h,w,3),'f')
    # The two light grids cover the whole face and share the same offsets.
    # Their ratio retains colour bounce, including the opal service lights.
    for i in panel.faces:
        where=np.flatnonzero(owner==i)
        for start in range(0,len(where),81920):
            sel=where[start:start+81920]
            loc=xyz.reshape(-1,3)[sel]-s.pivot[i]
            a=axes[i]
            lm=loc@a[:,:3].T+a[:,3]-faces['lmin'][i]
            shade.reshape(-1,3)[sel]=interpolate(rgb,lm,offset[i],faces['lsize'][i])
    shade+=(1.-shade)*visible[...,None]
    extend(shade,gap)
    x=(np.arange(w)+u)%src.shape[1]
    y=(np.arange(h)+v)%src.shape[0]
    shade*=src[y[:,None],x[None,:]]
    return np.clip(np.rint(shade),0,255).astype('u1')


def terrain_image(s,ids,src,scene,key,faces,rgb,offset):
    occupied=np.zeros(src.shape[:2],bool)
    scale=np.ones(src.shape,'f')
    for i in ids:
        sl,p,n=terrain_points(s,i)
        assert not occupied[sl].any()
        occupied[sl]=True
        direct=visibility(scene,key,p,n)
        h,w=direct.shape
        # The yard source image runs opposite the stock displacement grids.
        # Locate the same barycentric position on the Source lightmap.
        finish=faces['lsize'][i]
        x=(1.-(np.arange(w)+.5)/w)*finish[0]
        y=(1.-(np.arange(h)+.5)/h)*finish[1]
        for j in range(0,h,64):
            rows=slice(j,j+64)
            uv=np.stack(np.meshgrid(x,y[rows]),-1).reshape(-1,2)
            ratio=interpolate(rgb,uv,offset[i],finish).reshape(-1,w,3)
            scale[sl][rows]=ratio+(1.-ratio)*direct[rows,:,None]
    assert occupied.sum()==5750784
    extend(scale,~occupied)
    return np.clip(np.rint(scale*src),0,255).astype('u1')


def paint(s,base,keys,tx,pages,tri,records,faces,colors,assets):
    offset={i:j for i,j,count in records}
    axes=np.frombuffer(tx.info,'<f').reshape(-1,18)[faces['tx'],8:16].astype(float).reshape(-1,2,4)
    output={}
    saved=textiles.MATROOT
    key=stamp_visibility(tri)
    stamp=key.copy()
    for path in (Path(__file__),Path(daylight.__file__),Path(textiles.__file__)):
        stamp.update(path.read_bytes())
    stamp.update(repr(pages).encode())
    stamp.update(colors.tobytes())
    stamp.update(axes.tobytes())
    # Match the subtle cubemap response of the adjacent non-atlased sheets.
    templates={'metal':'wall','edge':'white','stone':'mg_stone','grass':'mg_meadow',
               'tile':'floor','matte':'hatch','ceramic':'sq_pad','trim':'trim',
               'awning':'canopy','shutter':'shutter'}
    def albedo(k,scale=1.):
        if (k,scale) not in sources:sources[k,scale]=source(tx,base,assets,k,scale)
        return sources[k,scale]
    try:
        with solar.Scene(tri) as live:
            for name,w,h,panels,group in pages+[(q,4096,2048,[],'stone') for q in TEAM.values()]:
                sources={}
                page=stamp.copy()
                if not panels:
                    page.update(Path(ground.__file__).read_bytes())
                    page.update(Path(daylight.contacts.__file__).read_bytes())
                for k,scale in sorted({(t.material,t.scale) for t in panels} or {('sg_court',1.)}):
                    page.update(memoryview(albedo(k,scale)).cast('B'))
                textiles.MATROOT=CACHE/page.hexdigest()[:20]/'materials'
                mat='greenline/'+name
                dest=textiles.MATROOT/(mat+'.vtf')
                if not dest.exists():
                    print('Rendering',name,w,h,len(panels),'charts',flush=True)
                    if panels:
                        image=np.zeros((h,w,3),'u1')
                        for c in panels:
                            x,y=c.left,c.top
                            tw,th=c.size
                            image[y:y+th,x:x+tw]=chart_image(s,c,albedo(c.material,c.scale),
                                                              live,key,faces,colors,offset,axes)
                    else:
                        ids=[i for i in ground.COURT if tx.lawns[i]==name]
                        image=terrain_image(s,ids,albedo('sg_court'),live,key,faces,colors,offset)
                    tmp=textiles.vtf(mat+'_partial',image,clamp=True)
                    tmp.replace(dest)
                    del image
                old=tx.meta[templates[group]][0]
                vmt='materials/'+old+'.vmt'
                raw=assets[vmt].read_bytes() if vmt in assets else base.zip.read(vmt)
                desc=raw.replace(old.encode(),mat.encode())
                assert mat.encode() in desc
                dest.with_suffix('.vmt').write_bytes(desc)
                for ext in ('.vmt','.vtf'):
                    output['materials/'+mat+ext]=dest.with_suffix(ext)
    finally:
        textiles.MATROOT=saved
    return output
