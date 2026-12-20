"""Place the existing opal corridor fittings in Process F12's spawn rooms.

Run from Greenline with kit/python-portable/python.exe -B spawnlight/build.py.
Only the manifests here are regenerated. The models live in passlights/tf.
"""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
LAMPS = BASE/'passlights'
sys.path[:0] = [str(BASE), str(BASE/'kit')]

from occlusion.fittings import model, place
from props import PROP, prop_leaves
from room import Atlas, VMap
from validation.assets import check_mdl


# Room, diffuser, centre of bezel, output, half-power radius, ceiling faces.
# The two low exit bays are bookends. Only one luminaire sits over the
# console between the pipes. Leave the pitched skylight entirely clear.
# All slots run along Y. The last two sit in the forward and advanced rooms.
SITES = (
    ('home', 'pl_disc', (4362, 832, 752), .88, 140, (5961, 9859)),
    ('home', 'pl_disc', (4362, 1728, 752), .88, 140, (5864, 10844)),
    ('home', 'pl_slot', (4400, 1280, 928), 1.17, 194, (5857, 10803)),
    ('home', 'pl_slot', (4936, 1280, 736), .98, 148, (5846, 10845)),
    ('forward', 'pl_slot', (2304, 3016, 868), .88, 140, (6131, 10304)),
    ('advanced', 'pl_slot', (1120, -496, 796), 1.04, 175, (8446, 8291)),
)

ROOMS = (
    ((4244, 640, 576), (5056, 1920, 928)),
    ((2080, 2704, 680), (2400, 3136, 868)),
    ((880, -672, 552), (1216, -320, 796)),
)


def inside(points):
    p = np.asarray(points)
    p = np.where(p[:, :1] < 0, p*[-1, -1, 1], p)
    return np.logical_or.reduce([((p >= a) & (p <= b)).all(axis=1) for a, b in ROOMS])


def read(directory, name):
    return json.loads((directory/(name+'.json')).read_text())


def retire(s):
    v = s.v
    version, names, _, n, data = v.parse_props()
    assert version == 10 and n*PROP.size == len(data)
    props = list(PROP.iter_unpack(data))
    positions = np.array([p[:3] for p in props])
    ids = [int(i) for i in np.flatnonzero(inside(positions)) if 'light' in names[props[i][6]]]
    assert set(ids) == {382, 391, 739, *range(400, 404), *range(413, 425),
                        *range(482, 501), *range(594, 598), *range(824, 828)}
    assert all(props[i][9] == 0 for i in ids)
    assert not set(ids).intersection(map(int, read(LAMPS, 'replacements')))

    # Match decorative beams to their fixtures, including both ends of each
    # advanced-room fluorescent. Leave baked lights and gameplay entities alone.
    effects = {'point_spotlight': [], 'env_lightglow': []}
    for i, ent in enumerate(v.ents):
        kind = ent['classname']
        if kind not in effects:
            continue
        p = np.fromstring(ent['origin'], sep=' ')
        near = np.linalg.norm(positions[ids]-p, axis=1).min() < 28.
        assert bool(near) == bool(inside(p[None])[0]), (i, p)
        if near:
            effects[kind].append(i)
    spots = effects['point_spotlight']
    glows = effects['env_lightglow']
    assert len(spots) == 16 and {77, 79, 99, 101} <= set(spots) and not glows
    assert not set(spots).intersection(read(LAMPS, 'spot'))
    assert all(v.ents[i]['spawnflags'] == '3' for i in spots)

    # BLU forward has two world faces where RED has func_illusionary strips.
    strips = np.flatnonzero(inside(s.c) & (s.skins == 'blue003')).tolist()
    assert set(strips) == {10327, 10328, 12925, 12926, *range(11965, 11971),
                           *range(11976, 11982)}
    return dict(replacements=dict.fromkeys(ids, 'hide'), spot=spots, glow=glows, hide=strips)


def check_mount(s, face, center, half, hidden):
    """Require the complete fixture footprint to fit a horizontal ceiling."""
    poly = s.xyz[face] - center
    assert np.allclose(s.v.norm[face], (0., 0., -1.)) and np.max(abs(poly[:, 2])) < .01
    corners = np.array([[-1,-1], [-1,1], [1,-1], [1,1]]) * (half+.15)
    edge = np.roll(poly, -1, axis=0)-poly
    delta = corners[:, None, :] - poly[:, :2]
    cross = delta[..., 0]*edge[:, 1]-delta[..., 1]*edge[:, 0]
    assert (cross <= .01).all() or (cross >= -.01).all(), (face, center)
    # Reserve eight units under the fitting and check against visible BSP
    # faces on either side of the mount, except the retired light strips.
    a = center-np.r_[half, 8.]
    b = center+np.r_[half, .4]
    overlap = ((s.lo < b) & (s.hi > a)).all(axis=1)
    others = [int(i) for i in np.flatnonzero(overlap) if i != face and i not in hidden
              and not s.skins[i].startswith('tools')]
    assert not others, (center, others)


def layout(s, hidden):
    tf = LAMPS/'tf'
    templates = read(LAMPS, 'props')
    geometry = {}
    props, emit = [], []
    for _, name, origin, power, radius, support in SITES:
        slot = name == 'pl_slot'
        angles = [0, 0 if slot else -90, 0]
        lo, hi = next(t[3:] for t in templates if t[0] == name and t[2] == angles)
        if name not in geometry:
            file = 'models/greenline/'+name+'.mdl'
            check_mdl(file, lambda p: (tf/p).read_bytes(), lambda p: (tf/p).is_file())
            assert not (tf/file).with_suffix('.phy').exists()
            geometry[name] = place(model(tf/file), [0, 0, 0], angles).reshape(-1, 3)
        p = geometry[name]
        assert np.all(p >= lo) and np.all(p <= hi)
        assert np.allclose([p[:, 2].min(), p[:, 2].max()], [-2.05, .40], atol=.001)
        half = np.abs(p[:, :2]).max(axis=0)
        props.append([name, list(origin), angles, lo, hi])
        for sign, face in zip((1, -1), support):
            flip = np.array([sign, sign, 1])
            center = origin*flip
            check_mount(s, face, center, half, hidden)
            box = np.sort((np.array([lo, hi])+origin)*flip, axis=0)
            assert prop_leaves(s.v, *box), center
            emit.append([(center-[0., 0., 4.25]).tolist(), [0, sign*45 if slot else 0, 0],
                         power, radius])
    return dict(props=props, unique=[], emit=emit)


if __name__ == '__main__':
    s = Atlas(VMap(BASE/'build/passages/stock.bsp'))
    files = retire(s)
    files.update(layout(s, files['hide']))
    for key, values in files.items():
        (HERE/(key+'.json')).write_text(json.dumps(values, indent=2)+'\n', encoding='utf8')
    print({key: len(values) for key, values in files.items()})
