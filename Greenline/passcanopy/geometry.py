"""Visible architecture and the matching solar occluders for the passage bake."""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from layout import HERE, ROOFS, TOP

FRAME = 'pv_porcelain'
SKY = 'pv_cirrus'


def bounds(roof):
    a,b,c,d = np.asarray([r for _,_,r in roof.faces]).T
    return np.array([a.min(),b.min()]),np.array([c.max(),d.max()])


def contains(rect,x,y):
    a,b,c,d = rect
    return a<x<c and b<y<d


def pitched_height(y):
    """Match the 5 in 17 gradient of the original shutter hall ceiling."""
    return 832.-(y-2320.)*5./17.


def upper(roof,sleeve=False):
    # The west wall cuts a 64 by 56 chamfer across this room. Build the
    # deck as trapezoids so no extra surface appears beyond the exterior.
    low,high = bounds(roof)
    if sleeve:
        strips = [(2112,2296,2688,2688,2872,2872)]
    else:
        strips = [(2112,2128,2408,2408,2464,2464),
                  (2112,2128,2464,2464,2672,2672),
                  (2112,2128,2672,2672,2688,2688),
                  (2128,2240,2408,2408,2464,2464),
                  (2240,2268,2408,2440,2464,2464),
                  (2128,2268,2672,2672,2688,2688),
                  (2268,2296,2440,2472,2464,2496),
                  (2268,2296,2464,2496,2672,2672),
                  (2268,2296,2672,2672,2688,2688)]
    for y0,y1,a,b,c,d in strips:
        xy = np.array([[[b,y1],[d,y1]],[[a,y0],[c,y0]]])
        xyz = np.dstack((xy,np.full((2,2),roof.z)))
        yield 'pv_deck_upper',xyz,(xy-low)/(high-low)


def deck(roof):
    # The grate stair and the supply landing share a stock brush face.
    # Subdivide their union once, including all aperture and roof edge cuts.
    if roof.name=='upper':
        yield from upper(roof)
        return
    xy = np.array([r for _,_,r in roof.faces]+[well.xy for well in roof.wells])
    low,high = bounds(roof)
    x,y = [np.unique(q) for q in xy.reshape(-1,2).T]
    for a,c in zip(x,x[1:]):
        for b,d in zip(y,y[1:]):
            px,py = (a+c)/2,(b+d)/2
            if not any(contains(r,px,py) for _,_,r in roof.faces):
                continue
            if any(contains(w.xy,px,py) for w in roof.wells):
                continue
            xy = np.array([[[a,d],[c,d]],[[a,b],[c,b]]])
            h = pitched_height(xy[...,1]) if roof.name=='flank' else np.full((2,2),roof.z)
            xyz = np.dstack((xy,h))
            yield 'pv_deck_'+roof.name,xyz,(xy-low)/(high-low)


def metal(xyz,gain):
    # Intensity follows the folded metal section. One unlit colour ramp
    # preserves the small rolled highlights through the model's mip levels.
    uv = np.zeros(xyz.shape[:2]+(2,))
    uv[...,0] = gain
    uv[...,1] = .5
    return FRAME,xyz,uv


def shaft(well,z):
    # Continuous mitred corners. The lower flange covers the cut edge and
    # terminates above the ceiling, leaving a narrow shadow gap underneath.
    a,b,c,d = well.xy
    profile = np.array([
        (-8.25,.80,.23),(-8.25,-.61,.21),(-8.02,-.88,.41),
        (-7.43,-.88,.28),(-7.43,-1.47,.66),(-6.75,-2.14,.86),
        (-1.52,-2.14,.71),(-.54,-1.93,.77),(.35,-1.04,.89),
        (.35,.02,.66),(.35,1.30,.76),(1.72,15.10,.88),
        (2.43,18.25,.90),(2.73,18.64,.98),(3.36,18.64,.86),
        (3.36,19.12,.42),(3.09,19.37,.33),(3.09,20.13,.37),
        (3.58,20.23,.57),(4.30,20.23,.79),(4.72,20.71,.86),
        (4.72,23.64,.73),(4.21,24.09,.92),(3.68,24.09,.67),
        (3.68,25.17,.54),(3.68,TOP,.87)])
    t,h,gain = profile.T
    perimeter = np.stack([
        np.column_stack((x,y,h+z)) for x,y in (
            (a+t,b+t),(c-t,b+t),(c-t,d-t),(a+t,d-t),(a+t,b+t))
    ],axis=1)
    if well.name=='flank':
        # Fold the lower flange along the roof pitch. The head and all
        # the glazing bars stay level, giving the low side a deep reveal.
        edge = h<=1.30
        perimeter[edge,:,2] += pitched_height(perimeter[edge,:,1])-z
    for i,light in enumerate((1.015,.90,.93,1.04)):
        gain_side = np.where(h>1,gain*light,gain)
        yield metal(perimeter[:,i:i+2],gain_side[:,None])


def rib(start,end,z):
    # The two ends enter the jambs. A taper below the web keeps the
    # silhouette slim from player height without erasing its side at angles.
    start,end = np.array(start),np.array(end)
    tangent = (end-start)/np.linalg.norm(end-start)
    side = np.array([-tangent[1],tangent[0]])
    profile = np.array([
        (-2.70,29.24,.72),(-2.70,26.80,.84),(-1.92,26.58,.65),
        (-1.92,19.60,.79),(-2.48,19.23,.88),(-2.48,17.92,.93),
        (-2.08,17.40,.77),(2.08,17.40,.73),(2.48,17.92,.91),
        (2.48,19.23,.84),(1.92,19.60,.60),(1.92,26.58,.73),
        (2.70,26.80,.70),(2.70,29.24,.63),(-2.70,29.24,.72)])
    offset,h,g = profile.T
    axis = np.stack((start+.62*tangent,end-.62*tangent))
    xy = axis[None,:,:]+offset[:,None,None]*side
    xyz = np.dstack((xy,np.broadcast_to((h+z)[:,None],xy.shape[:2])))
    yield metal(xyz,g[:,None])


def sky(well,z):
    # A continuous plate above the top gasket supports oblique views from
    # either team. This is the only non-occluding part of the assembly.
    a,b,c,d = well.xy
    xy = np.array([[[a,d],[c,d]],[[a,b],[c,b]]],float)
    xyz = np.dstack((xy,np.full((2,2),z+TOP-.07)))
    # Underlying cloudscape is shared, but each hall has a different view.
    center = {'stair':(.34,.50),'landing':(.72,.67),'loft':(.30,.81),
              'bridge':(.51,.68),'lobby':(.78,.515),'upper':(.68,.12),
              'flank':(.72,.72)}[well.name]
    return SKY,xyz,center+(xy-[(a+c)/2,(b+d)/2])/880.


def panels(roof):
    yield from deck(roof)
    for well in roof.wells:
        yield from shaft(well,roof.z)
        for start,end in well.ribs():
            yield from rib(start,end,roof.z)
        yield sky(well,roof.z)


def casters():
    out = []
    for roof in ROOFS:
        for name,p,_ in panels(roof):
            if name==SKY:
                continue
            a,b,c,d = p[:-1,:-1],p[:-1,1:],p[1:,1:],p[1:,:-1]
            for tri in ((a,b,c),(c,d,a)):
                out.extend(np.stack(tri,axis=-2).reshape(-1,3,3))
    red = np.array(out,'f')
    hall = next(r for r in ROOFS if r.name=='upper')
    _,panel,_ = next(upper(hall,True))
    patch = panel.reshape(-1,3)[[[0,1,3],[3,2,0]]]
    return np.concatenate([red,red*np.array([-1,-1,1],'f'),patch.astype('f')])


if __name__=='__main__':
    triangles = casters()
    np.save(HERE/'casters.npy',triangles,allow_pickle=False)
    print(len(triangles),'triangles')
