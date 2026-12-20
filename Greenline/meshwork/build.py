r"""Greenline floor grilles. Run from Greenline/meshwork with ..\kit\python-portable\python.exe -B build.py.
All points are trimmed to the original openings. g.v is the rail atlas coordinate across each
extrusion; the other coordinate samples illumination along the rail in world space.
"""
from pathlib import Path
import sys
import json
import struct
import shutil
import numpy as np
from mesh import Mesh, BASE, compile_one
from source_map import VMap
from textiles import color, gauss, sm, write_model_texture
ROOT=Path(__file__).parent.resolve()
assert Path.cwd()==ROOT
sys.path.insert(0,str(ROOT.parent))
from sun import roof

# Each source polygon runs CCW seen from the courtyard. The mirrored wells match
# the geometry regardless of which edge a compiler split at the 3072-unit seam.
BOUNDARIES={
    'south':np.array([(3208,744),(3576,744),(3576,896),(3488,984),(3296,984),(3208,896)],float),
    'north':np.array([(3208,1664),(3296,1576),(3488,1576),(3576,1664),(3576,1816),(3208,1816)],float),
    'center':np.array([(3048,1208),(3192,1208),(3192,1352),(3048,1352)],float)}
LIP=4.2
TOP=.115
MAIN_PITCH=4.18
WIRE_PITCH=8.65

def normals(poly):
    diff=np.roll(poly,-1,axis=0)-poly
    mag=np.linalg.norm(diff,axis=1)
    return np.column_stack((-diff[:,1],diff[:,0]))/mag[:,None]

def inset(poly,depth):
    norm=normals(poly)
    unit=(np.roll(norm,1,axis=0)+norm)/(1+(norm*np.roll(norm,1,axis=0)).sum(1))[:,None]
    return poly+depth*unit

def span(poly,along,fixed):
    """Intersection of one infinite stripe line with all inset half planes."""
    norm=normals(poly)
    dot=norm[:,along]
    p=(norm*poly).sum(1)-norm[:,1-along]*fixed
    assert np.all(p[np.abs(dot)<1.e-6]<=.00001)
    left=dot>1.e-6
    right=dot<-1.e-6
    return (p[left]/dot[left]).max(),(p[right]/dot[right]).min()

def tone(x,y,kind):
    # The same projection and cast direction as the master lightmap, over matte
    # steel with a grazing floor return. Deliberately keep the edge glint narrow.
    light=roof(x,y,np.full_like(x,480.0))
    soft=sm(0.,1.,.51+.29*np.sin(.052*x+.037*y)+.19*np.sin(-.031*x+.045*y+.4))
    oblique=sm(-6.,6.,np.sin(.041*x+.024*y)*17.+np.sin(.014*x-.068*y)*6.)
    # Small bright swath on the large grate at the meeting of two roof panels.
    side=np.minimum(y,2560.-y)
    front=gauss((x+.41*(side-793)-3322)/48.)*gauss((side-774)/126.)
    entry=gauss((x-3112)/16.)*gauss((y-1286)/62.)
    # Broad secondary reflected light where the two sunlit panels meet the well.
    # Cross rails catch these patches at the same XY as the lengthwise strips.
    east=gauss((x-3458.)/99.)*gauss((side-875.-.212*(x-3458.))/34.)
    west=gauss((x-3363.)/76.)*gauss((side-943.+.07*(x-3363.))/21.)
    narrow=gauss((x-3351.)/51.)*gauss((side-847.)/23.)
    glint=.19*east+.17*west+.11*narrow
    if kind=='frame':
        return .825 + .228*light+.05*oblique+.044*soft+.073*(front+entry)+.35*glint
    return .736+.205*light+.102*soft+.064*oblique+.10*front+.24*entry+glint

def wash(rgb,x,y,kind):
    # A thin cast from the underside of the lip and the verdant glow of the well.
    k=tone(x,y,kind)
    lum=rgb@np.array([.2126,.7152,.0722])
    rgb=(.51*rgb+.49*lum[...,None])*k[...,None]
    return rgb+np.array([8.,9.,.8])*(.55+.45*np.cos(.044*x-.021*y))[...,None]

def emit(name,data):
    if name.endswith('_rib'):boost='[1.336 1.263 1.350]'
    elif name.endswith('_weft'):boost='[1.345 1.302 1.379]'
    else:boost='[1.145 1.120 1.118]'
    write_model_texture('mw_'+name,data,clamp=True,plus={'$color2':boost})

class Grille:
    def __init__(self,name):
        self.name=name
        self.mesh=Mesh('mw_'+name)
        self.poly=BOUNDARIES[name]
        self.center=np.r_[.5*(self.poly.min(0)+self.poly.max(0)),479.]
        self.rim=inset(self.poly,LIP-.18)
        self.small=name=='center'
        self.stats={}

    def add(self,key,pts,uv):
        xyz=np.asarray(pts,dtype=float).copy()
        xyz[...,2]+=480.
        self.mesh.grid('mw_'+self.name+'_'+key,xyz-self.center,uv)

    def sill(self):
        # A return from the floor into the recess prevents the old bright white
        # inside wall showing through the opening at grazing angles.
        dist=[.091,.091,.38,.55,.72,1.05,3.37,3.72,3.91,4.2,4.2,4.19,3.82,.095]
        high=[-14.9,-.15,.095,.15,.19,.205,.205,.19,.14,-.095,-.86,-14.5,-14.82,-14.93]
        uv=[.01,.07,.115,.139,.18,.22,.46,.49,.536,.58,.63,.94,.975,.999]
        rgb=[(0,[61,72,48]),(.059,[48,54,39]),(.099,[53,62,47]),
             (.126,[153,151,134]),(.165,[190,185,158]),(.193,[162,167,142]),(.242,[133,141,121]),
             (.35,[126,134,116]),(.446,[133,142,122]),(.479,[151,159,132]),(.515,[190,200,170]),
             (.55,[155,162,130]),(.59,[81,89,61]),(.639,[51,58,43]),(.724,[71,83,56]),
             (.82,[86,99,59]),(.936,[102,115,55]),(1.,[51,60,37])]
        edges=np.stack([inset(self.poly,d) for d in dist],axis=1)
        p=np.concatenate((edges,np.broadcast_to(high,edges.shape[:2])[...,None]),axis=-1)
        n=8;w=512 if not self.small else 256;row=64
        tex=np.zeros((n,row,w,3),'f')
        u=(np.arange(w)+.5)/w;v=(np.arange(row)+.5)/row
        swatch=color(v,rgb)
        for i in range(len(self.poly)):
            a=p[i];b=p[(i+1)%len(p)]
            # U follows the border from one mitre to the next.
            ss,tt=np.meshgrid([.002,.998],(i+np.array(uv))/n,indexing='ij')
            self.add('rim',np.stack([a,b]),np.stack((ss,tt),axis=-1))
            x,y=(a[5,:2,None]*(1-u)+b[5,:2,None]*u)
            row_rgb=wash(swatch[:,None,:],x,y,'frame')
            contact=gauss(np.minimum(u,1-u)*np.linalg.norm(b[5]-a[5])/1.35)
            row_rgb*= (1.-.2*contact[None,:,None])
            # Fine brushed striations only in the wide satin face.
            row_rgb*=1.+.014*np.cos(v[:,None,None]*131.+3*i)
            tex[i]=row_rgb
        tex[len(p):]=tex[len(p)-1]
        emit(self.name+'_rim',tex.reshape(row*n,w,3))

    def strips(self,cross=False):
        along=int(self.small)^int(cross)
        other=1-along
        key='weft' if cross else 'rib'
        lower,upper=self.rim[:,other].min(),self.rim[:,other].max()
        span_width=upper-lower
        n=round(span_width/(WIRE_PITCH if cross else MAIN_PITCH))-1
        gap=span_width/(n+1)
        # One atlas row per beam. Each row has its own end occlusion and illumination.
        count=1<<(n-1).bit_length()
        row=16 if cross else 32
        w=128 if self.small else 256
        tex=np.zeros((count,row,w,3),'f')
        u=(np.arange(w)+.5)/w;v=(np.arange(row)+.5)/row
        if cross:
            # Fine wire lies just below the longitudinal rails. It is not coplanar
            # with their undersides, including at the frame terminations.
            corners=np.array([[-.193,-1.053],[-.278,-.898],[-.247,-.738],[-.112,-.677],
                              [.11,-.677],[.264,-.769],[.22,-1.039],[-.193,-1.053]])
            vv=np.array([.01,.135,.29,.42,.55,.68,.83,.99])
            swatch=color(v,[(0,[45,54,41]),(.17,[66,73,55]),(.295,[83,96,70]),
                            (.46,[151,161,123]),(.544,[125,135,103]),(.72,[65,72,55]),
                            (.854,[38,47,38]),(1,[44,55,43])])
        else:
            corners=np.array([[-.416,-.645],[-.498,-.548],[-.498,-.036],[-.375,.079],
                              [-.27,TOP],[.28,TOP],[.417,.075],[.499,-.055],
                              [.499,-.542],[.395,-.645],[-.416,-.645]])
            vv=np.array([.01,.074,.209,.269,.318,.57,.621,.71,.853,.903,.99])
            swatch=color(v,[(0,[34,43,32]),(.085,[50,57,38]),(.159,[74,83,55]),
                            (.217,[83,93,67]),(.27,[181,190,157]),(.318,[216,224,195]),
                            (.374,[161,169,134]),(.478,[134,142,116]),(.555,[154,163,135]),
                            (.61,[197,201,175]),(.67,[125,138,111]),(.726,[78,89,60]),
                            (.84,[54,61,44]),(.917,[45,56,35]),(1,[38,47,32])])
        uv=np.stack(np.meshgrid([.005,.995],vv,indexing='ij'),axis=-1)
        for i in range(n):
            pos=lower+(i+1)*gap
            # Every sixth tie is a slightly wider bearer nested in the same slot.
            bearer=cross and ((i+1)%6==0)
            q=corners.copy()
            if bearer:
                q[:,0]*=1.36
                q[:,1]=(q[:,1]+.677)*1.58-.677
            q[:,0]+=pos
            ends=np.array([span(self.rim,along,line) for line in q[:,0]])
            assert (np.diff(ends,axis=1)>0).all()
            xyz=np.zeros((2,len(q),3))
            xyz[:,:,along]=ends.T
            xyz[:,:,other]=q[:,0]
            xyz[:,:,2]=q[:,1]
            coords=uv.copy()
            coords[...,1]=(coords[...,1]+i)/count
            self.add(key,xyz,coords)
            a,b=span(self.rim,along,pos)
            x=a+(b-a)*u;y=np.full_like(x,pos)
            if along:x,y=y,x
            strip=wash(swatch[:,None,:],x,y,'cross' if cross else 'main')
            restrict=gauss(np.minimum(u,1-u)*(b-a)/5.1)
            strip*=1.-.35*restrict[None,:,None]
            if cross:strip*=.96
            grain=1.+.012*np.sin(23.*v[:,None]+i*.83)+.013*np.sin(47.*u[None,:]+.456*i)
            tex[i]=strip*grain[...,None]
        tex[n:]=tex[n-1]
        emit(self.name+'_'+key,tex.reshape(count*row,w,3))
        self.stats[key]=(n,gap)
    def run(self):
        self.sill()
        self.strips(False)
        self.strips(True)
        info=self.mesh.finish()
        lo=np.minimum(0.,info['lo']);hi=np.maximum(0.,info['hi'])
        print(self.name,self.stats,len(self.mesh.tri),'tris,',lo.round(3),hi.round(3),flush=True)
        compile_one(self.mesh.name)
        mdl=(BASE/'models/greenline'/(self.mesh.name+'.mdl')).read_bytes()
        bounds=np.array(struct.unpack_from('<6f',mdl,104)).reshape(2,3)
        rot=np.array([[-hi[1],lo[0],lo[2]],[-lo[1],hi[0],hi[2]]])
        assert np.allclose(rot,bounds,atol=.025),(rot,bounds)
        return [self.mesh.name,self.center.astype(int).tolist(),[0,-90,0],
                np.floor(lo-.1).astype(int).tolist(),np.ceil(hi+.1).astype(int).tolist()]

def run():
    BASE.mkdir(exist_ok=True)
    shutil.copyfile(ROOT.parent/'kit/gameinfo.txt',BASE/'gameinfo.txt')
    placements=[Grille(name).run() for name in BOUNDARIES]
    Path('props.json').write_text(json.dumps(placements,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':run()
