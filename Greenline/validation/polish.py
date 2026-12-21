"""Survey the compiled map where light strips, roof caps and shutter leaves join.

Run with the complete Second build, either packed or unpacked. This only reads
the BSP and the authored model inputs. No game session or demo is needed.
"""
from pathlib import Path
import argparse
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from room import VMap,Atlas
from props import PROP
from midrim.build import COURSES
from occlusion.fittings import model,place
from validation.assets import require
from passcove.layout import RUNS
from passages.joints import Sample
from stitch import weights


def brightness(sample,i,p):
    face=sample.v.faces[i]
    uv=sample.vectors[i,2:]
    q=(p-sample.s.pivot[i])@uv[:,:3].T+uv[:,3]-face['lmin']
    ids,mix=weights(q,np.tile(face['lsize'],(len(q),1)).astype(int),
                    np.full(len(q),face['lofs']//4,int))
    radiance=np.einsum('ijk,ij->ik',sample.light[ids],mix)
    return 235.*(radiance/sample.base)**(1/2.2)


def below(s,bsp,channel):
    sampler=Sample(s,bsp,channel)
    shown=(np.char.startswith(bsp.mats,'greenline/')&(bsp.faces['lofs']>=0)&
           (s.model==0)&(bsp.mats!='greenline/gl_void'))
    for run in RUNS:
        for sign in (1,-1):
            rot=np.array([sign,sign,1])
            for j,raw in enumerate(run.legs):
                leg=raw.mounted(run.name,sign)
                a,b=leg.a[:3]*rot,leg.b[:3]*rot
                tang,n=leg.tangent*rot,leg.normal*rot
                lo,hi=np.minimum(a,b),np.maximum(a,b)
                lo[2]=min(leg.a[3],leg.b[3])-24.
                hi[2]=max(leg.a[3],leg.b[3])
                wall=shown&((s.lo<=hi+.15)&(s.hi>=lo-.15)).all(1)&((s.v.norm@n)>.99998)
                station=np.arange(.5,leg.length-.01,1.)
                sill=leg.a[3]+(leg.b[3]-leg.a[3])*station/leg.length
                offsets=np.array([1.,3.,5.,8.,12.,16.,20.])
                u,d=np.meshgrid(station,offsets)
                v=(sill-d).ravel()
                pos=a+u.ravel()[:,None]*tang
                pos[:,2]=v
                ids=np.full(len(pos),-1)
                intensity=np.full(len(pos),np.nan)
                for i in np.flatnonzero(wall):
                    poly=s.xyz[i]-a
                    if np.abs(poly@n).max()>.15:continue
                    x,y=poly@tang,s.xyz[i][:,2]
                    du,dv=np.roll(x,-1)-x,np.roll(y,-1)-y
                    cross=du*(v[:,None]-y)-dv*(u.ravel()[:,None]-x)
                    hit=(cross>=-.04).all(axis=1)|(cross<=.04).all(axis=1)
                    if hit.any():
                        ids[hit]=i
                        intensity[hit]=brightness(sampler,i,pos[hit]).mean(1)
                yield (run.name,sign,j),station,ids.reshape(u.shape),intensity.reshape(u.shape)

def lamps(s,bsp,channel):
    gaps=[]
    seams=[]
    boiler=[]
    spans=0
    for (name,side,j),u,ids,val in below(s,bsp,channel):
        spans+=1
        require(np.any(ids[0]>=0),f'No receivers at {name} {side} {j}')
        # Compare the first unit below each lip to the panel 16 units
        # lower. Open doorways have no backing wall at the lower sample.
        gap=val[5]-val[0]
        safe=(u>=4.)&(u<=u[-1]-4.)&np.isfinite(gap)
        gaps.extend(gap[safe])
        if name=='boiler':boiler.extend(gap[safe])
        valid=(ids[:,1:]>=0)&(ids[:,:-1]>=0)&(ids[:,1:]!=ids[:,:-1])
        for y,x in zip(*np.where(valid)):
            a,b=ids[y,x:x+2]
            # Do not count the intended metal frame at a door as a seam.
            if bsp.mats[a]==bsp.mats[b]:
                seams.append(abs(val[y,x]-val[y,x+1]))
    require(spans==168 and len(gaps)>25000 and len(boiler)>2000 and len(seams)>420,
            'Incomplete survey of glass light strips')
    require(np.max(boiler)<22.,'Hard shadow under the lobby corner')
    require(np.percentile(gaps,95)<25. and np.max(gaps)<55.,'Hard shadow under a light strip')
    require(max(seams)<7.,'Broken light at a joint between wall panels')
    mode='HDR' if channel==53 else 'LDR'
    print(f'{mode} {spans} wall sections, {len(gaps)} shadow samples. '
          f'95th percentile drop {np.percentile(gaps,95):.1f}, worst lobby drop {max(boiler):.1f}, '
          f'maximum change across panel joints {max(seams):.1f}.')


def shutters(s,bsp):
    ids=np.flatnonzero((s.typ=='func_door')&(s.v.faces['area']>10000))
    doors,counts=np.unique(s.model[ids],return_counts=True)
    require(len(doors)==18 and np.all(counts==2),'Expected two moving faces per shutter')
    for i in ids:
        require(bsp.mats[i]=='greenline/gl_shutter',f'Shutter finish differs on {i}')
        axes=bsp.tinfo[bsp.faces[i]['tx'],:8].reshape(2,4).astype(float)
        axes[:,3]-=axes[:,:3]@s.pivot[i]
        require(np.isclose(np.linalg.norm(axes[0,:3]),4.) and axes[0,2]==0 and
                np.allclose(axes[1,:3],[0,0,-4]) and abs(axes[1,3]/128.-round(axes[1,3]/128.))<1e-4,
                f'Shutter slats out of phase on {i}')
    require(not any('/gp_gate.' in path for path in bsp.zip.namelist()),'Obsolete grey slat paint')
    for i in (1801,2091):
        m=bsp.mats[i]
        require(m=='greenline/gl_shutter' or m.startswith('greenline/sy_shutter_'),f'Fixed slats on {i}')
    print('Both sides of 18 moving doors use one shutter material, scale and slat phase.')


def rim_segment(tri,a,b,height,tag):
    """Intersect the actual tessellated fascia at three heights in world space."""
    axis=b-a
    length=np.linalg.norm(axis)
    axis=axis/length
    delta=tri[:,:,:2]-a
    mask=np.max(abs(delta@[axis[1],-axis[0]]),axis=1)<.008
    u=delta[mask]@axis
    h=tri[mask,:,2]
    for z in (height-2.2,height-5.,height-8.):
        x,y=np.roll(u,1,1),np.roll(h,1,1)
        crosses=(h>z)!=(y>z)
        t=(z-h[crosses])/(y[crosses]-h[crosses])
        cuts=u[crosses]+t*(x[crosses]-u[crosses])
        intervals=np.sort(cuts.reshape(-1,2),axis=1)
        covered=0.
        for start,end in sorted(intervals.tolist()):
            if end<=covered or start>=length:continue
            require(start<=covered+.009,f'Gap in {tag} at {a+axis*covered}, z={z}')
            covered=end
        require(covered>length-.009,f'Incomplete lip at {tag} {a} to {b}, z={z}')


def roofs(bsp):
    _,names,_,_,stream=bsp.parse_props()
    found=set()
    count=0
    for row in PROP.iter_unpack(stream):
        key=Path(names[row[6]]).stem
        if not key.startswith('gm_rim_'):continue
        require(key not in found and row[9]==0,f'Overlapping or solid roof placement {key}')
        found.add(key)
        name=key[7:-2]
        side=1 if key.endswith('_r') else -1
        folder=ROOT/'midrim/tf/models/greenline'
        for ext in ('.mdl','.vvd','.dx90.vtx'):
            require((folder/(key+ext)).read_bytes()==bsp.zip.read('models/greenline/'+key+ext),
                    f'Stale roof mesh {key+ext}')
        tri=place(model(folder/(key+'.mdl')),row[:3],row[3:6])*[side,side,1]
        height,width,path=COURSES[name]
        # Intersect offset wall planes independently of the mesh builder.
        p=np.array(path,dtype=float)
        t=np.diff(p,axis=0)
        t/=np.linalg.norm(t,axis=1,keepdims=True)
        n=np.stack((-t[:,1],t[:,0]),axis=1)
        ends=[]
        for i,v in enumerate(p):
            if i in (0,len(p)-1) and not np.array_equal(p[0],p[-1]):
                d=n[0] if not i else n[-1]
                if name=='clinic' and i:d=d-t[-1]
            else:
                normals=n[[(i-1)%len(n),i%len(n)]]
                d=np.linalg.solve(normals,np.ones(2)) if abs(np.linalg.det(normals))>.001 else normals[0]
            ends.append(v+d*width)
        for a,b in zip(ends,ends[1:]):
            rim_segment(tri,a,b,height,key)
            count+=1
    require(found=={f'gm_rim_{key}_{team}' for key in COURSES for team in ('r','b')},
            'Incomplete roof coverage at Mid')
    print(f'{len(found)} non-solid Mid roof caps and {count} continuous fascia sections.')


def shoulders(s,bsp):
    """Check the compiled outside lip, including the two transitions to the stairs."""
    _,names,_,_,stream=bsp.parse_props()
    folder=ROOT/'secondtrim/tf/models/greenline'
    found=set()
    for row in PROP.iter_unpack(stream):
        key=Path(names[row[6]]).stem
        if not key.startswith('syc_sill_'):continue
        require(key not in found and row[9]==0,f'Duplicate or solid ledge {key}')
        found.add(key)
        for ext in ('.mdl','.vvd','.dx90.vtx'):
            require((folder/(key+ext)).read_bytes()==bsp.zip.read('models/greenline/'+key+ext),
                    f'Stale ledge mesh {key+ext}')
        side=1 if key.endswith('_r') else -1
        tri=place(model(folder/(key+'.mdl')),row[:3],row[3:6])*[side,side,1]
        front=tri[np.all(np.abs(tri[:,:,0]-608.74)<.01,axis=1)]
        require(len(front)>0 and abs(tri[:,:,0].max()-608.74)<.01,
                f'Incorrect overhang at {key}')
        # Straighten the pitch of the stair so a single continuity check
        # can span the flat shoulder, the turn and the descending edge.
        front[:,:,2]+=np.maximum(front[:,:,1]-2000.,0)*.5
        require(np.max(abs(front[:,:,2].max(1)-623.15))<.01 and
                np.max(abs(front[:,:,2].min(1)-619.76))<.01,f'Misaligned front bead {key}')
        for z in [620.,621.5,622.9]:
            y,h=front[:,:,1],front[:,:,2]
            yn,hn=np.roll(y,1,1),np.roll(h,1,1)
            mask=(h>z)!=(hn>z)
            t=(z-h[mask])/(hn[mask]-h[mask])
            cuts=y[mask]+t*(yn[mask]-y[mask])
            end=1632.
            for lo,hi in sorted(np.sort(cuts.reshape(-1,2),axis=1).tolist()):
                require(abs(lo-end)<.01,f'Gap or overlap at {key}, station {end}')
                end=hi
            require(abs(end-2128.)<.01,f'Incomplete return to grade {key}')
    require(found=={'syc_sill_r','syc_sill_b'},'Missing choke trim')
    from validation.edges import shared_segments
    pairs={(7776,7777),(7777,7782),(7776,7780),(9137,9138),(9137,9159),(9138,9157)}
    ids=np.array(sorted({i for pair in pairs for i in pair}))
    joins={}
    for i,j,p,q in zip(*shared_segments(ids,s.xyz)):
        key=tuple(sorted((i,j)))
        if key in pairs:
            count=int(round(np.linalg.norm(q-p)*2))
            joins[key]=p+((np.arange(count)+.5)/count)[:,None]*(q-p)
    require(set(joins)==pairs,'Incomplete painted shoulder')
    for channel in (53,8):
        sample=Sample(s,bsp,channel)
        peak=0.
        for (i,j),p in joins.items():
            error=abs(sample.at(i,p)-sample.at(j,p)).max(1)
            peak=max(peak,np.percentile(error,90))
            require(np.percentile(error,90)<1. and max(error)<2.,
                    f'Seam between {i} and {j} on channel {channel}')
        print(f'Both folded ledges reach grade. Six choke joins on {channel}, worst p90 {peak:.2f}/255.')


def inspect(path):
    s=Atlas(VMap(ROOT/'build/passages/stock.bsp'))
    bsp=VMap(path)
    shutters(s,bsp)
    roofs(bsp)
    shoulders(s,bsp)
    for channel in (53,8):lamps(s,bsp,channel)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('bsp',type=Path,nargs='?',default=ROOT/'build/second/packed/cp_process_f12.bsp')
    inspect(args.parse_args().bsp)
