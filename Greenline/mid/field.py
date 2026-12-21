"""Continuous daylight over the stock displacement grids on both flanks.

Keep the paving, grass cut, bump profiles and texture scale of the original
mid pass. Use separate solar masks because the scenery rotates and the sun
does not. Do not write to the source ground assets.
"""
from pathlib import Path
import hashlib
import numpy as np
import textiles
from midground import ground
from mid import detail,contacts

ROOT=Path(__file__).resolve().parents[1]
NAME={1:'gm_yard_n',-1:'gm_yard_s'}
W,H=4096,2048

def fit(s,tx):
    for i in ground.COURT:
        name=NAME[int(np.sign(s.c[i,1]))]
        tx.lawns[i]=name
        tx.meta[name]=('greenline/'+name,W,H,2.,2.)

def sample(grid):
    # All ten brushes start in the top right of a half-court after
    # rotation to the same compass direction. Generate the same alternating
    # triangle diagonals at every texture pixel, including hillside cuts.
    x0,y0=grid[-1,-1,:2]
    x1,y1=grid[0,0,:2]
    assert x1>x0 and y1>y0
    xlo,xhi=round((x0+1024.)*2),round((x1+1024.)*2)
    ylo,yhi=round(y0*2),round(y1*2)
    step=len(grid)-1
    w,h=xhi-xlo,yhi-ylo
    u=(np.arange(w,dtype='f')+.5)*(step/w)
    v=(np.arange(h,dtype='f')+.5)*(step/h)
    col,row=u.astype(int),v.astype(int)
    a=(u-col.astype('f'))[None,:]
    b=(v-row.astype('f'))[:,None]
    col,row=col[None,:],row[:,None]
    diag=(col+row)%2==0
    ab=np.where(diag,np.minimum(a,b),np.maximum(0.,a+b-1.))
    coords=np.empty((h,w,3),'f')
    for axis,g in enumerate(grid[::-1,::-1].transpose(2,0,1)):
        coords[...,axis]=(g[row,col]*(1.-a-b+ab)+g[row,col+1]*(a-ab)+
                          g[row+1,col]*(b-ab)+g[row+1,col+1]*ab)
    return (slice(ylo,yhi),slice(xlo,xhi)),coords

def paint(s,tx,source,side,tri,day):
    out=np.asarray(source).copy()
    footprint=np.zeros((H,W),bool)
    neutral=np.array([.519,.606,.758],'f')
    beam=np.array([.776,.609,.394],'f')
    lawns=np.array([.952,.97,.99],'f')
    clipping=np.array([.065,.044,.008],'f')
    turn=np.array([side,side,1],'f')
    for i,k in tx.lawns.items():
        if NAME[side]!=k:continue
        grid=day.terrain(s,i)*turn
        sl,p=sample(grid)
        assert not footprint[sl].any()
        footprint[sl]=True
        p*=turn
        n=day.normalized(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
        assert np.min(n[...,2])>0.
        n=day.normalized(n+np.array([0.,0.,.08],'f'))
        contacts.overlap(s,i,p,ground.BEVELS)
        lit=detail.cast_fine(day,tri,p,n)
        warm=np.maximum(0.,n@day.SUN)[...,None]**.53
        # The remaining irradiance is carried by Source's displacement
        # lightmap. Apply the same compensation on the edge of both paths.
        amb=neutral+(1.-n[...,2:3])*np.array([.181,.16,.102],'f')
        shade=(amb/(amb+warm*beam))*(lawns/(lawns+warm*clipping))
        shade=np.minimum(1.,shade+np.array([.018,.021,.017],'f'))
        color=source[sl]*(shade+lit[...,None]*(1.-shade))
        out[sl]=np.rint(color).astype('u1')
    assert footprint.sum()==(2*672*832+352*512)*4
    return out

def render(s,tx,tri,day):
    src=ROOT/'midground/tf/materials/greenline/mg_court.vtf'
    digest=hashlib.sha256(tri.tobytes())
    for path in (src,Path(__file__),Path(detail.__file__),Path(day.__file__),Path(contacts.__file__),ROOT/'occlusion/trace.rs'):
        digest.update(path.read_bytes())
    raw=src.read_bytes()
    source=np.frombuffer(raw,'u1')[-W*H*3:].reshape(H,W,3)
    save=textiles.MATROOT
    outputs={}
    try:
        textiles.MATROOT=detail.CACHE/digest.hexdigest()[:16]/'materials'
        for side,key in NAME.items():
            name='greenline/'+key
            path=textiles.MATROOT/(name+'.vtf')
            if not path.exists():
                print('Fine daylight',name,flush=True)
                texture=paint(s,tx,source,side,tri,day)
                textiles.vtf(name,texture,clamp=True)
            textiles.write_vmt(name,'LightmappedGeneric',{'$basetexture':name,'$surfaceprop':'dirt'})
            for ext in ('.vmt','.vtf'):
                outputs['materials/'+name+ext]=path.with_suffix(ext).read_bytes()
    finally:
        textiles.MATROOT=save
    return outputs
