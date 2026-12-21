r"""Folded ceramic-aluminium roof edges and rebated surrounds for Second.

Run kit\python-portable\python.exe -B secondtrim\build.py from Greenline.
Mirroring is done here, before baking sunlight, since four roof planes
and some small returns differ between the two bases in revision 106.
"""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys

os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['GL_BAKE_THREADS']='2'

import numpy as np
from scipy.ndimage import gaussian_filter1d

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
WORK=BASE/'build/second/trim'
sys.path[:0]=[str(BASE),str(BASE/'kit')]

from room import Atlas,VMap,TF
from props import prop_leaves
from validation.assets import check_mdl,check_vtf
from occlusion.fittings import model,place

UP=np.array([0.,0.,1.])
ANGLE=[0,-90,0]


def unit(x):
    return x/np.linalg.norm(x,axis=-1,keepdims=True)


def enamel(material='syc_enamel'):
    from textiles import write_model_texture,uv,color,mix
    # U runs from the EPDM gasket to the bright bevel, V controls the
    # difference between cool open shade and warm direct illumination.
    x,y=uv(512,64)
    shade=color(x,[(0.,(31,40,48)),(.35,(100,114,127)),(.72,(163,176,191)),
                   (.87,(187,197,208)),(1.,(214,221,227))])
    sun=color(x,[(0.,(45,53,60)),(.35,(139,151,154)),(.72,(208,211,206)),
                 (.87,(235,235,224)),(1.,(252,250,242))])
    write_model_texture(material,mix(shade,sun,y),clamp=True,
                        plus={'$color2':'[1.13 1.14 1.16]'})

def roofs(side):
    # Ordered in RED coordinates with the exterior to the left. The BLU
    # elevator hut sits 16u nearer the point and the end block over the
    # lobby gallery is one coping shorter. The openings themselves match.
    east = [
        (1264,25,[(2624,1600),(2624,2592),(2800,2768)]),
        (1024,17,[(2624,2016),(2464,2016),(2400,2080),(2400,2240),(2464,2304),(2624,2304)]),
    ]
    elbow = [(2048,1408),(2464,1408),(2464,1600)]
    if side==1:
        east[0] = (1264,25,elbow+east[0][2])
    else:
        east.append((1248,25,elbow+[(2624,1600)]))
    # Carry the eleven-unit cap across the entire choke. At the ends facing
    # mid it turns around the original 48-unit chamfers and meets the two
    # towers. No end grain or separate joint at the old y = 1376 boundary.
    hut = 2896 if side==1 else 2880
    # Both high crowns now continue uninterrupted around Mid. They are
    # compiled as complete polygons by midrim/build.py before the sun bake.
    return {
        'clinic':[
            (1104,23,[(1408,1600),(2048,1600),(2048,1408)]),
            (1008,14,[(2048,1600),(2464,1600)]),
            (896,11,[(1024,1024),(912,1024),(864,1072),
                     (864,1552),(912,1600),(1024,1600)]),
        ],
        'hillside':[
            (904,32,[(1920,2912),(1920,2736),(1408,2736),(1408,3072)]),
            (1296,22,[(1920,3152),(1920,2864),(1872,2816),(1664,2816),(1616,2864),(1616,3152)]),
            (1088,12,[(1616,hut),(1480,hut),(1448,hut+32),(1448,hut+192)]),
        ],
        'plant':east,
        'station':[
            (1024,21,[(-448,2304),(256,2304),(448,2112),(448,1472)]),
            (896,11,[(448,1680),(560,1680),(608,1632),
                     (608,1072),(560,1024),(448,1024)]),
        ],
        'radio':[
            (904,14,[(984,3072),(1024,3032),(1024,2808),(984,2768),(744,2768),(704,2808),(704,3032),(744,3072)]),
        ],
        'courtyard':[
            # The new full-height fence cap already covers the front edge
            # at y=2592. Terminate on the side wall before the chamfer.
            (936,14,[(224,2816),(224,2624)]),
            (1192,15,[(0,3072),(0,2816),(-128,2688),(-448,2688)]),
        ],
        'annex':[
            (884,10,[(2432,2912),(2432,2768),(2352,2688),(2128,2688)]),
            ([1072,1072,1072,1072,1204,1204,1204],15,
             [(2816,2768),(2672,2912),(2432,2912),(2432,2944),
              (2048,2944),(2048,2912),(1920,2912)]),
        ],
    }


def backing(atlas,a,b,n):
    """Check stock support at the crown, folded lip and gasket of each run.

    The sloped parapet at forward spawn is one trapezoid. AABB tests alone
    would miss a flipped slope or an unsupported end at the 16u step.
    """
    s=atlas
    near=np.flatnonzero(((s.v.norm@n)>.9998)&(s.model==0)&
                        (np.abs((s.c-a)@n)<.04)&(s.lo[:,2]<max(a[2],b[2]))&
                        (s.hi[:,2]>min(a[2],b[2])-16.))
    t=np.linspace(.0005,.9995,max(17,int(np.ceil(np.linalg.norm(b-a)/6))+1))
    line=a+t[:,None]*(b-a)
    samples=(line[:,None,:]-np.array([.5,8,15.5])[:,None]*UP).reshape(-1,3)
    support=np.zeros(len(samples),bool)
    for i in near:
        vertices=s.xyz[i]
        # BLU terrace face 8680 contains a doubled-back 0.14-unit spur
        # along the right jamb. It has zero area but reverses one edge
        # of the convex half-space test. Cut only exact A-B-A excursions.
        if len(vertices)>3:
            spike=(np.roll(vertices,1,axis=0)==np.roll(vertices,-1,axis=0)).all(axis=1)
            vertices=vertices[~spike]
        edges=np.roll(vertices,-1,axis=0)-vertices
        signs=np.cross(edges,samples[:,None,:]-vertices)@n
        support|=(np.min(signs,axis=1)>=-.05)|(np.max(signs,axis=1)<=.05)
    assert support.all(), (a,b,samples[~support][0])


class Trim:
    def __init__(self,name,side,s,prefix='syc_'):
        self.material=prefix+'enamel'
        self.name=prefix+name+('_r' if side==1 else '_b')
        self.scale=np.array([side,side,1.])
        self.atlas=s
        self.faces=[]
        self.casters=[]

    def strip(self,p,n,values):
        # p = two edge profiles sampled at the beginning and end of the run.
        p=np.array(p,float)*self.scale
        n=unit(n)*self.scale
        q=p.reshape(4,3)
        tris=q[[[0,1,3],[0,3,2]]]
        normals=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        assert (np.abs(unit(normals)@n)>.94).all(),(self.name,p,n)
        self.faces.append((p,n,values))
        self.casters.extend(tris)

    def eave(self,h,width,path,*,end_cut=0.):
        z=np.broadcast_to(h,(len(path),))
        pts=np.column_stack((path,z)).astype(float)
        ns=unit(np.cross(UP,np.diff(pts,axis=0)))
        # Signed miter offsets keep *all* layers continuous round both 45-
        # and 90-degree bends, including the narrow chamfers of the radio hut.
        miters=[ns[0]]
        for a,b in zip(ns,ns[1:]):
            miters.append((a+b)/(1.+a@b))
        miters=np.array([*miters,ns[-1]])
        closed=np.array_equal(pts[0],pts[-1])
        if closed:
            miters[0]=miters[-1]=(ns[-1]+ns[0])/(1.+ns[-1]@ns[0])
        else:
            miters[-1]+=np.cross(ns[-1],UP)*end_cut
        # A miter protruding at either end of the raking eave moves along
        # its pitched plane. Carry the rise through both short return folds.
        for i in np.flatnonzero(np.diff(z)):
            edge=pts[i+1]-pts[i]
            miters[i:i+2,2]=(miters[i:i+2,:2]@edge[:2])*edge[2]/(edge[:2]@edge[:2])
        # Section from roof down to gasket. The folded underside pulls back
        # under the ceramic nose. A darker reveal separates it from the wall.
        w=float(width)
        profile=np.array([[-.48,-.26],[w-1.6,-.26],[w,-1.84],[w,-8.25],
                          [w-.95,-9.2],[w*.67,-9.2],[w*.39,-13.1],[2.65,-13.1],
                          [2.65,-15.86],[-.48,-15.86]])
        values=[(.83,.94),(.98,1.),(.94,.815),(.74,.58),(.49,.39),
                (.70,.5),(.46,.29),(.17,.067),(.10,.09)]
        # End grain has one solid cap. The profile is X-monotone.
        rings=pts[:,None,:]+miters[:,None,:]*profile[:,0,None]+UP*profile[:,1,None]
        for k,n in enumerate(ns):
            a,b=pts[k:k+2]
            backing(self.atlas,a*self.scale,b*self.scale,n*self.scale)
            for i,level in enumerate(values):
                p=rings[k:k+2,i:i+2]
                # The profile is perpendicular to the horizontal section;
                # use the actual slope for the trapezoidal roof and its bevel.
                normal=unit(np.cross(p[1,0]-p[0,0],p[0,1]-p[0,0]))
                self.strip(p,normal,level)
        if closed:
            assert np.allclose(rings[-1],rings[0],atol=.0001)
            return
        for k,sign in ((0,-1),(-1,1)):
            edge=rings[k]
            # Split the ends into strips across height, ending in the wall.
            normal=sign*unit(np.cross(miters[k],UP))
            for i in (1,2,3,5,7):
                low,high=edge[i:i+2]
                inner=pts[k]-.48*miters[k]
                p=[[inner+UP*(u[2]-inner[2]),u] for u in (low,high)]
                self.strip(p,normal,(.38,.67) if i<7 else (.10,.12))

    def sill(self):
        # The shoulder outside the choke turns out of the wall on a
        # 45-degree cut. Fit the top fold into that exact mitre and carry
        # the narrow nose down the sloping outside stringer to grade.
        sections=[(-15.9,.13),(-14.65,.17),(-14.28,.19),(0.,.19),
                  (.74,-.85),(.74,-4.24),(.48,-4.59),(.29,-4.67),
                  (.29,-5.58),(-.18,-5.58)]
        tint=[(.46,.51),(.64,.8),(.845,.884),(.985,.912),(.852,.77),
              (.67,.52),(.47,.37),(.31,.28),(.27,.29)]
        def profile(y,z):
            return np.array([[608.+u,y+(max(-u,0.) if y==1632 else 0.),z+v]
                             for u,v in sections])
        path=[profile(y,z) for y,z in ((1632,624),(2000,624),(2128,560))]
        for a,b in zip(path,path[1:]):
            for i,level in enumerate(tint):
                p=np.stack((a[i:i+2],b[i:i+2]))
                normal=np.cross(p[0,1]-p[0,0],p[1,0]-p[0,0])
                self.strip(p,normal,level)
        # Seal the reveal where the bevel comes out of the corner.
        for end,side in ((path[0],-1),(path[-1],1)):
            for idx in (3,4,5,7):
                low,high=end[idx:idx+2]
                depth=607.93
                points=[[[depth,t[1],t[2]],t] for t in (low,high)]
                self.strip(points,[0,side,0],(.48,.65) if idx<7 else (.24,.28))

    def jamb(self,x0,x1,y,z0,z1,sign):
        # Thin porcelain casings fastened to existing doorway faces. All
        # folds stay on the solid side of the opening, including at the head.
        profile=[(.12,-.14),(.12,1.12),(1.24,2.24),(6.16,2.24),
                 (7.02,1.38),(7.02,.92),(8.05,.92),(8.05,-.28)]
        vals=[(.16,.33),(.51,.89),(.86,.95),(.97,.82),(.57,.4),(.17,.11),(.14,.08)]
        def corner(d,t):
            return [(x0-d,y+sign*t,z0),(x0-d,y+sign*t,z1+d),
                    (x1+d,y+sign*t,z1+d),(x1+d,y+sign*t,z0)]
        frame=np.array([corner(*v) for v in profile])
        for h in range(3):
            for k,level in enumerate(vals):
                p=frame[k:k+2,h:h+2].transpose(1,0,2)
                n=-sign*np.cross(p[1,0]-p[0,0],p[0,1]-p[0,0])
                self.strip(p,n,level)


    def mesh(self,scene):
        from mesh import Mesh
        from mid.daylight import disk,SUN
        lines=[]
        normals=[]
        pts=np.asarray(self.casters).reshape(-1,3)
        origin=np.rint(.5*(pts.min(0)+pts.max(0)))
        for p,n,level in self.faces:
            length=max(np.linalg.norm(p[1]-p[0],axis=1))
            steps=2 if n@SUN<.01 else int(np.ceil(length/1.35))+1
            q=np.linspace(p[0],p[1],steps)
            lines.append(q)
            normals.append(np.broadcast_to(n,q.shape))
        xyz=np.concatenate(lines).reshape(-1,3)
        norm=np.concatenate(normals).reshape(-1,3)
        lit=disk(scene,xyz,norm,24,spread=.013).reshape(-1,2)
        m=Mesh(self.name)
        offset=0
        for line,(_,n,level) in zip(lines,self.faces):
            vis=lit[offset:offset+len(line)]
            offset+=len(line)
            if len(line)>2:
                vis=gaussian_filter1d(vis,.92,axis=0,mode='nearest')
                # A continuous run in sun only needs its two end vertices.
                edge=(abs(np.diff(vis,axis=0))>.012).any(axis=1)
                keep=np.r_[True,edge]|np.r_[edge,True]
                line,vis=line[keep],vis[keep]
            uv=np.zeros(line.shape[:2]+(2,))
            uv[...,0]=np.clip(level,.01,.99)
            uv[...,1]=.01+.98*vis*np.sqrt(np.clip(n@SUN,0,1))
            m.grid(self.material,line-origin,uv)
        assert offset==len(lit)
        return m,origin


def make_sections(s):
    out=[]
    for side in (+1,-1):
        for name,runs in roofs(side).items():
            part=Trim(name,side,s)
            for args in runs:
                part.eave(*args)
            out.append(part)
        it=Trim('portal',side,s)
        it.jamb(1448,1640,1600,703.92,840,1)
        it.jamb(1416,1656,1600,479.92,616,1)
        it.jamb(2056,2280,1600,471.92,616,1)
        out.append(it)
        porch=Trim('portal2',side,s)
        porch.jamb(2144,2336,2688,679.92,808,-1)
        out.append(porch)
    # Append both shoulders after the existing trim so its references
    # retain their original order on either team.
    for side in (+1,-1):
        nose=Trim('sill',side,s)
        nose.sill()
        out.append(nose)
    return out


def shell(s):
    keep=(abs(s.c[:,1])>750)&(s.hi[:,2]>450)&(abs(s.c[:,0])<3700)
    keep&=np.isin(s.typ,['world','func_brush'])
    keep&=~np.char.startswith(s.skins,'tools')&~np.char.startswith(s.skins,'glass')
    keep&=(s.v.faces['disp']==-1)
    tri=[]
    for i in np.flatnonzero(keep):
        p=s.xyz[i]
        tri.extend(p[[0,k,k+1]] for k in range(1,len(p)-1))
    return np.array(tri,'f')


def compile_one(m,origin,v,work=WORK):
    from mesh import SRC
    stats=m.finish()
    cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(work/'tf'),'-nop4',str(SRC/(m.name+'.qc'))]
    job=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(work/'tf')),
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log=(job.stdout+job.stderr).decode('utf-8','replace')
    if job.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-2400:])
    def lookup(key):
        return work/'tf'/key
    rel='models/greenline/'+m.name+'.mdl'
    check_mdl(rel,lambda key:lookup(key).read_bytes(),lambda key:lookup(key).is_file())
    compiled=place(model(lookup(rel)),[0,0,0],ANGLE)
    assert np.isfinite(compiled).all() and len(compiled)==stats['n'], (m.name,len(compiled),stats)
    lo=np.minimum(0.,compiled.min(axis=(0,1))-.5)
    hi=np.maximum(0.,compiled.max(axis=(0,1))+.5)
    assert np.allclose(lo,np.array(stats['lo'])-.5,atol=.001)
    assert np.allclose(hi,np.array(stats['hi'])+.5,atol=.001)
    leaves=prop_leaves(v,lo+origin,hi+origin)
    assert leaves,(m.name,origin)
    print(m.name,len(compiled),'triangles',len(leaves),'leaves',flush=True)
    return [m.name,origin.tolist(),ANGLE,lo.tolist(),hi.tolist()]


def packet(here,work,prefix,sections,context):
    (work/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt',work/'tf/gameinfo.txt')
    before=Path.cwd()
    try:
        os.chdir(work)
        v=VMap(BASE/'build/passages/stock.bsp')
        s=Atlas(v)
        parts=sections(s)
        casters=np.concatenate([np.asarray(p.casters,'f') for p in parts])
        scene=np.concatenate([context(s),casters])
        enamel(prefix+'enamel')
        placements=[compile_one(*p.mesh(scene),v,work) for p in parts]
        for f in (work/'tf/materials/models/greenline').glob(prefix+'*.vtf'):
            check_vtf(f.read_bytes(),f.name)
        for f in (work/'tf').rglob(prefix+'*'):
            if f.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):
                continue
            if f.suffix in ('.mdl','.vvd','.vtx') and f.name.split('.')[0] not in {p.name for p in parts}:
                continue
            out=here/f.relative_to(work)
            out.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(f,out)
        (here/'unique.json').write_text(json.dumps(placements,indent=2)+'\n')
        np.save(here/'casters.npy',casters)
        print(len(placements),'placements,',len(casters),'caster triangles')
    finally:
        os.chdir(before)


def main():
    packet(HERE,WORK,'syc_',make_sections,shell)


if __name__=='__main__':
    main()
