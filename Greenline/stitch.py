"""Reconcile lightmap boundaries on coplanar pieces of one finish.

Source stores a different lightmap per brush face. At split edges and T joints
there is no guarantee that the two bilinear samples land on the same grid.
Solve for the smallest change in linear radiance that gives consistent
samples all along an edge. No filtering is applied to the face interiors.
"""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from validation.edges import shared_segments

def weights(uv,size,offset):
    uv=np.clip(uv,0.,size)
    lo=np.floor(uv).astype(np.int32)
    hi=np.minimum(lo+1,size)
    x,y=lo.T
    r,t=hi.T
    dx,dy=(uv-lo).T
    pitch=size[:,0]+1
    ids=offset[:,None]+np.stack([y*pitch+x,y*pitch+r,t*pitch+x,t*pitch+r],axis=1)
    w=np.stack([(1-dx)*(1-dy),dx*(1-dy),(1-dx)*dy,dx*dy],axis=1)
    return ids,w

def solve(colors,idx,val,penalty=9.,*,paired=False,projected=False):
    """Normal equations for ||new - old||^2 + penalty * ||A new||^2."""
    live=abs(val)>1.e-7
    cols,remap=np.unique(idx[live],return_inverse=True)
    total=len(cols)
    if not total:return (0,0.,0.)
    A=sparse.csr_matrix((val[live],(np.nonzero(live)[0],remap)),shape=(len(idx),total))
    old=colors[cols].astype(np.float64)
    source=A@old
    if np.max(abs(source))<1.e-6:return(total,0.,0.)
    L=A.T@A
    L*=penalty
    L.setdiag(L.diagonal()+1.)
    out=spsolve(L,old)
    assert np.isfinite(out).all()
    # Avoid under- or overshoot at the last light sample of a steep gradient.
    if paired or projected:
        # A solar chart can store the shaded and exposed values of the
        # same luxel. A thin brush may have no fully lit samples while a
        # neighboring one carries the same shadow in a high-res texture.
        # Constraining each sample to its old exposure leaves a visible
        # border even at a fully shaded edge. Limit by physical range.
        out=np.clip(out,10.,815.)
        if paired:out[:,:3]=np.maximum(out[:,:3],out[:,3:])
    else:
        out=np.clip(out,old*.72,old*1.35)
    colors[cols]=out
    def rms(delta):return float(np.sqrt((delta**2).mean()))
    return total,rms(source),rms(A@out)

def stitch(s,faces,tx,records,colors,*,continuous=False,finishes=None):
    n=len(faces)
    offsets=np.full(n,-1,np.int32)
    for i,first,count in records:offsets[i]=first
    world=np.flatnonzero((offsets>=0)&(s.model==0))
    info=np.frombuffer(tx.info,'<f').reshape(-1,18)
    keys=info[:,17].copy().view('<i')[faces['tx']]
    # The stripe is paint on the wall. Both materials use the same glaze
    # and receive the same light even where a brush cut crosses the paint.
    if 'band' in tx.lookup and 'wall' in tx.lookup:
        keys[keys==tx.lookup['band']]=tx.lookup['wall']
    if 'drumcut' in tx.lookup and 'wall' in tx.lookup:
        keys[keys==tx.lookup['drumcut']]=tx.lookup['wall']
    if finishes is not None:
        # Different sheets can carry two portions of one continuous floor.
        # Resolve the original material before testing for a shared finish.
        assert continuous and colors.shape[1] in (3,6)
        aliases=getattr(tx,'alias',{})
        names={}
        for i,k in finishes.items():
            k=aliases.get(k,k)
            keys[i]=names.setdefault(k,len(names))
    axes=info[faces['tx'],8:16].astype(float).reshape(n,2,4)
    for side in ([0] if continuous else [1,-1]):
        ids=world if not side else world[s.side[world]==side]
        i,j,a,b=shared_segments(ids,s.xyz)
        normals=s.v.norm if continuous else s.nrm
        good=(keys[i]==keys[j])&((normals[i]*normals[j]).sum(1)>.99999)
        i,j,a,b=i[good],j[good],a[good],b[good]
        length=np.linalg.norm(b-a,axis=1)
        num=np.ceil(length).astype(int)+1
        segment=np.repeat(np.arange(len(i)),num)
        count=np.arange(len(segment))-np.repeat(np.cumsum(num)-num,num)
        t=(count/(num[segment]-1))[:,None]
        xyz=a[segment]+(b[segment]-a[segment])*t
        def taps(k):
            p=k[segment]
            mat=axes[p]
            uv=np.einsum('ijk,ik->ij',mat[:,:,:3],xyz)+mat[:,:,3]-faces['lmin'][p]
            return weights(uv,faces['lsize'][p],offsets[p])
        p,u=taps(i)
        q,v=taps(j)
        total,err,new=solve(colors,np.hstack([p,q]),np.hstack([u,-v]),
                            penalty=120. if finishes is not None else 9.,
                            paired=finishes is not None and colors.shape[1]==6,
                            projected=finishes is not None and colors.shape[1]==3)
        print(('RED' if side>0 else 'BLU') if side else 'MID',f'{len(i)} joins, {total} edge samples, radiance RMS {err:.3f} -> {new:.3f}',flush=True)
