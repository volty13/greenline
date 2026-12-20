"""Thin, non-solid enamel casings on the solid pipes beside Battlements.

The original steel and its collision stay in place. The frame uses local +X
out from the wall, +Y along it and +Z up. Its pivot lies on the wall at
z736, 93 units above the small landing.
"""
import math
import numpy as np
from mesh import Mesh
from fittings import X, Y, Z, block, cylinder, smd
from conduit import PEARL

NAME = 'sp_lobby_risers'
PIVOT = [2760., 2104., 736.]
LANDING = 643. - PIVOT[2]


def _jacket(m, y, top, thin=False, joint=None):
    """Turn a white jacket around a riser, sweeping into the upper elbow."""
    x = 9. if thin else 10.
    stops = [0., .24, .45, 1.85, 2.45, 2.81, 3.18, 4.12]
    widths = ([3.32, 3.32, 3.44, 3.44, 3.32, 3.10, 3.10, 3.10] if thin
              else [5.47, 5.47, 5.74, 5.74, 5.61, 4.66, 4.66, 4.66])
    levels = [.57, .67, .99, .90, 1.04, .65, .90, 1.]
    seams = [LANDING, top] if joint is None else [LANDING, joint, top]
    stations = {LANDING-.42}
    for z in seams:
        stations.update(z+sgn*t for sgn in (-1,1) for t in stops if LANDING<=z+sgn*t<=top)
    samples = []
    for z in sorted(stations):
        d = min(abs(z-q) for q in seams)
        samples.append(((x,y,z), Z, np.interp(d,stops,widths), np.interp(d,stops,levels)))
    if not thin:
        # A quarter turn meets the actual wall plane. A tiny increase in the
        # outer diameter clears the original elbow ferrules at each end.
        for a in np.linspace(0, math.pi*.5, 15)[1:]:
            c,s = math.cos(a),math.sin(a)
            d = min(a,math.pi*.5-a)*x
            width = max(5.47, np.interp(d,stops,widths))
            intensity = np.interp(d,stops,levels)
            samples.append(((x*c,y,top+x*s), c*Z-s*X, width, intensity))
    center,axis,width,level = map(np.asarray,zip(*samples))
    theta = np.linspace(0.,2*math.pi,17)[None,:,None]
    radial = np.cos(theta)*Y + np.sin(theta)*np.cross(Y,axis)[:,None,:]
    xyz = center[:,None,:] + width[:,None,None]*radial
    front, height = radial@X, radial@Z
    spec = np.exp(-((radial@Y-.54)/.135)**2)
    value = (.65+.262*np.abs(front)**.57+.138*height+.135*spec)*level[:,None]
    tex = np.stack((np.clip(value,.03,.994), np.clip(.62-.2*height,.1,.95)),axis=-1)
    m.grid(PEARL,smd(xyz),tex,loop=True)


def lobby_risers():
    m = Mesh(NAME)
    for y,top,joint in [(-40.,144.,16.),(9.,35.,None)]:
        # One unbroken triple run from the landing into the wall plate.
        block(m,-.25,1.14,y-19.35,y+19.35,top+3.46,top+16.54,207,.38)
        for h in (y-12.,y,y+12.):
            _jacket(m,h,top,joint=joint)
            cylinder(m,(0.,h,top+10.),X,[(1.09,5.97,.70),(1.60,5.95,.89),
                     (1.84,5.80,1.00),(1.91,5.10,.56)],paint=False,n=16)
    # The two light supply elbows of RED and BLU differ in elevation by
    # 8.75 units. A compact service box at their junction covers both poses.
    for h in (44.,51.):
        _jacket(m,h,5.25,thin=True)
    block(m,-.25,1.4,38.00,57.00,3.8,29.8,170,.40)
    block(m,1.23,12.77,39.13,55.87,5.11,28.59,214,.66)
    block(m,12.68,13.07,39.45,55.55,5.51,28.19,150,.22)
    block(m,12.99,13.82,39.23,55.77,5.21,28.49,228,.44)
    for h in (41.35,53.65):
        for z in (7.72,26.):
            cylinder(m,(13.80,h,z),X,[(0.,.51,.59),(.19,.51,.69),(.21,.02,.78)],
                     n=6,paint=False)
    return m


def location(points, props):
    ids = {844,845,846,847,1149,1150,1151,1152,1188,1189,1190,1191}
    assert all(props[i][9]==6 for i in ids)
    assert {abs(props[i][0]) for i in ids} == {2720.,2769.,2807.,2808.}
    assert {props[i][2] for i in (845,846)} == {742.25,751.}
    rotated = points[:,[1,0,2]]*[1,-1,1]
    return [NAME,PIVOT,[0,270,0],rotated.min(0).tolist(),rotated.max(0).tolist()]
