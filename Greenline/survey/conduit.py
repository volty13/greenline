"""Glazed ivory service lines. Original swept tubes, ferrules and slip joints.

The paths follow only Process F12's nonsolid hanging utility runs. Each model
uses the local up axis of its installed rotation for the reflected skylight.
"""
import math
import numpy as np
from mesh import Mesh
from textiles import MODEL, uv, vtf, write_vmt
from fittings import X, Y, Z, smd

PEARL = 'sp_pearl'
UP = {'ceiling': Z, 'inverse': -Z, 'riser': X, 'fall': -X}


def pearl():
    u, v = uv(256, 64)
    colors = 255*u[...,None] + (v[...,None]-.50) * np.array([3., 6., -19.])
    key = MODEL + PEARL
    vtf(key, colors, clamp=True, mip=False)
    write_vmt(key, 'UnlitGeneric', {
        '$basetexture': key, '$model': 1, '$nocull': 1,
        '$color2': '[1.105 1.105 1.10]',
    })


def variant(model, prop):
    pitch,yaw,roll = np.deg2rad(prop[3:6])
    vertical = np.array([-np.sin(pitch), np.cos(pitch)*np.sin(roll), np.cos(pitch)*np.cos(roll)])
    label = next(k for k,a in UP.items() if np.linalg.norm(vertical - a) < .002)
    return 'sp_line_' + model.removeprefix('3pipe_') + '_' + label


def _route(kind, h):
    if kind == 'turn_in':
        return [(10,0,h),(10,-10,h),(0,-10,h)],10.,Z
    if kind == 'turn_90':
        return [(-32,0,-16+h),(16-h,0,-16+h),(16-h,0,32)],13.,Y
    if kind == 'jog_64':
        return [(-32,0,-16+h),(-h,0,-16+h),(-h,0,16+h),(32,0,16+h)],9.,Y
    assert kind.startswith('straight_')
    r = int(kind.split('_')[1])*.5
    return [(-r,0,h),(r,0,h)],0.,Y


def _path(corners, r):
    """Round orthogonal corners with tangent-continuous quarter circles."""
    p = np.asarray(corners, float)
    t = np.diff(p,axis=0)
    t /= np.linalg.norm(t,axis=1,keepdims=True)
    samples = [(p[0],t[0])]
    for i,c in enumerate(p[1:-1]):
        a,b = t[i:i+2]
        center = c - r*a + r*b
        for theta in np.linspace(0, math.pi*.5, 9):
            s,co = math.sin(theta), math.cos(theta)
            point = center + r*(s*a-co*b)
            if np.linalg.norm(point - samples[-1][0]) > .01:
                samples.append((point,co*a+s*b))
    if np.linalg.norm(samples[-1][0]-p[-1]) > .01:
        samples.append((p[-1],t[-1]))
    path, tangent = (np.array(a) for a in zip(*samples))
    station = np.r_[0.,np.linalg.norm(np.diff(path,axis=0),axis=-1).cumsum()]
    return path, tangent, station


def _sweep(m, kind, h, up):
    corners,r,binormal = _route(kind,h)
    points, axes, station = _path(corners, r)
    length = station[-1]
    joints = [0.,length]
    if kind == 'straight_256':
        joints.append(128.)
    # Each fitted joint has a narrow shadow gap, two specular edges and a
    # feathered contact shadow. Match the diameters across adjoining pieces.
    stops = [0., .20, .42, 1.24, 1.55, 1.83, 2.25, 3.45]
    radii = [4.27, 4.27, 4.62, 4.62, 4.37, 3.88, 3.88, 3.88]
    glow =  [.56, .65, .95, .88, 1.01, .66, .91, 1.]
    samples = {round(float(v),5) for v in station}
    for joint in joints:
        for d in stops:
            samples.update(round(float(a),5) for a in [joint-d,joint+d] if 0<=a<=length)
    s = np.asarray(sorted(samples))
    d = np.min(np.abs(s[:,None]-np.asarray(joints)),axis=1)
    radius = np.r_[.045, np.interp(d,stops,radii), .045]
    gain = np.r_[.48, np.interp(d,stops,glow), .48]
    s = np.r_[0., s, length]
    center = np.stack([np.interp(s,station,p) for p in points.T],axis=-1)
    axis = np.stack([np.interp(s,station,p) for p in axes.T],axis=-1)
    axis /= np.linalg.norm(axis,axis=1,keepdims=True)
    angle = np.linspace(0, 2*math.pi, 13)[None,:,None]
    radial = np.cos(angle)*binormal + np.sin(angle)*np.cross(axis,binormal)[:,None,:]
    xyz = center[:,None,:] + radius[:,None,None]*radial
    height = radial@up
    facing = np.abs(radial@Y)
    # White enamel with a dark underside and a narrow, bright sky reflection.
    reflect = np.abs(radial@np.cross(axis,binormal)[0])
    spec = np.exp(-((reflect-.54)/.135)**2)
    tone = .65 + .262*facing**.57 + .138*height + .135*spec
    # Increase shade on the bottom two tubes relative to their neighbours.
    if abs(up[2]) > .99:
        tone += .022*up[2]*h/12.
    tex = np.stack((np.clip(tone*gain[:,None], .03, .994),
                    np.clip(.62-.20*height, .1, .95)), axis=-1)
    m.grid(PEARL, smd(xyz), tex, loop=True)


def conduit(name):
    kind, label = name.removeprefix('sp_line_').rsplit('_',1)
    m = Mesh(name)
    for h in (-12.,0.,12.):
        _sweep(m,kind,h,UP[label])
    return m


def verify_runs(models, props):
    """Check all three tube centers and tangents against adjacent fittings."""
    from scipy.spatial import cKDTree
    from scipy.spatial.transform import Rotation
    ends, directions = [], []
    for i, name in models.items():
        if not name.startswith('sp_line_'):
            continue
        p = props[i]
        kind = name.removeprefix('sp_line_').rsplit('_',1)[0]
        pose = Rotation.from_euler('ZYX',[p[4],p[3],p[5]],degrees=True)
        for h in (-12.,0.,12.):
            corners,r,binormal = _route(kind,h)
            path, axes, stations = _path(corners,r)
            ends.extend(pose.apply(path[[0,-1]])+p[:3])
            directions.extend(pose.apply([-axes[0],axes[-1]]))
    tree = cKDTree(ends)
    distance, neighbor = tree.query(ends,k=2)
    # Two original joins per map have a ~0.067 unit offset. Forty bundles
    # intentionally terminate against walls or service panels.
    connected = distance[:,1] < .1
    assert len(ends) == 1068 and int(connected.sum()) == 948
    directions = np.asarray(directions)
    # Exact coincidences may sort either the originating or the matching
    # control point first, depending on KD-tree traversal order.
    mate = np.where(neighbor[:,0] == np.arange(len(ends)), neighbor[:,1], neighbor[:,0])
    error = directions[connected]+directions[mate[connected]]
    assert np.max(np.abs(error)) < .01
    print('Checked 474 tube connections across both rooms')
