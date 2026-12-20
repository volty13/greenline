"""Fitted limestone veneers over the four playable boulders.
Read the supplied BSP to measure each face. Preserve the solid props and PHY.
The additional skins follow the outer facets, with a slight crown between edges.
"""
import numpy as np
from pathlib import Path
from scipy.spatial.transform import Rotation
from struct import unpack_from
from mesh import Mesh, vertex
from textiles import uv,vtf,MODEL,write_vmt

SUN=np.array([-.45,.62,1.]); SUN/=np.linalg.norm(SUN)
KEY='mp_limestone'

def palette():
    x,y=uv(256,128)
    shadow=np.array([111,118,141])+(x[...,None]-.45)*np.array([226.,219.,205.])
    warm=np.array([242,233,220])+(x[...,None]-.925)*np.array([206.,212.,232.])
    w=np.clip(y*1.25,0,1)[...,None]
    pix=shadow*(1-w)+warm*w
    key=MODEL+KEY
    vtf(key,pix,clamp=True,mip=False)
    write_vmt(key,'UnlitGeneric',{'$basetexture':key,'$model':1,'$nocull':1,
                                  '$color2':'[1.46 1.46 1.48]'})

def smd(v):
    return np.asarray(v)[...,[1,0,2]]*[1.,-1.,1.]

def units(v):
    return v / np.maximum(1e-8,np.linalg.norm(v,axis=-1,keepdims=True))

def self_light(tri):
    """Sun visibility at each facet corner, on the face side of every crease."""
    center=tri.mean(axis=1)
    samples=(tri*.9+.1*center[:,None,:]).reshape(-1,3)
    u=units(np.cross(SUN,[0,0,1.]))
    basis=np.stack([u,np.cross(SUN,u),SUN],axis=1)
    rays=samples@basis
    corners=tri@basis
    a,b,c=np.moveaxis(corners,1,0)
    e=b-a
    g=c-a
    det=e[:,0]*g[:,1]-e[:,1]*g[:,0]
    inv=np.where(np.abs(det)>.0001,1./det,0.)
    delta=rays[:,None,:]-a
    t=(delta[...,0]*g[:,1]-delta[...,1]*g[:,0])*inv
    w=(delta[...,1]*e[:,0]-delta[...,0]*e[:,1])*inv
    dist=t*e[:,2]+w*g[:,2]-delta[...,2]
    dark=((dist>1.3)&(t>0)&(w>0)&(t+w<1)).any(axis=1)
    lit=np.where(dark.reshape(-1,3),.12,1.)
    return .42*lit+.58*lit.mean(axis=1,keepdims=True)

def surface(v,name,p):
    # Process embeds both of these special rocks in its private asset pack.
    # Their single-LOD mesh record lets us sample the outline without extracting files.
    verts=v.zip.read(name.replace('.mdl','.vvd'))
    strips=v.zip.read(name.replace('.mdl','.dx90.vtx'))
    assert unpack_from('<I',verts,8)==unpack_from('<I',strips,16)
    n=unpack_from('<I',verts,16)[0]
    off=unpack_from('<I',verts,56)[0]
    pts=np.ndarray((n,3),buffer=verts,dtype='<f',offset=off+16,strides=(48,4)).astype('f8')
    ns=np.ndarray((n,3),buffer=verts,dtype='<f',offset=off+28,strides=(48,4)).astype('f8')
    start=36
    for _ in range(4):
        count,jump=unpack_from('<ii',strips,start)
        assert count==1
        start+=jump
    size,io,count,fo,s,_=unpack_from('<6i',strips,start)
    assert size==n and s==1 and count%3==0
    lookup=np.ndarray((size,),buffer=strips,dtype='<u2',offset=start+io+4,strides=(9,))
    ix=lookup[np.frombuffer(strips,'<u2',count,start+fo)].reshape(-1,3)
    # Rotate first to bake east/west variants independently.
    rot=Rotation.from_euler('ZYX',[p[4],p[3],p[5]],degrees=True)
    pts=rot.apply(pts)
    ns=rot.apply(ns)
    # Give the stone a continuous edge reveal and a shallow chamfer.
    base,ids=np.unique(pts,axis=0,return_inverse=True)
    edges=np.zeros_like(base)
    np.add.at(edges,ids,ns)
    edges=units(edges)
    nrm=units(np.cross(pts[ix[:,1]]-pts[ix[:,0]],pts[ix[:,2]]-pts[ix[:,0]]))
    nrm*=np.where((nrm*ns[ix].mean(1)).sum(1)<0,-1.,1.)[:,None]
    offsets=edges[ids]*.69
    return (pts+offsets)[ix],nrm,edges[ids][ix]

def make(v,names,props):
    palette()
    casters=[]
    for i in [810,1053,1051,1230]:
        p=props[i]
        name=names[p[6]]
        assert p[9]==6 and name.startswith('models/props_process/cliff_wall_')
        tri,norms,smooth=surface(v,name,p)
        casters.append(tri+p[:3])
        m=Mesh('mp_karst_'+str(i))
        plane=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        rng=np.random.default_rng(i)
        for t,n,r,a,lit in zip(tri,norms,smooth,plane,self_light(tri)):
            area=np.linalg.norm(a)
            if area<.006: continue
            center=t.mean(0)+n*min(.87,area*.0008)
            # Facet-to-facet chalk shifts and softly eroded ridgelines.
            corners=.89*n+.11*r
            tilt=np.vstack([corners,n])
            pts=np.vstack([t,center])
            sun=tilt@SUN
            rise=np.clip((pts[:,2]+p[2]-467.)/50.,0,1)
            sun=np.minimum(sun,0.)+np.maximum(sun,0.)*np.r_[lit,lit.mean()]**2
            lum=.553+.145*tilt[:,2]+.32*np.sqrt(np.maximum(0,sun))+.061*np.tanh(sun*10)
            lum*=.68+.32*rise
            lum+=rng.uniform(-.031,.031)
            lum[3]-=rng.uniform(.002,.021)
            heat=np.clip(.28+.55*np.tanh(sun*6)+.14*(1-rise),.11,.96)
            # The shallow lip under these two overhangs gets very little sky.
            # Local diffuse bounce should follow the recess rather than the
            # upward-facing chipped plates immediately above the grass.
            if i in (1051,1230):
                rim=np.clip((512.-(pts[:,2]+p[2]))/18.,0.,1.)
                rim*=np.clip((tilt[:,2]-.1)/.53,0.,1.)
                lum-=.91*rim*np.maximum(0.,lum-.459)
                heat+=.89*rim*(.29-heat)
            coords=np.stack([np.clip(lum,.16,.99),heat],axis=1)
            pts=smd(pts)
            m.pos.extend(pts)
            lines=[vertex(x,y,z) for x,y,z in zip(pts,smd(tilt),coords)]
            for j in range(3):
                order=[j,(j+1)%3,3] if a@n>0 else [(j+1)%3,j,3]
                m.tri.append(KEY+'\n'+''.join(lines[k] for k in order))
        yield m,list(p[:3])
    np.save('casters.npy',np.concatenate(casters).astype('<f4'))

# Areas outside the playable footprint are planted against these naturally split
# limestone shelves. A staggered profile keeps the grove visible between them.
# x, y, z, three radii, eastward lean, northward lean
SHELF=np.array([
    [1218,-1642,803,152,196,326, .18, .04],
    [1222,-1447,744,140,177,294, .09,-.22],
    [1275,-1226,693,142,143,232, .05,-.10],
    [1091,-1747,785,144,141,345, .20,-.01],
    [1116,-1544,627,119,150,194, .24, .12],
    [ 948,-1830,752,152,118,239,-.13,-.11],
    [ 820,-1789,737,172,140,224, .04,-.18],
    [ 668,-1826,770,107,117,185, .19, .23],
    [1021,-1594,575,116,119,110,-.02,-.20],
    [ 933,-1650,576, 93,109,146, .23, .08],
    [1173,-1213,581,112, 95,133,-.15,-.15],
    [1073,-1350,579, 92, 81,115, .05, .27],
    [1086,-1160,565, 53, 56, 55,-.16,-.16],
    [ 998,-1448,569, 50, 39, 49,-.18, .05],
    [ 810,-1618,574, 69, 53, 78,-.11,-.04],
    [ 814,-1538,560, 29, 42, 43,-.14,-.28],
    [ 765,-1566,554, 42, 21, 33, .00, .29]
])

def outcrop(side):
    from scipy.spatial import ConvexHull
    sign=np.array([side,side,1])
    origin=sign*[1010,-1536,780]
    m=Mesh('mp_outcrop_'+('east' if side>0 else 'west'))
    rng=np.random.default_rng(1284+side)
    clouds=[]
    allpoints=[]
    normals=[]
    shade=[]
    ranges=[]
    for row in SHELF:
        # Five irregular horizontal breaks, each with a separate weathering
        # offset. Keep the low skirt below the varying terrain.
        center=row[:3].copy();rad=row[3:6]
        center+=rng.uniform(-.1,.1,3)*rad
        cloud=[]
        rotation=rng.uniform(-1.3,1.3)
        for z,r,segments in [(-1.,.51,6),(-.74,.90,7),(.16,1,7),
                             (.80,.67,6),(.98,.34,4)]:
            t=rotation+np.arange(segments)*(2*np.pi/segments)+rng.uniform(-.22,.22,segments)
            dx,dy=(np.cos(t),np.sin(t))
            u=(np.array([dx,dy]).T*r*rng.uniform(.85,1.13,(segments,1)))
            h=z+rng.uniform(-.11,.11,segments)+u@np.array([-.07,.035])
            u+=h[:,None]*row[None,6:8]
            cloud.append(np.column_stack([u,h]))
            rotation+=.27
        pts=(np.concatenate(cloud)*rad+center)*sign
        hull=ConvexHull(pts)
        clouds.append(hull)
        tri=pts[hull.simplices]
        n=hull.equations[:,:3]
        a=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        flip=(a*n).sum(1)<0
        tri[flip]=tri[flip][:,[2,1,0]]
        allpoints.append(tri)
        normals.append(n)
        shade.extend([rng.uniform(-.029,.026)]*len(tri))
        ranges.extend([len(clouds)-1]*len(tri))
    # Evaluate ambient occlusion and cast shadows against all surrounding
    # outcrops in the cluster. Results are baked per corner on the pale rock.
    tri=np.concatenate(allpoints)
    n=np.concatenate(normals)
    sample=(tri*.85+tri.mean(1)[:,None,:]*.15).reshape(-1,3)
    occlusion=np.zeros(len(sample))
    lit=np.ones(len(sample))
    owner=np.repeat(ranges,3)
    for j,hull in enumerate(clouds):
        coeff=hull.equations
        d=np.einsum('ij,kj->ik',sample,coeff[:,:3])+coeff[:,3]
        sep=d.max(1)
        nearby=np.where(owner==j,0.,np.exp(-np.maximum(sep,0.)/23.))
        occlusion=np.maximum(occlusion,nearby)
        direction=coeff[:,:3]@SUN
        t=-d/(direction+1.e-10)
        t1=t[:,direction<0].max(axis=1)
        t2=t[:,direction>=0].min(axis=1)
        hidden=(t2>np.maximum(0,t1))&(owner!=j)
        lit[hidden]=.12
    nd=n@SUN
    sun=lit.reshape(-1,3)*np.maximum(0.,nd[:,None])
    rise=np.clip((tri[...,2]-540.)/180.,0.,1.)
    ao=1.-occlusion.reshape(-1,3)*.255
    level=(.60+.123*n[:,2:3]+.28*np.sqrt(sun)+.042*np.tanh(sun*8))
    level*=ao*(.8+.2*rise)
    level+=np.asarray(shade)[:,None]+rng.uniform(-.017,.017,(len(n),1))
    values=np.stack([np.clip(level,.17,.99),np.clip(.19+.62*np.tanh(6*sun)+.12*(1.-rise),.08,.94)],axis=2)
    for t,b,c in zip(smd(tri-origin),smd(n),values):
        if np.max(c[:,0])<.24:continue
        m.pos.extend(t)
        m.tri.append(KEY+'\n'+''.join(vertex(x,b,z) for x,z in zip(t,c)))
    return m,origin.tolist()
