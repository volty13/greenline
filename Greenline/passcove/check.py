"""Offline checks for passcove. Run with kit/python-portable/python.exe -B passcove/check.py."""
import json
from pathlib import Path
import struct
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(BASE), str(BASE/'kit')]
from occlusion.fittings import model, place
from passcove.build import validate
from passcove.layout import RUNS,elevation
from passages import finish
from props import PROP, prop_leaves
from room import Atlas, VMap

def visible_clusters(v, eye):
    node = 0
    while node >= 0:
        item = v.nodes[node]
        plane = v.planes[item['plane']]
        node = item['ch'][int(eye @ plane[:3] < plane[3])]
    cluster = v.leaves['cluster'][-node-1]
    assert cluster >= 0, eye
    data = v.lumps[4]
    size = (struct.unpack_from('<I', data)[0]+7)//8
    pos = struct.unpack_from('<i', data, 4+8*int(cluster))[0]
    assert pos >= 0
    bits = bytearray()
    while len(bits) < size:
        if data[pos]:
            bits.append(data[pos])
            pos += 1
        else:
            bits.extend(bytes(data[pos+1]))
            pos += 2
    return set(np.flatnonzero(np.unpackbits(np.frombuffer(bits, 'u1'), bitorder='little')))


def scene(s):
    """Opaque room surfaces and the existing passage fittings, excluding the new lights."""
    keys = finish.select(s, finish.survey(s))
    shown = [i for i in range(len(s.c)) if not s.skins[i].startswith('tools')
             and s.skins[i] != 'no_entry' and keys.get(i) != 'hidden'
             and s.typ[i] in ('world','func_brush','func_door','func_illusionary')]
    brush = [s.xyz[i][[0,j,j+1]] for i in shown for j in range(1,len(s.xyz[i])-1)]
    groups = [('brush', np.asarray(brush))]
    data = s.v.parse_props()[-1]
    files = {p.stem:p for p in BASE.glob('*/tf/models/greenline/*.mdl')}
    for pack in finish.PACKS:
        if pack == 'passcove':
            continue
        for key in ('casters','extras'):
            path = BASE/pack/(key+'.npy')
            if path.exists():
                groups.append((pack, np.load(path)))
        for index, name in finish.manifest(pack, 'replacements', {}).items():
            if name != 'hide':
                p = PROP.unpack_from(data, int(index)*PROP.size)
                groups.append((name+'_'+index, place(model(files[name]), p[:3], p[3:6])))
        if not (BASE/pack/'casters.npy').exists() or pack in ('spawnprops','passprops','passbotany'):
            for name, pos, ang, *_ in finish.manifest(pack, 'props'):
                a = place(model(files[name]), pos, ang)
                groups.append((name, np.concatenate((a, a*[-1.,-1.,1.]))))
    labels, arrays = zip(*groups)
    geo = np.concatenate(arrays)
    ids = np.repeat(np.arange(len(arrays)), list(map(len, arrays)))
    return shown, geo, geo.min(axis=1), geo.max(axis=1), np.array(labels)[ids]


def check_view(geometry, eye, samples):
    """Count clear paths from the QA eye to seven points along the panel."""
    tri, lo, hi, _ = geometry
    a = np.minimum(samples.min(0), eye)
    b = np.maximum(samples.max(0), eye)
    p, q, r = tri[((hi >= a) & (lo <= b)).all(axis=1)].transpose(1,0,2)
    u, v, w = q-p, r-p, eye-p
    k = np.cross(w, u)
    count = 0
    for ray in samples-eye:
        h = np.cross(ray, v)
        det = (h*u).sum(axis=1)
        scale = np.divide(1., det, out=np.zeros_like(det), where=abs(det)>1.e-7)
        x, y, d = (h*w).sum(axis=1)*scale, (k@ray)*scale, (k*v).sum(axis=1)*scale
        count += int(not ((x >= 0) & (y >= 0) & (x+y <= 1) & (d > .0005) & (d < .99995)).any())
    return count


def support(s,shown,leg,rot):
    """Test the backing against the actual polygon, including pitched ceilings."""
    a,b=leg.a[:3]*rot,leg.b[:3]*rot
    top=np.maximum(a,b)
    low=np.minimum(a,b)
    low[2]=min(leg.a[3],leg.b[3])
    tang,n=leg.tangent*rot,leg.normal*rot
    near=((s.lo<=top+.03)&(s.hi>=low-.03)).all(axis=1)
    wall=near&((s.v.norm@n)>.99998)
    height=max(p[2]-p[3] for p in (leg.a,leg.b))
    u,v=np.meshgrid(np.linspace(.07,leg.length-.07,int(np.ceil(leg.length))+1),
                    np.linspace(0,1,int(np.ceil(height))+1))
    u,v=u.ravel(),v.ravel()
    lerp=lambda i:leg.a[i]+(leg.b[i]-leg.a[i])*(u/leg.length)
    z=(lerp(2)-.07)*v+(lerp(3)+.07)*(1.-v)
    covered=np.zeros(len(u),bool)
    for i in np.asarray(shown)[wall[shown]]:
        poly=s.xyz[i]-a
        # Test the relevant part of the wall. A T-junction at floor
        # level on the RED boiler piers is offset by 0.06, well below
        # the surveyed band. Keep the 0.03 tolerance across the full band.
        visible=clip(poly,poly[:,2]+a[2]-low[2]+.01)
        if not len(visible) or abs(visible@n).max()>.03:continue
        x,y=poly@tang,s.xyz[i][:,2]
        du,dv=np.roll(x,-1)-x,np.roll(y,-1)-y
        cross=du*(z[:,None]-y)-dv*(u[:,None]-x)
        covered|=(cross>=-.04).all(axis=1)|(cross<=.04).all(axis=1)
    if not covered.all():
        bad=np.flatnonzero(~covered)
        p=a+tang*u[bad[0]]
        p[2]=z[bad[0]]
        raise ValueError(f'{len(bad)} samples without backing near {p}')
    return len(covered)


def clip(poly,d):
    """Clip a convex polygon by a half space using signed vertex distances."""
    if np.min(d)>=0:return poly
    if np.max(d)<=0:return []
    out=[]
    for i,p in enumerate(poly):
        if d[i-1]*d[i]<0:
            out.append(poly[i-1]+(p-poly[i-1])*d[i-1]/(d[i-1]-d[i]))
        if d[i]>=0:out.append(p)
    return np.array(out)


def contacts(geo,leg,rot):
    # Clip candidate triangles to the actual section. The bounding box alone
    # would include both the translated mitres and the pitched beam above.
    points=np.array([leg.edge(i,d) for i in (0,1) for d in (0.,3.8)])*rot
    lo,hi=points.min(0),points.max(0)
    lo[2]=min(leg.a[3],leg.b[3])
    candidates=np.flatnonzero(((geo[1]<hi+.01)&(geo[2]>lo-.01)).all(axis=1))
    local=(geo[0][candidates]*rot-leg.a[:3])@np.stack(
        [leg.tangent,leg.normal,[0.,0.,1.]],1)
    length=leg.length
    d0,d1=(2.4*leg.diffuser_scale(i)+.03 for i in (0,1))
    hits=[set(),set()]
    for k,row in zip(candidates,local):
        if row[:,1].max()<.03 or row[:,1].min()>3.8:continue
        def top(p):return p[:,0]/length*(leg.b[2]-leg.a[2])-p[:,2]
        def bottom(p):return p[:,2]+leg.a[2]-leg.a[3]-p[:,0]/length*(leg.b[3]-leg.a[3])
        def lens(p):return d0+(d1-d0)*p[:,0]/length-top(p)
        for i,depth in enumerate((1.22,3.8)):
            p=row
            for signed in (lambda p:p[:,1]-.03,lambda p:depth-p[:,1]-.01,
                           lambda p:p[:,0]-leg.left*p[:,1]-.02,
                           lambda p:length+leg.right*p[:,1]-p[:,0]-.02,
                           bottom,top,lambda p:lens(p) if i else -lens(p)):
                p=clip(p,signed(p))
                if not len(p):break
            if len(p):hits[i].add(str(geo[3][k]))
    return hits


def abutment(geo,name,leg,end,rot):
    """Require a corner, jamb or fitted window at each open end of a run."""
    tri,lo,hi,_=geo
    p=leg.edge(end,0.,4.)*rot
    # At IT one strip ends where the low soffit steps up, the other at
    # the outer edge of the eight-unit trim around the doorway.
    if end and name=='it':p[2]=leg.b[2]+.08
    if end and name=='gallery':p+=8.*leg.tangent*rot
    near=((lo<=p+.04)&(hi>=p-.04)).all(axis=1)
    a,b,c=tri[near].transpose(1,0,2)
    normals=np.cross(b-a,c-a)
    normals/=np.linalg.norm(normals,axis=1)[:,None].clip(1.e-7)
    def dot(u,v):return np.sum(u*v,axis=1)
    def inside(x,y):
        return dot(np.cross(y-x,p-x),normals)>=-.04*np.linalg.norm(y-x,axis=1)
    hit=(np.abs(dot(p-a,normals))<.04)&inside(a,b)&inside(b,c)&inside(c,a)
    cross=np.abs(normals@(leg.tangent*rot))>.1
    assert (hit&cross).any(),(name,end,p,"strip stops in the middle of the wall")


def main():
    v=VMap(BASE/'build/passages/stock.bsp')
    s=Atlas(v)
    shown,*geo=scene(s)
    props=json.loads((HERE/'props.json').read_text())
    casters=np.load(HERE/'casters.npy')
    # Only flush mounts are allowed to penetrate the glass. The opal
    # channel must always be clear of them.
    mounts={'landing':{'passprops'},'forward':{'spawnprops'},
            'pump':{'sp_exit_841','sp_exit_842'},
            'steps':{'sp_line_straight_256_inverse_715','sp_line_straight_256_inverse_1286'},
            'it':{'sp_line_straight_256_inverse_976','sp_line_straight_256_inverse_990'}}
    endings={}
    stops=[]
    start=checks=turns=perimeters=0
    for run,entry in zip(RUNS,props,strict=True):
        name=run.name
        stem,origin,angles,lo,hi=entry
        assert stem=='pcv_'+name
        tri=place(model(HERE/'tf/models/greenline'/(stem+'.mdl')),origin,angles)
        validate(tri,run)
        ends=(run.legs[0].a,run.legs[-1].b)
        if np.array_equal(*ends):
            perimeters+=1
        else:
            for end,p in enumerate(ends):
                corner=tuple(p[[0,1,3]])
                endings.setdefault(corner,[]).append(name)
                stops.append((corner,name,run.legs[-1 if end else 0],end))
        rays=[]
        for sign in (1,-1):
            rot=np.array([sign,sign,1])
            shift=[0.,0.,elevation(name,sign)]
            assert np.array_equal(casters[start:start+len(tri)],tri*rot+shift)
            start+=len(tri)
            eye=np.array(run.eye)*rot
            box=np.sort((np.array([lo,hi])+origin)*rot+shift,axis=0)
            leaves=prop_leaves(v,*box)
            assert leaves and visible_clusters(v,eye).intersection(v.leaves['cluster'][leaves]),name
            clear=0
            for j,leg in enumerate(run.legs):
                leg=leg.mounted(name,sign)
                checks+=support(s,shown,leg,rot)
                turns+=run.corners() if j==0 else 0
                sheet,lip=contacts(geo,leg,rot)
                assert not lip and sheet<=mounts.get(name,set()),(name,j,sign,sheet,lip)
                # The actual pane and its depth matter at shallow angles.
                a,b=(leg.edge(i,.72,(p[2]-p[3])*.5)*rot for i,p in enumerate((leg.a,leg.b)))
                clear+=check_view(geo,eye,np.linspace(a,b,9)[1:-1])
            assert clear>=3,(name,sign,clear)
            rays.append(clear)
        print(name,len(run.legs),'walls, visible samples RED/BLU',*rays)
    assert start==len(casters)
    assert sorted(sorted(v) for v in endings.values() if len(v)>1)==[
        ['beds','lobby'],['boiler','court'],['flank_in','flank_out'],['landing','lobby']]
    assert perimeters==3
    count=0
    for corner,name,leg,end in stops:
        if len(endings[corner])>1:continue
        for sign in (1,-1):
            abutment(geo,name,leg.mounted(name,sign),end,np.array([sign,sign,1]))
            count+=1
    print(count,'ends meet a corner, trim, window or ceiling step')
    print(checks,'backing points,',turns,'mitres and',2*perimeters,'closed circuits verified')


if __name__=='__main__':
    main()
