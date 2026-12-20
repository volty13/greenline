"""Confirm clear sight lines, watertight roof replacement and mirrored fit offline."""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parent/'kit')]
from roofplan import HOME, ROOMS, STOCK, SKY, panels, casters, triangles
from props import prop_leaves
from room import Atlas
from source_map import VMap
from validation.assets import check_mdl, check_vtf, word


def read(key,folder=HERE):
    return json.loads((folder/(key+'.json')).read_text())


def spans(polygons,y):
    # A horizontal sweep exactly covers straight edges. Check each segment
    # between corner heights at both ends, including the two clipped corners.
    edges = []
    for poly in polygons:
        xs = [a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1])
              for a,b in zip(poly,np.roll(poly,-1,axis=0))
              if min(a[1],b[1])<y<max(a[1],b[1])]
        if xs:
            edges.append((min(xs),max(xs)))
    edges.sort()
    for a,b in zip(edges,edges[1:]):
        assert abs(a[1]-b[0])<.01,('gap or overlap',y,a,b)
    return edges[0][0],edges[-1][1]


def overlaps(poly,rect):
    a,b,c,d = rect
    corners = np.array([[a,b],[c,b],[c,d],[a,d]])
    for p,q in zip(poly,np.roll(poly,-1,axis=0)):
        axis = (p-q)[[1,0]]*[1,-1]
        x,y = corners@axis,poly[:,:2]@axis
        if x.max()<y.min() or y.max()<x.min():
            return False
    return True


def verify_fit(s,room,sign,parts):
    ids = room.red if sign==1 else room.blu
    assert all(s.skins[i]=='metaldoor001' and s.typ[i]=='world' for i in ids)
    before = [s.xyz[i]*[sign,sign,1] for i in ids]
    after = []
    for p in before:
        assert np.allclose(room.ceiling(p[:,0]),p[:,2],rtol=0,atol=.003)
    for name,p,_ in parts:
        if name.startswith('pq_deck'):
            assert np.allclose(room.ceiling(p[...,0]),p[...,2])
        if name.startswith('pq_deck') or name==SKY:
            after.extend(triangles(p))
    ys = np.unique(np.concatenate([v[:,1] for v in before+after]))
    for y0,y1 in zip(ys,ys[1:]):
        for y in (y0+.005,y1-.005):
            assert np.allclose(spans(before,y),spans(after,y),rtol=0,atol=.01)

    # Clearance through the whole well includes the deep end of the raked
    # ceiling. The two stock lamp strips are hidden by the lamp pack.
    a,b,c,d,z = room.cut(sign)
    low = [a-8.25,b-8.25,min(room.ceiling(np.abs(np.array([a,c]))))-5]
    high = [c+8.25,d+8.25,z+room.depth+.15]
    near = ((s.hi>low)&(s.lo<high)).all(axis=1)
    for i in np.flatnonzero(near):
        if i in ids or s.skins[i]=='blue003' or s.skins[i].startswith('tools'):
            continue
        if overlaps(s.xyz[i],(*low[:2],*high[:2])):
            raise ValueError(f'Obstructing face {i} in {room.name} {sign}')
    for folder in HERE.parent.glob('spawn*'):
        if folder==HERE:
            continue
        for manifest,sides in [('props',(1,-1)),('unique',(1,))]:
            if (folder/(manifest+'.json')).is_file():
                for stem,p,_,lo,hi in read(manifest,folder):
                    for k in sides:
                        box = (np.array([lo,hi])+p)*[k,k,1]
                        assert not ((box.min(0)<high)&(box.max(0)>low)).all(),('obstruction',stem,p)


def verify_opening(room,parts):
    # Test the two mitres touching each corner independently. Adjacent sides
    # should coincide over the full profile, even along the roof pitch.
    metal = [p for name,p,_ in parts if name=='pq_porcelain']
    assert len(metal)==6
    frame = metal[:4]
    for first,second in zip(frame,frame[1:]+frame[:1]):
        assert np.allclose(first[:,1],second[:,0],rtol=0,atol=1.e-6)
    points = np.concatenate([p.reshape(-1,3) for _,p,_ in parts])
    assert np.min(points[:,2]-room.ceiling(points[:,0]))>-5
    assert np.isclose(points[:,2].max(),room.z+room.depth)
    assert np.ptp(parts[-1][1][:,:,2])<.001 and parts[-1][0]==SKY

    # Trace the projected web and lip silhouettes through each opening.
    ray = np.array([.48,-.42] if room==HOME else [-.38,-.46])
    a,b,c,d = room.well.xy
    x,y = np.meshgrid(np.linspace(a,c,72),np.linspace(b,d,72))
    shadow = np.zeros(x.shape,bool)
    for name,grid,_ in parts:
        if name==SKY:
            continue
        for tri in triangles(grid):
            pts = tri[:,:2]-(tri[:,2:]-room.z)*ray
            dx,dy = (np.roll(pts,-1,axis=0)-pts).T
            edges = dx*(y[...,None]-pts[:,1])-dy*(x[...,None]-pts[:,0])
            shadow |= (edges>=0).all(axis=2)|(edges<=0).all(axis=2)
    fraction = 1.-shadow.mean()
    assert .40<fraction<.97
    print(room.name,'clear sun area',f'{fraction:.1%}')


def verify():
    s = Atlas(VMap(STOCK))
    tf = HERE/'tf'
    assert read('hide')==sorted(i for room in ROOMS for i in room.red+room.blu)
    assert read('apertures')==[room.cut(k) for room in ROOMS for k in (1,-1)]
    cast = np.load(HERE/'casters.npy',allow_pickle=False)
    assert np.array_equal(cast,casters())
    normal = np.cross(cast[:,1]-cast[:,0],cast[:,2]-cast[:,0])
    assert np.linalg.norm(normal,axis=-1).min()>.01
    for room,(stem,p,ang,lo,hi) in zip(ROOMS,read('props'),strict=True):
        assert stem=='pq_'+room.name and p==list(room.origin) and ang==[0,-90,0]
        parts = list(panels(room))
        verify_opening(room,parts)
        for k in (1,-1):
            verify_fit(s,room,k,parts)
            box = (np.array([lo,hi])+p)*[k,k,1]
            assert prop_leaves(s.v,box.min(0),box.max(0))
        base = 'models/greenline/'+stem
        check_mdl(base+'.mdl',lambda k:(tf/k).read_bytes(),lambda k:(tf/k).is_file())
        assert not (tf/(base+'.phy')).exists()
        raw = (tf/(base+'.vvd')).read_bytes()
        vvd = np.frombuffer(raw,'<f4',12*word(raw,16),word(raw,56)).reshape(-1,12)
        assert np.isfinite(vvd[:,4:]).all()
        points = vvd[:,[5,4,6]]*[1.,-1.,1.]
        assert ((points>=lo)&(points<=hi)).all()
        expected = np.concatenate([grid.reshape(-1,3) for _,grid,_ in parts])
        assert cKDTree(expected).query(points+p)[0].max()<.002
        assert cKDTree(points+p).query(expected)[0].max()<.002
        for name,_,uv in parts:
            assert name.startswith('pq_') and uv.min()>=0 and uv.max()<=1
    for f in (tf/'materials/models/greenline').glob('pq_*.vtf'):
        check_vtf(f.read_bytes(),f.name)
    print(f'4 sealed roof lights across 16 stock ceiling faces, {len(cast)} opaque triangles')


if __name__=='__main__':
    verify()
