"""Outdoor lightmaps for the Process middle yard. All rays are in world space."""
from pathlib import Path
import ctypes as ct
import os
import struct
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.special import ndtr
from occlusion import trace
from sun import encode, decode
from stitch import stitch
from midsurface.surfaces import _curved
from mid import sunprint,detail,contacts
from midground import ground

ROOT=Path(__file__).resolve().parents[1]
SUN=np.array([-.45,.62,1.0],dtype='f')
SUN/=np.linalg.norm(SUN)
WORKERS=max(1,min(10,int(os.environ.get('GL_BAKE_THREADS',10))))

def normalized(arr):
    return arr/np.maximum(np.linalg.norm(arr,axis=-1,keepdims=True),1.e-7)

def disk(soup,xyz,normals,samples,spread=.019):
    idx=np.arange(samples)
    a=idx*(np.pi*(3.-np.sqrt(5.)))
    r=spread*np.sqrt((idx+.5)/samples)
    x=normalized(np.cross(SUN,[0,0,1.]))
    y=np.cross(SUN,x)
    light=normalized(SUN+np.outer(r*np.cos(a),x)+np.outer(r*np.sin(a),y))
    tri,p,n,rays=[np.ascontiguousarray(q,'f') for q in (soup,xyz,normals,light)]
    assert all(np.isfinite(q).all() for q in (tri,p,n,rays))
    assert tri.shape[1:]==(3,3) and p.shape==n.shape==(len(p),3) and rays.shape==(samples,3)
    result=np.empty(len(p),'f')
    trace._build()
    lib=ct.CDLL(str(trace.DLL))
    run=lib.gl_sun
    u,w=ct.c_size_t,ct.c_void_p
    run.argtypes=[w,u,w,w,u,w,w,u,u]
    run.restype=ct.c_int
    assert run(tri.ctypes.data,len(tri),p.ctypes.data,n.ctypes.data,len(p),result.ctypes.data,
               rays.ctypes.data,len(rays),WORKERS)==0
    return result

def terrain(s,i):
    v=s.v
    d=int(v.faces[i]['disp'])
    sx,sy,sz,start,_,power=struct.unpack_from('<3f3i',v.lumps[26],d*176)
    steps=2**power
    a=s.xyz[i]
    order=np.argmin(np.linalg.norm(a-[sx,sy,sz],axis=1))
    a,b,c,d=np.roll(a,-order,axis=0)
    y,x=(np.indices((steps+1,steps+1),dtype='f')/steps)[...,None]
    base=(a*(1-x)+d*x)*(1-y)+(b*(1-x)+c*x)*y
    vals=np.frombuffer(v.lumps[33],'<f').reshape(-1,5)[start:start+(steps+1)**2]
    return (base+(vals[:,:3]*vals[:,3:4]).reshape(base.shape)).astype('f')

def sample_terrain(grid,shape,normal):
    w,h=shape
    y,x=np.mgrid[0:len(grid)-1:complex(h),0:len(grid)-1:complex(w)]
    p=np.stack([map_coordinates(c,[y,x],order=1,mode='nearest') for c in grid.transpose(2,0,1)],axis=-1)
    n=normalized(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
    if np.mean(n@normal)<0:n=-n
    n=normalized(n+normal*.08)
    return p.reshape(-1,3),n.reshape(-1,3)

def geometry(s,keys):
    tri=[]
    for i in np.flatnonzero((abs(s.c[:,0])<1900)&(abs(s.c[:,1])<2070)&(s.c[:,2]>=390)&(s.c[:,2]<1500)):
        m=str(s.v.mats[i])
        if m.startswith(('tools/','toolspro/')) or keys.get(i)=='hidden' or s.v.faces['disp'][i]!=-1:continue
        if s.typ[i] not in ('world','func_brush','func_detail'):continue
        p=s.xyz[i]
        if s.skins[i]=='metaltruss001' and abs(s.c[i,1])>=1296:
            # The truss texture contains two open Warren bays. Project the
            # actual four diagonals, not the rectangle behind the cutouts.
            if keys.get(i)=='truss':
                for j in range(4):
                    a=np.array([608.+64*j,1304.,s.hi[i,2] if j%2==0 else s.lo[i,2]])*s.flip[i]
                    b=np.array([672.+64*j,1304.,s.lo[i,2] if j%2==0 else s.hi[i,2]])*s.flip[i]
                    side=normalized(np.cross(b-a,[0.,1.,0.]))*2.15
                    tri.extend(([a+side,a-side,b+side],[a-side,b-side,b+side]))
            continue
        for j in range(1,len(p)-1):tri.append(p[[0,j,j+1]])
    # Match the projecting folded edge of each standing-seam roof. The
    # shutter-eave brush ends above and behind these visible metal lips.
    for sign in (-1,1):
        scale=np.array([sign,sign,1.])
        for start,end,forward in (([-200.,-952.,720.125],[256.,-952.,720.125],[0.,1.,-.5]),
                                  ([859.,-712.,717.5],[859.,-192.,717.5],[-1.,0.,-.5]),
                                  ([-32.,-540.,658.],[176.,-540.,658.],[0.,-1.,-.5])):
            a,b=np.array(start)*scale,np.array(end)*scale
            plane=normalized(forward*scale)
            n=normalized(np.cross(b-a,plane))
            if n[2]<0:n=-n
            p,q=a+plane*1.39,b+plane*1.39
            r,t=p-6.62*n,q-6.62*n
            p=p+1.22*n;q=q+1.22*n
            # A flat silhouette of just the front face leaves a thin light
            # leak between the lip and its roof under a grazing sun.
            inset=2.78*plane
            rim=[p,q,t,r]
            for u,v in zip(rim,rim[1:]+rim[:1]):
                tri.extend(([u,v,u-inset],[u-inset,v,v-inset]))
            tri.extend(([p,q,r],[r,q,t],[p-inset,q-inset,r-inset],[r-inset,q-inset,t-inset]))
    groups=[np.array(tri,'f')]
    for folder in ('midcargo','midprops','midforest','midatrium','midwindows','midtrim','midrim'):
        for file in ('casters.npy','extras.npy'):
            path=ROOT/folder/file
            if path.is_file():groups.append(np.load(path,allow_pickle=False))
    return np.concatenate(groups).astype('f')

def project(s,base,keys,tx):
    v=s.v
    faces=base.faces.copy()
    records=[];xyz=[];normals=[];ids=[];offset=0
    for i,k in keys.items():
        f=faces[i]
        assert int(f['tx'])==int(v.faces[i]['tx']), (i,'already replaced')
        uv=v.tinfo[f['tx'],8:16].astype('f').reshape(2,4).copy()
        if k=='hidden':
            f['tx']=tx.tx(s,i,k,uv.ravel())
            continue
        if f['disp']!=-1:
            grid=terrain(s,i)
            w,h=f['lsize']+1
            p,n=sample_terrain(grid,(w,h),v.norm[i])
            if i in ground.COURT:
                p=contacts.terrain_point(grid,h,w).reshape(-1,3)
                contacts.overlap(s,i,p,ground.BEVELS)
        else:
            assert f['lofs']>=0 and tuple(f['style'])==(0,255,255,255), (i,k,f)
            # Use a common spacing wherever possible to keep shadow edges
            # continuous through subdivisions. Leave one luxel for the fringe.
            q=s.xyz[i]-s.pivot[i]
            rows=normalized(uv[:,:3].astype(float))
            scale=np.maximum(3.,np.ptp(q@rows.T,axis=0)/31.)
            uv[:,:3]=rows/scale[:,None]
            uv[:,3]=0.
            xy=q@uv[:,:3].T
            lo=np.floor(xy.min(0)+1e-5).astype(int)
            hi=np.maximum(lo+1,np.ceil(xy.max(0)-1e-5).astype(int))
            w,h=hi-lo+1
            assert 1<w<=34 and 1<h<=34,(i,w,h)
            f['lmin']=lo;f['lsize']=hi-lo
            eq=v.planes[f['planenum']]
            a=np.vstack((uv[:,:3],eq[None,:3])).astype(float)
            g=np.arange(w*h)
            coords=np.array([g%w+lo[0],g//w+lo[1],np.full(w*h,eq[3])])
            p=(np.linalg.inv(a)@coords).T+s.pivot[i]
            n=np.broadcast_to(v.norm[i],p.shape)
            # The tower is a cylinder split into narrow brush faces. Give
            # the light a continuous radial normal across all those facets.
            if k in ('band','wall','drumcut'):
                if _curved(s,i):
                    radial=p-[1024.*s.side[i],0.,0.]
                    radial[:,2]=0.
                    n=normalized(radial)
        f['tx']=tx.tx(s,i,k,uv.ravel())
        records.append((i,offset,len(p)))
        xyz.append(p.astype('f'))
        normals.append(n.astype('f'))
        ids.append(np.full(len(p),i,'i'))
        offset+=len(p)
    P,N,F=map(np.concatenate,(xyz,normals,ids))
    flat=v.faces['disp'][F]<0
    # The original receiver clamp is designed for Process's rotated second half.
    P[flat]=trace.receivers(s,P[flat]*s.flip[F[flat]],F[flat],.63)*s.flip[F[flat]]
    for i,j,count in records:
        detail.edge_samples(i,P[j:j+count])
    return faces,records,P,N,F

def illuminance(s,P,N,F,keys,quick,charts=()):
    tri=geometry(s,keys)
    print('Mid daylight:',len(P),'receivers,',len(tri),'casters',flush=True)
    visible=disk(tri,P,N,10 if quick else 52,spread=.011)
    ao=trace.trace(tri,P,N,rays=16 if quick else 72,radius=152.,bias=.5,workers=WORKERS,cache=False)
    ids,offset,size=np.unique(F,return_counts=True,return_index=True)
    detail.indirect(s,zip(ids,offset,size),P,ao)
    # The distance to the lower circular lip changes rapidly at grazing
    # angles. Integrate over its footprint in one continuous coordinate frame
    # to avoid imprinting a stepped polygon outline on the curved drum.
    arc=np.isin(F,[i for i,k in keys.items() if k in ('wall','drumcut') and _curved(s,i)])
    ring=arc&(P[:,2]>=864.-.01)&(P[:,2]<977.)
    radial=N[ring,:2]*255.
    d=SUN[:2]/SUN[2]
    dp=radial@d
    rise=(np.sqrt(dp*dp+(d@d)*(285.7**2-255.**2))-dp)/(d@d)
    rolled=ndtr((964.2-P[ring,2]-rise)/np.maximum(6.6,rise*.082))
    # Blend back to the full skyline through the lowermost course.
    blend=np.clip((P[ring,2]-864.)/15.,0,1)
    visible[ring]=rolled*blend+visible[ring]*(1.-blend)
    # These finishes carry their fine direct term in the material.
    # Keep the coarser AO and indirect color on their standard lightmaps.
    visible[np.isin(F,[i for i,k in keys.items() if k in sunprint.SIZES or i in charts])]=1.
    direct=np.maximum(0,N@SUN)
    up=np.maximum(N[:,2],0)
    down=np.maximum(-N[:,2],0)
    # Clear sky, cool shade and a warmer direct component. Retain the
    # cool shadow colour even after HDR exposure and the map's warm grade.
    gain=np.array([.700,.766,.86],'f') + up[:,None]*[-.181,-.160,-.102] - down[:,None]*[.12,.13,.177]
    sunlight=np.maximum(0.,direct[:,None])**.53 * visible[:,None]
    gain+=sunlight*[.776,.609,.394]
    gain*=1.-np.minimum(ao[:,None],.91)*[.56,.54,.54]
    x,y,z=P.T
    # Ground-bounce near the lawns and skylight behind the sheltered yard doors.
    near=np.clip((760-z)/300,0,1)*np.clip((abs(y)-145.)/360,0,1)
    gain+=near[:,None]*(1.-up[:,None])*[.015,.026,-.008]
    radius=np.sqrt((abs(x)-1024.)**2+y**2)
    glow=np.exp(-((radius-275.)/75.)**2-((z-891.)/76.)**2)
    gain+=glow[:,None]*[.038,.052,-.014]
    mat=np.full(len(s.c),'',dtype='<U32')
    for i,k in keys.items():mat[i]=k
    mat=mat[F]
    turf=(mat=='mg_court')|(mat=='mg_meadow')
    gain[turf]*=np.array([.952,.97,.99])+sunlight[turf]*[.065,.044,.008]
    gain[mat=='grate']*=1.24
    gain[mat=='trim']*=1.065
    gain[mat=='white']*=.953
    # Native RGBExp32 luxels, aligned with the calibrated last-point exposure.
    return (np.clip(gain,.32,1.55)**2.2 * [316.,314.,323.]).astype('f')

def ambient(base,source,index):
    data=np.frombuffer(base.lumps[source],np.uint8).reshape(-1,28).copy()
    ranges=np.frombuffer(base.lumps[index],'<u2').reshape(-1,2).astype(int)
    idx=np.flatnonzero(ranges[:,0])
    rows=np.concatenate([np.arange(ranges[k,1],ranges[k].sum()) for k in idx])
    blocks=np.repeat(idx,ranges[idx,0])
    a=base.leaves['mins'][blocks].astype('f');b=base.leaves['maxs'][blocks].astype('f')
    x,y,z=(a+(b-a)*data[rows,24:27]/255.).T
    rows=rows[(abs(x)<=1032)&(abs(y)<=1050)&(z>=405)&(z<1390)]
    rgb=decode(data[rows,:24].copy().reshape(-1,4))
    data[rows,:24]=encode(rgb*.91+[.139,.152,.162]).reshape(-1,24)
    return data.tobytes()

def bake(s,base,keys,tx,quick=False):
    faces,records,P,N,F=project(s,base,keys,tx)
    colors=illuminance(s,P,N,F,keys,quick,set(tx.charts)|set(tx.lawns))
    flat=[r for r in records if faces[r[0]]['disp']==-1]
    # A solar atlas can contain many finishes, and a single finish can
    # span several atlases. Reconcile the original supporting surfaces,
    # never the unrelated rectangles which happen to share an atlas page.
    # Do not transfer a fully lit value into an unprojected shadow.
    def backing(i):
        k=keys[i]
        projected=i in tx.charts or k in sunprint.SIZES
        if k in ('wall','band','drumcut','gm_gallery'):k='wall'
        if k in ('mg_stone','gm_deck_e','gm_deck_w','gm_pad'):k='stone'
        return k,projected
    stitch(s,faces,tx,flat,colors,continuous=True,
           finishes={i:backing(i) for i,_,_ in flat})
    assert np.isfinite(colors).all()
    result={}
    for n in (53,8):
        out=bytearray(base.lumps[n])
        rgb=colors if n==53 else colors*.91
        encoded=encode(rgb)
        averages=encode(np.stack([rgb[j:j+count].mean(axis=0) for i,j,count in records]))
        for r,(i,j,count) in enumerate(records):
            out.extend(averages[r].tobytes())
            faces[i]['lofs']=len(out)
            out.extend(encoded[j:j+count].tobytes())
        result[n]=out
    result.update({7:faces.tobytes(),58:faces.tobytes(),55:ambient(base,55,51),56:ambient(base,56,52)})
    return result
