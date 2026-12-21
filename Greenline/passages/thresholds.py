"""Carry old lighting through the exact shared edges between the two map passes.

The original room and its lightmaps stay immutable. Match both LDR and HDR
samples of adjoining world faces and distribute only the required correction
over the new floor/wall using a screened Poisson solve in physical units.
"""
from collections import defaultdict,deque
from functools import lru_cache

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from sun import decode
from stitch import weights
from validation.edges import shared_segments

def compatible(key,material):
    if key=='mg_stone':return material.startswith('greenline/gm_stone_')
    name={'floor':'gl_floor','wall':'gl_wall','ceiling':'gl_ceiling',
            'trim':'gl_trim','white':'gl_white'}.get(key)
    return name is not None and material=='greenline/'+name

def join_set(s,base,keys):
    active=np.array([i for i in range(len(s.xyz)) if s.model[i]==0 and
                     (i in keys or base.mats[i].startswith(('greenline/gl_','greenline/gm_stone_')))
                     and base.faces[i]['lofs']>=0 and s.v.faces['area'][i]>.001])
    i,j,a,b=shared_segments(active,s.xyz)
    contact=[]
    pairs=defaultdict(list)
    for r,t,p,q in zip(i,j,a,b):
        if s.v.norm[r]@s.v.norm[t]<.99999 or np.linalg.norm(p-q)<.75:continue
        if r not in keys:r,t=t,r
        if r not in keys:continue
        if t in keys:
            if keys[r]!=keys[t]:continue
            pairs[r].append((t,p,q))
            pairs[t].append((r,p,q))
        elif compatible(keys[r],base.mats[t]):
            contact.append((int(r),int(t),p,q))
    connected=set(r for r,_,_,_ in contact)
    queue=deque(sorted(connected))
    interior=[]
    while queue:
        r=queue.popleft()
        for t,p,q in pairs[r]:
            if r<t:interior.append((int(r),int(t),p,q))
            if t not in connected:
                connected.add(t)
                queue.append(t)
    return contact,interior,sorted(connected)

def run(s,base,faces,keys,tx,records,colors):
    contact,interior,ids=join_set(s,base,keys)
    assert len(contact)>=28
    assert {(7854,7857),(9237,9227)}<={(r,t) for r,t,_,_ in contact}
    data={i:(start,count) for i,start,count in records}
    info=np.frombuffer(tx.info,'<f').reshape(-1,18)
    axes=info[faces['tx'],8:16].astype(float).reshape(-1,2,4)
    start={};lookup=[]
    edges=[];smooth=[]
    for i in ids:
        first,count=data[i]
        start[i]=len(lookup)
        lookup.extend(range(first,first+count))
        w,h=faces['lsize'][i]+1
        grid=np.arange(start[i],start[i]+count).reshape(h,w)
        per_unit=np.linalg.norm(axes[i,:,:3],axis=1)
        for k,raster in enumerate((grid,grid.T)):
            r,t=raster[:,:-1].ravel(),raster[:,1:].ravel()
            edges.append(np.stack((r,t),axis=1))
            # Decay through ~52 world units, independent of luxel density.
            smooth.extend([52.*per_unit[k]]*len(r))
    original=colors[lookup].astype(float)
    ref=np.concatenate([decode(np.frombuffer(base.lumps[lump],np.uint8).reshape(-1,4))
                        for lump in (53,8)],axis=1)

    def taps(i,loc,offset):
        uv=loc@axes[i,:,:3].T+axes[i,:,3]-faces['lmin'][i]
        return weights(uv,np.broadcast_to(faces['lsize'][i],uv.shape).astype(int),
                       np.full(len(uv),offset,int))
    # Integral edge constraint. Sampling either UV lattice only at the
    # endpoints would miss changes inside a T junction.
    indices=[];coeff=[];diff=[];scale=[]
    for r,t,p,q in contact+interior:
        points=np.linspace(p,q,max(3,int(np.ceil(np.linalg.norm(p-q)))+1))
        a,x=taps(r,points,start[r])
        locked=t not in start
        b,y=taps(t,points,int(base.faces[t]['lofs'])//4 if locked else start[t])
        if locked:
            assert t not in keys
            target=np.einsum('ijk,ij->ik',ref[b],y)
            indices.append(np.hstack((a,a)))
            coeff.append(np.hstack((x,x*0.)))
        else:
            target=np.einsum('ijk,ij->ik',original[b],y)
            indices.append(np.hstack((a,b)))
            coeff.append(np.hstack((x,-y)))
        diff.append(target-np.einsum('ijk,ij->ik',original[a],x))
        scale.extend([56. if locked else 39.]*len(a))
    def matrix(c,v):
        row=np.repeat(np.arange(len(c)),c.shape[1])
        a=sparse.csr_matrix((v.ravel(),(row,c.ravel())),shape=(len(c),len(lookup)))
        a.eliminate_zeros()
        return a
    A=matrix(np.vstack(indices),np.vstack(coeff))
    G=matrix(np.vstack(edges),np.array(smooth)[:,None]*[1.,-1.])
    W=sparse.diags(np.square(scale))
    delta=np.vstack(diff)
    system=(A.T@W@A+G.T@G+sparse.eye(len(lookup))).tocsc()
    shift=spsolve(system,A.T@(W@delta))
    assert np.isfinite(shift).all()
    corrected=np.maximum(original+shift,10.)
    colors[lookup]=corrected
    err=delta-A@(corrected-original)
    def rms(a):return float(np.sqrt((a**2).mean()))
    count=sum(map(len,diff[:len(contact)]))
    print(f'{len(contact)} shared thresholds, {len(ids)} matched panels. '
          f'Edge RMS {rms(delta[:count]):.3f} -> {rms(err[:count]):.3f}',flush=True)
