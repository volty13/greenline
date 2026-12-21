"""Directional daylight on the ramps, awnings, and cut walls of Process mid."""
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import hashlib
import numpy as np
from scipy.ndimage import gaussian_filter
import textiles
from validation.edges import shared_segments
from midsurface.surfaces import _curved

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'build/mid/penumbra'

# Window jambs, shutter returns, hut faces, truss piers and undersides of
# railings where a thin caster intersects a large, low-resolution lightmap.
# Expand to whole coplanar runs so a cut through a long wall stays invisible.
RETURNS={
    8705,8706,8700,8701,8009,8010,1081,1628,2612,569,570,1906,8266,
    5762,5758,5769,8402,8571,8574,8575,8560,1856,8342,8255,8198,
    8188,8063,8944,8557,4529,8870,1115,9263,8321,4528,7804,1615,
    9255,2750,8211,8569,5770,8295,1111,9257,8212,1747,5622,8062,
    4790,8061,8631,7788,4527,8045,4526,7516,7991,8541,95,4801,
    8540,1109,7992,3360,9152,8576,8577,8578,8579,8580,8581,8582,
}
PAD=16

@dataclass
class Panel:
    faces:tuple
    material:str
    uv:np.ndarray
    low:np.ndarray
    size:np.ndarray
    normal:np.ndarray
    distance:float
    curved:bool=False
    name:str=''
    left:int=0
    top:int=0

    @property
    def shift(self):
        return np.array([self.left,self.top],dtype='f')-self.low

    def project(self,uv):
        a=uv*.5
        a[:,3]+=self.shift
        return a

    def restore(self,uv):
        a=uv.copy()
        a[:,3]-=self.shift
        return 2*a

def panels(s,keys,tx):
    # Find all the pieces which share an identical texture plane. Treat
    # T-junctions as shared edges, including at the exit ramp on either team.
    parent={i:i for i,k in keys.items() if s.model[i]==0 and
            k in ('mg_stone','canopy','stairface','wall','band')}
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return int(i)
    a,b,p,q=shared_segments(np.array(list(parent)),s.xyz)
    n=s.v.norm
    for i,j in zip(a,b):
        if keys[i]!=keys[j] or n[i]@n[j]<.999999:continue
        if not np.allclose(tx.axes(s,i,keys[i]),tx.axes(s,j,keys[j]),atol=.00002):continue
        r,t=find(i),find(j)
        parent[max(r,t)]=min(r,t)
    patches=defaultdict(list)
    for i in parent:
        patches[find(i)].append(i)
    seen=set()
    for i,faces in patches.items():
        k=keys[i]
        curved=k in ('wall','band') and _curved(s,i)
        # A coping, gutter or rail can cast well beyond its own facade.
        # Project the entire sun-facing wall across its brush divisions.
        # Keep the existing return charts on the shaded side of the court.
        if k in ('wall','band') and not curved and RETURNS.isdisjoint(faces):
            from mid.daylight import SUN
            if n[i]@SUN<=.002 or abs(n[i,2])>=.03:continue
        if k=='stairface' and n[i,1]<.01:continue
        assert not any(f in seen for f in faces)
        seen.update(faces)
        uv=tx.axes(s,i,k).astype('f')*.5
        coords=np.concatenate([s.xyz[j] for j in faces])
        normal=n[i].copy()
        dist=float(np.mean(coords@normal))
        assert np.ptp(coords@normal)<.09,(faces,np.ptp(coords@normal))
        xy=coords@uv[:,:3].T+uv[:,3]
        low=(np.floor(xy.min(0)/4.)*4.-PAD).astype(int)
        high=(np.ceil(xy.max(0)/4.)*4.+PAD).astype(int)
        yield Panel(tuple(faces),k,uv,low,high-low,normal,dist,curved)

def layout(s,keys,tx):
    # Pack each surface shader separately. A guard band of 16 extended
    # texels keeps neighbouring images apart even several mip levels away.
    groups=defaultdict(list)
    for p in panels(s,keys,tx):
        family={'wall':'wall','band':'wall','canopy':'metal',
                'mg_stone':'stone','stairface':'stone'}[p.material]
        groups[family].append(p)
    pages=[]
    for group,items in groups.items():
        items.sort(key=lambda t:(-t.size[1],-t.size[0],t.faces[0]))
        w=2048 if max(p.size[0] for p in items)<=2048 else 4096
        if sum(int(np.prod(p.size)) for p in items)>6500000:w=4096
        while items:
            rows=[];height=0
            name='gm_'+group+'_'+str(len(pages))
            left=[];packed=[]
            for p in items:
                x,y=map(int,p.size)
                r=next((r for r in rows if r[2]+x<=w and y<=r[1]),None)
                if r is None:
                    if height+y>4096:
                        left.append(p)
                        continue
                    r=[height,y,0]
                    height+=y
                    rows.append(r)
                p.left,p.top=r[2],r[0]
                r[2]+=x
                p.name=name
                packed.append(p)
                for i in p.faces:tx.charts[i]=p
            assert packed
            h=1<<(height-1).bit_length()
            width=1<<(max(r[2] for r in rows)-1).bit_length()
            tx.meta[name]=('greenline/'+name,width,h,2.,2.)
            pages.append((name,group,width,h,packed))
            items=left
    print('Fine receivers:',len(tx.charts),'faces,',len(pages),'pages,',
          round(sum(w*h for _,_,w,h,_ in pages)/1.e6,1),'Mpx',flush=True)
    return pages

def edge_samples(i,p):
    """Sample exposed metal at an inset, even if the brush runs through
    the wall. Keep the point in the roof plane at the same elevation.
    """
    if i in (3516,4469,2052,2053):
        side=1. if i in (3516,2053) else -1.
        p[:,0]=side*np.maximum(p[:,0]*side,-1152.-p[:,1]*side+1.25)
    if i in (8598,8626,8254,8274):
        side=1. if i in (8598,8626) else -1.
        q=p[:,0]*side-1024.
        arc=-np.sqrt(np.maximum(0.,256.5**2-q*q))-1.0
        p[:,1]=side*np.minimum(p[:,1]*side,arc)
    return p

def cast_fine(day,tri,p,n):
    """Resolve the solar disk near edges. Flat areas can be left at eight
    directions. Refine both sides of the edge, including thin rail shadows.
    """
    from scipy.ndimage import maximum_filter,minimum_filter
    shape=p.shape[:-1]
    normal=np.broadcast_to(n,p.shape).reshape(-1,3)
    p=p.reshape(-1,3)
    spread=.0046
    direct=day.disk(tri,p,normal,8,spread=spread).reshape(shape)
    near=(maximum_filter(direct,5)>0.)&(minimum_filter(direct,5)<1.)
    wanted=np.flatnonzero(near)
    if len(wanted):
        direct.flat[wanted]=day.disk(tri,p[wanted],normal[wanted],52,spread=spread)
    direct=gaussian_filter(direct,.87,mode='nearest')
    return direct*(.72+.28*direct*(3.-2.*direct))

def weld(i,p,curved):
    """Signed elevation above the sloping roof where it meets the wall."""
    x,y,z=p.T
    if i in (8705,8009):
        return z-(720.125+.5*(np.abs(y)-952.))
    if curved:
        joint=(x*y<0.)&(np.abs(x)>=856.)&(np.abs(y)>=180.)
        return np.where(joint,z-(288.+.5*np.abs(x)),500.)
    return None

def indirect(s,records,P,ao):
    # Along this angled junction, alternating samples several units apart
    # fall above, inside and below the same sheet of metal. Reconstruct the
    # broad sky occlusion from either side. The narrow contact is added at
    # the much finer resolution of the wall's solar projection.
    for i,offset,size in records:
        if i not in (8705,8009) and not _curved(s,i):continue
        sl=slice(offset,offset+size)
        height=weld(i,P[sl],True)
        fade=textiles.sm(32.,9.,np.abs(height))
        target=.21+.13*textiles.sm(8.,-6.,height)
        ao[sl]+=fade*(target-ao[sl])

def paint(panel,base,tri,day):
    w,h=map(int,panel.size)
    u,v=panel.low
    x=np.arange(w)+u
    y=np.arange(h)+v
    sample=base[y[:,None]%base.shape[0],x[None,:]%base.shape[1]]
    uv=panel.uv
    n=panel.normal
    # Invert the wall, floor or inclined roof's own texture space. This
    # gives a ray origin every half unit, including clipped sloping returns.
    inverse=np.linalg.inv(np.vstack((uv[:,:3],n))).astype('f')
    start=inverse@np.array([.5+u-uv[0,3],.5+v-uv[1,3],panel.distance],'f')
    p=(start+np.arange(w,dtype='f')[None,:,None]*inverse[:,0]
       +np.arange(h,dtype='f')[:,None,None]*inverse[:,1])
    edge_samples(panel.faces[0],p.reshape(-1,3))
    joint=weld(panel.faces[0],p.reshape(-1,3),panel.curved)
    if joint is not None:
        a=np.abs(joint.reshape(h,w))
        sample*=(1.-.11*np.exp(-a/2.)-.08*np.exp(-a/7.))[...,None]
    if panel.curved:
        radial=np.copy(p)
        radial[...,0]-=np.sign(np.mean(p[...,0]))*1024.
        radial[...,2]=0.
        n=day.normalized(radial)
    dot=np.maximum(0.,n@day.SUN)[...,None]
    if dot.max()<=.001:
        return np.rint(sample).astype('u1')
    direct=cast_fine(day,tri,p,n)
    # Use the same warm solar and cool diffuse balance as the lightmaps.
    # This transfers only visibility. Light intensity, sky fill, green bounce
    # and occlusion still come from the HDR and LDR data for the real face.
    diffuse=np.array([.700,.766,.86],'f')-np.maximum(0.,n[...,2:3])*np.array([.181,.16,.102],'f')
    sun=dot**.53*np.array([.776,.609,.394],'f')
    shade=np.minimum(1.,diffuse/(diffuse+sun)+[.017,.020,.017]).astype('f')
    if panel.normal[2]>.9999:
        shade=np.array([.44,.554,.714],'f')
    sample*=shade+direct[...,None]*(1.-shade)
    return np.clip(np.rint(sample),0.,255.).astype('u1')

def art(tx):
    def get(path):
        location=ROOT/path
        return location.read_bytes()
    def half(raw,h):
        return np.frombuffer(raw,'u1')[-3*1024*h:].reshape(h//2,2,512,2,3).mean((1,3),dtype='f')
    roof=get('midtrim/tf/materials/greenline/gm_canopy.vtf')
    stone=get('midground/tf/materials/greenline/mg_stone.vtf')
    band=get('midtrim/tf/materials/greenline/gm_spandrel.vtf')
    wall=tx.v.zip.read('materials/greenline/gl_wall.vtf')
    data={'mg_stone':half(stone,1024),'band':half(band,2048),'wall':half(wall,1024),
          'canopy':np.frombuffer(roof,'u1')[-3*512*512:].reshape(256,2,256,2,3).mean((1,3),dtype='f')}
    data['stairface']=data['mg_stone']
    return data

def render(s,tx,pages,tri,day):
    stamp=hashlib.sha256(tri.tobytes())
    for path in (Path(__file__),ROOT/'mid/daylight.py',ROOT/'occlusion/trace.rs'):
        stamp.update(path.read_bytes())
    sources=art(tx)
    for tex in sources.values():stamp.update(tex.tobytes())
    stamp.update(repr(pages).encode())
    save=textiles.MATROOT
    outputs={}
    try:
        textiles.MATROOT=CACHE/stamp.hexdigest()[:16]/'materials'
        for name,group,w,h,panels in pages:
            mat='greenline/'+name
            path=textiles.MATROOT/(mat+'.vtf')
            if not path.exists():
                print('Fine daylight',name,w,h,len(panels),'charts',flush=True)
                color=np.zeros((h,w,3),'u1')
                for t in panels:
                    x,y=t.left,t.top
                    tw,th=t.size
                    color[y:y+th,x:x+tw]=paint(t,sources[t.material],tri,day)
                textiles.vtf(mat,color,clamp=True)
            params={'$basetexture':mat,'$surfaceprop':'concrete'}
            if group!='stone':
                tint='[.00418 .00418 .00361]' if group=='wall' else '[.010 .013 .015]'
                params.update({'$surfaceprop':'metal','$envmap':'greenline/gl_atrium','$envmaptint':tint})
            textiles.write_vmt(mat,'LightmappedGeneric',params)
            for ext in ('.vtf','.vmt'):
                outputs['materials/'+mat+ext]=path.with_suffix(ext).read_bytes()
    finally:
        textiles.MATROOT=save
    return outputs
