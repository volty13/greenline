"""Stationary area lights, skylight, ambient occlusion and Process daylight."""
from pathlib import Path
from copy import copy
import ctypes as ct
import hashlib
import os
import subprocess
import numpy as np
from scipy.ndimage import gaussian_filter
from mid import daylight
from sun import encode,decode
from occlusion import trace
from stitch import stitch
from passages.finish import manifest,ROOT,PACKS
from passages import atria,cove,finish,inlays

CACHE=ROOT/'build/passages/shade'
JOBS=max(1,min(6,int(os.environ.get('GL_BAKE_THREADS',3))))

def scene(s,base,keys,*,omit=()):
    tris=[]
    # These are the physical walls, including those outside the selected
    # corridors. Upper walls of second must occlude the light at the exits.
    for i,verts in enumerate(s.xyz):
        if (s.lo[i,2]>1900 or s.hi[i,2]<375 or s.typ[i] not in
                ('world','func_brush','func_detail','func_illusionary','func_door')):continue
        # A closed shutter occludes the exit. Do not project a rectangle
        # of exterior sunlight through a completely opaque door.
        if s.typ[i]=='func_door' and i not in keys:continue
        if s.v.faces['disp'][i]>=0 or s.v.faces['area'][i]<.005:continue
        if base.mats[i]=='greenline/gl_void' or keys.get(i)=='hidden':continue
        if s.skins[i].startswith(('tools','dust_gradient','glass','metalgrate','blue003')):continue
        if s.skins[i].startswith('metaltruss'):
            if abs(s.c[i,1])>=1296 and abs(s.c[i,1])<=1320 and s.low[i,0]==608:
                for j in range(4):
                    u=np.array([608.+64*j,abs(s.c[i,1]),s.hi[i,2] if j%2==0 else s.lo[i,2]])*s.flip[i]
                    v=np.array([672.+64*j,abs(s.c[i,1]),s.lo[i,2] if j%2==0 else s.hi[i,2]])*s.flip[i]
                    w=daylight.normalized(np.cross(v-u,[0.,1.,0.]))*2.15
                    tris.extend(([u+w,u-w,v+w],[u-w,v-w,v+w]))
            continue
        for part in atria.cut(i,verts):
            for j in range(1,len(part)-1):tris.append(part[[0,j,j+1]])
    groups=[np.array(tris,'f')]
    for folder in ('midprops','midcargo','midforest','midtrim','midrim','midwindows','midatrium',*PACKS):
        if folder in omit:continue
        for name in ('casters','extras'):
            path=ROOT/folder/(name+'.npy')
            if path.exists():groups.append(np.load(path,allow_pickle=False))
    return np.ascontiguousarray(np.concatenate(groups),'f')

def compiler():
    # Build a separate library so ongoing work never invalidates the existing
    # courtyard DLL, shaders or bake caches. The tracer itself has no deps.
    code=b'\n'.join(path.read_bytes() for path in
                    (trace.SRC,Path(__file__).with_name('radiance.rs'),Path(__file__).with_name('atria.rs')))
    signature=hashlib.sha256(code).hexdigest()[:16]
    CACHE.mkdir(parents=True,exist_ok=True)
    lib=CACHE/f'light_{signature}.dll'
    if not lib.exists():
        subprocess.run(['rustc','--edition','2021','--crate-name','gl_corridors',
                        '--crate-type','cdylib','-C','opt-level=3','-C','target-cpu=native',
                        '-C','panic=abort','-C','strip=symbols','-o',lib.name,'-'],
                       input=code,cwd=CACHE,check=True)
    return ct.CDLL(str(lib))

def area(tri,p,n,tubes,quick):
    rows=[[*c,*d,f,r,5.] for c,d,f,r in tubes]
    rows.extend(cove.emitters())
    lights=np.ascontiguousarray(rows,'f')
    assert lights.shape==(len(rows),9) and np.all(lights[:,7:]>0)
    out=np.empty_like(p)
    sample=compiler().gp_irradiance
    ptr,z=ct.c_void_p,ct.c_size_t
    sample.argtypes=[ptr,z,ptr,ptr,z,ptr,z,ptr,z,z,z]
    sample.restype=ct.c_int
    assert all(x.dtype==np.float32 and x.flags.c_contiguous for x in (tri,p,n,lights,out))
    status=sample(tri.ctypes.data,len(tri),p.ctypes.data,n.ctypes.data,len(p),
                  lights.ctypes.data,len(lights),out.ctypes.data,
                  10 if quick else 64,4 if quick else 22,JOBS)
    assert status==0 and np.isfinite(out).all()
    return out

def measurements(tri,p,n,quick,windows):
    tubes=finish.fixtures('emit')
    assert len(tubes)>0
    digest=hashlib.sha256()
    for data in (tri,p,n):digest.update(data)
    for path in (Path(__file__).with_name('radiance.rs'),Path(__file__).with_name('atria.rs'),
                 Path(atria.__file__),trace.SRC,Path(daylight.__file__)):
        digest.update(path.read_bytes())
    digest.update(atria.openings())
    digest.update(np.asarray(list(cove.emitters()),'f'))
    digest.update(repr((tubes,quick,'sky-v1')).encode())
    target=CACHE/(digest.hexdigest()[:16]+'.npz')
    CACHE.mkdir(parents=True,exist_ok=True)
    if target.exists():
        print('Reusing verified light geometry',target.stem,flush=True)
        with np.load(target,allow_pickle=False) as src:
            return src['sun'],src['ao'],src['light'],src['glass']
    print('Tracing',len(tubes),'ceiling fixtures and',len(cove.RUNS)*2,'continuous runs over',
          len(p),'samples with',len(tri),'triangles',flush=True)
    light=area(tri,p,n,tubes,quick)
    print('Tracing daylight',flush=True)
    sun=daylight.disk(tri,p,n,8 if quick else 40,spread=.013)
    ao=trace.trace(tri,p,n,rays=16 if quick else 96,radius=131.,bias=.44,workers=JOBS)
    print('Integrating light from',len(atria.openings()),'apertures',flush=True)
    glass=windows.sample(p,n)
    np.savez(target,sun=sun,ao=ao,light=light,glass=glass)
    return sun,ao,light,glass

def project(s,base,keys,tx):
    # Use the original texture axes for reprojecting the truss, just as
    # on the surfaces immediately adjoining the other side of the ramp.
    source=copy(base)
    source.faces=base.faces.copy()
    walls=sorted(finish.refinished(s))
    source.faces[walls]=s.v.faces[walls]
    return daylight.project(s,source,keys,tx)

def smooth(records,faces,taps,width):
    result=taps.copy()
    for i,k,count in records:
        w,h=faces[i]['lsize']+1
        if min(w,h)<2:continue
        grid=taps[k:k+count].reshape(h,w,-1)
        result[k:k+count]=gaussian_filter(grid,(width,width,0),mode='nearest').reshape(-1,*taps.shape[1:])
    return result

def penumbra(p,n):
    """Near-field scattering along each diffuser, including the angled eaves."""
    from scipy.spatial import cKDTree
    tree=cKDTree(p)
    glow=np.zeros(len(p),'f')
    for origin,span,power,radius in finish.fixtures('emit'):
        # Restrict the lens spill to a thin slice about the real ceiling.
        ids=np.asarray(tree.query_ball_point(origin,128.),int)
        if not len(ids):continue
        axis=np.array(span,'f')
        delta=p[ids]-origin
        v=delta-np.clip(delta@axis/max(1.,axis@axis),-1.,1.)[:,None]*axis
        d=np.linalg.norm(v,axis=1)
        proximity=.28*np.exp(-((d/13.)**2))+.12*np.exp(-((d/45.)**2))
        glow[ids]+=proximity*np.clip(-n[ids,2]+.2,.2,1.)*np.sqrt(power)
    return glow

def field(s,keys,faces,p,n,f,records,solar,ao,taps,glass,fine,contact):
    # Cool ambient shade and a warm, raking shaft of light on the floors.
    from passages import sunprint
    sky,room,lamps=smooth(records,faces,taps,.82).T
    skylight,foliage,_,indoor=smooth(records,faces,glass,.84).T
    ao=smooth(records,faces,ao,.37)
    up=np.maximum(n[:,2],0)[:,None]
    down=np.maximum(-n[:,2],0)[:,None]
    shell=np.array([.640,.701,.815],'f')-up*[.064,.060,.038]-down*[.046,.048,.077]
    open_room=np.clip((room-.14)*1.48,0.,1.)
    shell+=open_room[:,None]*[.073,.060,.038]
    # The bounce from an opening is broad and blue. Beam shadows happen
    # in the small solar disc below, never in the diffuse sky component.
    skylight=1.-np.exp(-1.72*skylight)
    shell+=skylight[:,None]*[.130,.149,.158]
    shell+=(1.-np.exp(-3.2*foliage))[:,None]*[.030,.070,-.020]
    shell+=(1.-np.exp(-1.92*indoor))[:,None]*[.199,.150,.078]
    lamp=1.-np.exp(-1.8*lamps)
    shell+=lamp[:,None]*[.619,.501,.328]
    shell+=penumbra(p,n)[:,None]*[1.24,1.015,.717]
    shell+=cove.spill(p,n)[:,None]*[1.07,1.12,.51]
    outdoor=np.array([.700,.766,.86],'f')+up*[-.181,-.160,-.102]-down*[.12,.13,.177]
    mix=np.clip((np.sqrt(np.clip(sky,0.,1.))[:,None]-.24)*2.,0.,1.)
    shell=shell*(1.-mix)+outdoor*mix
    x,y,z=p.T
    sign=np.sign(x)
    display=np.exp(-((abs(x)-1092)/103.)**2-((y*sign-320)/142.)**2-((z-660)/88.)**2)
    shell+=display[:,None]*[.022,.075,.050]
    sill=np.exp(-((abs(x)-2428)/142.)**2-((y*sign-318)/133.)**2-((z-680)/116.)**2)
    shell+=sill[:,None]*[.184,.20,.153]
    focus=np.exp(-((abs(x)-2112)/82.)**2-((y*sign-476)/50.)**2-((z-654)/95.)**2)
    shell+=focus[:,None]*[.115,.143,.044]
    kinds=np.array([keys.get(i,'') for i in range(len(s.xyz))])[f]
    strength=np.maximum(0.,n@daylight.SUN)**.53
    # Full covered plane in the choke, including the former 16u trim.
    # No fluorescent tube bounce or indoor exposure outside the door.
    street=(kinds=='band')|np.isin(f,list(sunprint.PAVING))
    shell[street]=outdoor[street]
    # Gentle compression of the brightest white porcelain retains line
    # detail and a warmer neutral, like the sunlight at the capture point.
    knee=.906
    span=np.array([1.116,1.075,1.048])-knee
    over=np.maximum(0.,shell-knee)
    shell=np.minimum(shell,knee)-span*np.expm1(-over/span)
    full=np.maximum(shell,np.array([1.119,1.068,1.021])+.054*(shell-.74))
    full[street]=shell[street]+strength[street,None]*[.776,.609,.394]
    factor=1.-np.minimum(ao[:,None],.91)*[.607,.589,.555]
    factor[street]=1.-np.minimum(ao[street,None],.91)*[.56,.54,.54]
    factor[kinds=='white']*=.965
    factor[kinds=='trim']*=1.08
    factor[kinds=='shutter']*=1.06
    factor*=1.-contact[:,None]
    # The planted court is recessed 64 units behind the lobby. Carry the
    # soft contact shade from each return onto the rear wall, across the
    # split at sill height. Keep paint height and floor lighting unchanged.
    recess=(np.abs(np.abs(y)-320.)<.01)&(np.abs(x)>=2287.99)&(np.abs(x)<=2624.01)
    recess&=(z>=575.99)&(z<=832.01)&(n[:,1]*np.sign(y)>.999)
    distance=np.minimum(abs(abs(x[recess])-2288.),abs(abs(x[recess])-2624.))
    factor[recess]*=1.-np.exp(-(distance[:,None]/38.)**2)*[.146,.132,.096]
    def expose(visible):
        value=(shell+(full-shell)*visible[:,None])*factor
        return (np.clip(value,.252,1.52)**2.2 * [316.,314.,323.]).astype('f')
    flux=np.minimum(1.,np.maximum(solar*strength,glass[:,2])*1.12)**.84
    flux[street]=solar[street]
    selected=np.isin(f,list(fine))
    envelope=sunprint.support(faces,records,flux,fine)
    visible=smooth(records,faces,flux,.61)
    visible[selected]=0.
    envelope[np.isin(f,list(sunprint.PAVING))]=1.
    return np.column_stack((expose(visible+envelope),expose(visible)))

def bake(s,base,keys,tx,quick=False):
    from passages import sunprint,thresholds,probes
    pages=sunprint.layout(s,keys,tx)
    faces,records,p,n,f=project(s,base,keys,tx)
    p,n=(np.ascontiguousarray(a,'f') for a in (p,n))
    tri=scene(s,base,keys)
    exterior=atria.exterior(tri)
    with atria.Windows(tri,quick) as windows:
        rays,contact=cove.receivers(p,n)
        solar,ao,taps,glass=measurements(exterior,rays,n,quick,windows)
        lighting=field(s,keys,faces,p,n,f,records,solar,ao,taps,glass,tx.highres,contact)
        # A painted course changes the albedo, never the light arriving
        # at a joint. Solve the common lighting across all ceramic sheets.
        glaze={i:('wall' if k in inlays.COURSES else k) for i,k in keys.items()}
        stitch(s,faces,tx,records,lighting,continuous=True,finishes=glaze)
        tint=lighting[:,:3]
        # Match the diffuse floor at the room thresholds before applying
        # the sharp window shadows. The older ramp chart is pre-exposed.
        pair=np.concatenate([tint,tint*.91],axis=1)
        thresholds.run(s,base,faces,keys,tx,records,pair)
        lighting[:,3:]*=pair[:,:3]/tint
        lighting[:,:3]=pair[:,:3]
        tx.daylight=sunprint.render(s,base,tx,pages,exterior,records,faces,lighting,
                                    windows,solar,glass)
    assert np.isfinite(pair).all()
    result=probes.fill(s,base,keys,tri)
    for channel in (53,8):
        out=bytearray(base.lumps[channel])
        rgb=pair[:,:3] if channel==53 else pair[:,3:]
        encoded=encode(rgb)
        averages=encode(np.stack([rgb[j:j+count].mean(axis=0) for i,j,count in records]))
        for r,(i,j,count) in enumerate(records):
            out.extend(averages[r].tobytes())
            faces[i]['lofs']=len(out)
            out.extend(encoded[j:j+count].tobytes())
        result[channel]=out
    result.update({7:faces.tobytes(),58:faces.tobytes()})
    return result
