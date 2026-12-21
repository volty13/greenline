"""Calibrated courtyard daylight, bounced light and the two second-point ramps."""
from copy import copy
from pathlib import Path
import hashlib
import json
import numpy as np
from mid import daylight as mid,contacts
from mid.contacts import terrain_point
from occlusion import trace
from passages import probes,light
from sun import encode,decode
from stitch import stitch
from secondground import ground
from secondwalls import surfaces

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'build/second/daylight'


# The choke floor underlaps a main slope and a triangular wing on each team.
CHOKE=(7852,7842,9236,9265)

# These four ramps go below the adjoining displaced ground. At the approach
# the first visible surface switches from ground to ramp partway up a luxel.
# Sample the top of the combined solid on both sides of that intersection.
RAMPS=(3718,3739,3968,3985)


def terrain_height(triangles,xy):
    result=np.full(len(xy),-np.inf,'f')
    lo,hi=xy.min(0),xy.max(0)
    subset=triangles[(triangles[:,:,:2].max(1)>=lo).all(1)&(triangles[:,:,:2].min(1)<=hi).all(1)]
    for a,b,c in subset:
        u,v=b-a,c-a
        uv=np.array([u[:2],v[:2]]).astype(float)
        if abs(np.linalg.det(uv))<1.e-7:continue
        i,j=((xy-a[:2])@np.linalg.inv(uv)).T
        inside=(i>=-.00001)&(j>=-.00001)&(i+j<=1.00001)
        result[inside]=np.maximum(result[inside],a[2]+i[inside]*u[2]+j[inside]*v[2])
    return result


def crossings(s,i,p,n=None):
    if i not in RAMPS and i not in ground.COURT:return
    if i in ground.COURT:
        contacts.overlap(s,i,p,CHOKE)
    q=p.reshape(-1,3)
    side=int(np.sign(s.c[i,1]))
    for j in RAMPS:
        if np.sign(s.c[j,1])!=side or (i in RAMPS and j!=i):continue
        pts=s.xyz[j]*s.flip[j]
        front=pts[pts[:,2]<441,:2].mean(0)
        x,y=q[:,0]*side-front[0],q[:,1]*side-front[1]
        along=x+y
        band=(abs(x-y)<=126.)&(along>=-4.)&(along<118.)
        ids=np.flatnonzero(band)
        if not len(ids):continue
        ramp=440.+along[ids]*(136./288.)
        if i in RAMPS:
            terrain=np.concatenate([mesh(mid.terrain(s,k)) for k in ground.COURT
                                    if np.sign(s.c[k,1])==side])
            dirt=terrain_height(terrain,q[ids,:2])
            assert np.isfinite(dirt).all()
        else:
            dirt=q[ids,2]
        delta=ramp-dirt
        join=np.clip(1.-abs(delta)/24.,0.,1.)
        q[ids,2]=np.maximum(ramp,dirt)+join*1.1
        if n is not None:
            directions=n.reshape(-1,3)
            blend=np.asarray(s.v.norm[j]+[0.,0.,1.],dtype='f')
            v=directions[ids]
            directions[ids]=mid.normalized(v+(mid.normalized(blend)-v)*join[:,None])


def project(s,base,keys,tx):
    # Restore the stock projection of the returning faces in a private
    # table. The packed predecessor and its original luxels stay immutable.
    src=copy(base)
    src.faces=base.faces.copy()
    returns=sorted(surfaces.REPROJECT)
    src.faces[returns]=s.v.faces[returns]
    faces,records,p,n,f=mid.project(s,src,keys,tx)
    for i,offset,size in records:
        if faces[i]['disp']<0:continue
        w,h=faces[i]['lsize']+1
        g=terrain_point(mid.terrain(s,i),h,w)
        p[offset:offset+size]=g.reshape(-1,3)
    for i,offset,size in records:
        a=slice(offset,offset+size)
        crossings(s,i,p[a],n[a])
    return faces,records,p,n,f


def mesh(grid):
    # Source alternates the diagonals on each row of a displacement.
    a,b,c,d=grid[:-1,:-1],grid[:-1,1:],grid[1:,1:],grid[1:,:-1]
    even=np.indices(a.shape[:2]).sum(0)%2==0
    q=np.where(even[...,None],c,d)
    t=np.where(even[...,None],a,b)
    return np.concatenate([np.stack(abc,axis=-2).reshape(-1,3,3)
                           for abc in ((a,b,q),(t,c,d))])


def scene(s,base,keys,packs,*,skip=()):
    # Start with exactly the same exterior geometry that shades the exits.
    groups=[light.scene(s,base,keys)]
    for i in np.flatnonzero(s.v.faces['disp']>=0):
        if i not in skip and abs(s.c[i,1])>=800 and s.hi[i,2]>=380:
            groups.append(mesh(mid.terrain(s,i)))
    for pack in packs:
        for name in ('casters.npy','extras.npy'):
            path=ROOT/pack/name
            if path.exists():groups.append(np.load(path,allow_pickle=False))
    tri=np.ascontiguousarray(np.concatenate(groups),'f')
    assert np.isfinite(tri).all()
    # Ignore surfaces that cannot occlude a yard or an approach on either side.
    keep=(abs(tri[:,:,1]).max(1)>=475)&(tri[:,:,2].max(1)>=325)
    return np.ascontiguousarray(tri[keep])


def measure(p,n,tri,quick):
    signature=hashlib.sha256()
    for a in (p,n,tri):signature.update(memoryview(a).cast('B'))
    for src in (Path(mid.__file__),trace.SRC):
        signature.update(src.read_bytes())
    signature.update(bytes([quick]))
    CACHE.mkdir(parents=True,exist_ok=True)
    file=CACHE/(signature.hexdigest()[:20]+'.npz')
    print(len(p),'receivers,',len(tri),'shadow triangles',flush=True)
    if file.exists():
        with np.load(file,allow_pickle=False) as data:
            return data['sun'],data['ao']
    sun=mid.disk(tri,p,n,7 if quick else 40,spread=.011)
    print('Tracing ambient occlusion',flush=True)
    ao=trace.trace(tri,p,n,rays=14 if quick else 84,radius=152.,bias=.5,
                   workers=mid.WORKERS,cache=False)
    np.savez(file,sun=sun,ao=ao)
    return sun,ao


def lights(p,n):
    # A short, shielded line above the two lower service bays. Evaluate the
    # distance to the finite source and keep the bounce below the overhang.
    out=np.zeros_like(p)
    for x,y,z,dx,dy,dz,power,radius,green in json.loads(
            (ROOT/'secondpoint/lights.json').read_text()):
        anchor=np.array([x,y,z])
        direction=np.array([dx,dy,dz])
        ids=np.flatnonzero(((abs(p-anchor)<radius+abs(direction)).all(1))&(p[:,2]<z+10.))
        t=np.clip((p[ids]-anchor)@direction/max(1.,direction@direction),-1.,1.)
        delta=anchor+t[:,None]*direction-p[ids]
        d=np.linalg.norm(delta,axis=1)
        cosine=np.maximum(0,(mid.normalized(delta)*n[ids]).sum(1))
        falloff=power*(.18+.82*cosine)*np.exp(-(d/(radius*.46))**2)
        out[ids]+=falloff[:,None]*[.90,.84+.06*green,.70-.28*green]
    return out


def exposure(s,keys,faces,p,n,f,records,sun,ao):
    # Matched to mid. Leave the sun fixed in WORLD space as the yards turn.
    up=np.maximum(n[:,2:3],0)
    down=np.maximum(-n[:,2:3],0)
    sky=np.array([.700,.766,.86],'f')-up*[.181,.160,.102]-down*[.12,.13,.177]
    low=np.clip((800-p[:,2:3])/340.,0,1)*(1-up)
    sky+=low*[.012,.022,-.007]
    sky+=lights(p,n)
    gain=np.maximum(0,n@mid.SUN)[:,None]**.53*[.776,.609,.394]
    ambient=light.smooth(records,faces,ao,.37)[:,None]
    factor=1.-np.minimum(ambient,.91)*[.56,.54,.54]
    kinds=np.asarray([keys.get(i,'') for i in range(len(s.xyz))])[f]
    factor[kinds=='white']*=.953
    factor[kinds=='sg_edge']*=.953
    factor[kinds=='trim']*=1.065
    factor[kinds=='mg_meadow']*=[.961,.976,.998]
    # Stitch both exposure limits before applying any visibility. This keeps
    # the diffuse colour constant across a chart-to-lightmap boundary.
    def rgb(weight):
        v=(sky+gain*weight[:,None])*factor
        return (np.clip(v,.32,1.55)**2.2 * [316.,314.,323.]).astype('f')
    return np.column_stack((rgb(np.ones_like(sun)),rgb(np.zeros_like(sun))))


def ambient(s,keys,base):
    # Reflected sky on weapons and players. Limit changes to probes for which
    # the floor directly beneath belongs to the new outdoor area.
    result={}
    prev=None
    for channel in (55,56):
        samples,points=probes.samples(base,channel)
        if prev is None or not np.array_equal(prev,points):
            prev=points
            owners=probes.floor_below(s,keys,points)
            idx=np.flatnonzero(np.isin(owners,list(keys)))
        row=samples.copy()
        rgb=decode(row[idx,:24].copy().reshape(-1,4))
        row[idx,:24]=encode(rgb*.91+[.139,.152,.162]).reshape(-1,24)
        result[channel]=row.tobytes()
        print('Outdoor ambient samples',len(idx),'on',channel)
    return result


def bake(s,base,keys,tx,packs,assets,quick):
    faces,records,p,n,f=project(s,base,keys,tx)
    tri=scene(s,base,keys,packs)
    p,n=(np.ascontiguousarray(a,'f') for a in (p,n))
    sun,ao=measure(p,n,tri,quick)
    if not quick:
        from second import shadows
        pages=shadows.layout(s,keys,tx,records,sun)
    for i,k in keys.items():faces[i]['tx']=tx.assign(s,i,k)
    colors=exposure(s,keys,faces,p,n,f,records,sun,ao)
    flat=[r for r in records if faces[r[0]]['disp']==-1]
    stitch(s,faces,tx,flat,colors,continuous=True,finishes=keys)
    coarse=~np.isin(f,list(tx.charts)+list(tx.lawns))
    a=light.smooth(records,faces,sun,.46)[coarse,None]
    bright=colors[coarse,:3]**(1./2.2)
    shade=colors[coarse,3:]**(1./2.2)
    colors[coarse,:3]=(shade+a*(bright-shade))**2.2
    assert np.isfinite(colors).all()
    if not quick:
        tx.art=shadows.paint(s,base,keys,tx,pages,tri,records,faces,colors,assets)
    # The truss caps already received sky fill during the Mid pass.
    # Updating their surface shadows must not double that ambient term.
    sky_faces={i:k for i,k in keys.items() if i not in surfaces.REPROJECT}
    result=ambient(s,sky_faces,base)
    for channel in (53,8):
        out=bytearray(base.lumps[channel])
        rgb=colors[:,:3] if channel==53 else colors[:,:3]*.91
        encoded=encode(rgb)
        averages=encode(np.stack([rgb[j:j+count].mean(axis=0) for i,j,count in records]))
        for r,(i,j,count) in enumerate(records):
            # The quarry uses the paired __vis_disp_off / __vis_disp_on
            # styles from F12. Both need their own average and full sample
            # span. The new outdoor sky stays steady across that switch.
            style=tuple(faces[i]['style'])
            assert style==(0,255,255,255) or (style==(32,33,255,255) and
                    keys[i] in ('mg_meadow','mg_crag'))
            layers=style.index(255)
            out.extend(averages[r].tobytes()*layers)
            faces[i]['lofs']=len(out)
            out.extend(encoded[j:j+count].tobytes()*layers)
        result[channel]=out
    result.update({7:faces.tobytes(),58:faces.tobytes()})
    return result
