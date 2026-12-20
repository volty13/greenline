"""Fit short grass tufts to the foot of the four playable limestone boulders.

Run from Greenline/midground after building midprops, using the kit's Python.
Each planting is a small non-solid static model. Lighting and silhouette are
computed separately on the two flanks. The lawn can also be used on its own.
"""
import json
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if Path.cwd() != HERE:
    raise RuntimeError('Run from Greenline/midground')
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / 'kit')]
import ground
from mid.daylight import terrain, geometry, SUN
from room import Atlas, VMap
from props import prop_leaves
from mesh import Mesh, vertex, compile_one
from textiles import vtf, write_vmt, uv, MODEL, sm


NAME = 'mg_fescue'


def pigment():
    """Horizontal axis is sun exposure. Vertical axis is height on the blade."""
    sun, t = uv(128, 128)
    def blade(a, b, c):
        rise = sm(0., .62, t)[..., None]
        tip = sm(.48, 1., t)[..., None]
        return (a + rise*(np.subtract(b, a)))*(1-tip) + tip*c
    cold = blade([26, 40, 12], [57, 91, 18], [100, 134, 31])
    warm = blade([63, 81, 13], [169, 197, 25], [224, 232, 68])
    color = cold + (warm-cold)*sun[..., None]
    key = MODEL + NAME
    vtf(key, color, clamp=True, mip=False)
    write_vmt(key, 'UnlitGeneric', {'$basetexture': key, '$model': 1, '$nocull': 1})


def heightmap(tris, lo, width, step=1., maximum=True):
    """Orthographic height bound over triangles, sampled on a regular grid."""
    h = np.full((width, width), -np.inf if maximum else np.inf, 'f')
    reduce = np.maximum if maximum else np.minimum
    q = np.asarray(tris, 'f').copy()
    q[:, :, :2] = (q[:, :, :2] - lo) / step
    keep = ((q[:, :, :2].min(1) < width) & (q[:, :, :2].max(1) >= 0)).all(axis=1)
    for tri in q[keep]:
        a, b, c = tri
        b, c = b-a, c-a
        det = b[0]*c[1] - b[1]*c[0]
        if abs(det) < 1.e-5:
            continue
        x0, y0 = np.clip(np.floor(tri[:, :2].min(0)).astype(int), 0, width-1)
        x1, y1 = np.clip(np.ceil(tri[:, :2].max(0)).astype(int), 0, width-1) + 1
        x = np.arange(x0, x1, dtype='f')[None, :] - a[0]
        y = np.arange(y0, y1, dtype='f')[:, None] - a[1]
        u, v = (x*c[1] - y*c[0])/det, (b[0]*y - b[1]*x)/det
        ok = (u >= -1.e-5) & (v >= -1.e-5) & (u+v <= 1.00001)
        z = a[2] + u*b[2] + v*c[2]
        chunk = h[y0:y1, x0:x1]
        chunk[ok] = reduce(z[ok], chunk[ok])
    return h


def terrain_bound(s):
    # Include both diagonals in each cell. The lower bound catches roots even
    # when the Source displacement renderer chooses the other triangulation.
    triangles = []
    for i in ground.COURT:
        grid = terrain(s, i)
        v = np.stack((grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]), axis=2)
        triangles.extend(v[:, :, tri, :].reshape(-1, 3, 3)
                         for tri in ([0, 1, 2], [0, 2, 3], [0, 1, 3], [1, 2, 3]))
    return np.concatenate(triangles)


def solar_projection(casters, points):
    # Cast parallel rays in the same direction as the outdoor light baker.
    basis = SUN[:2] / SUN[2]
    tri = casters.copy()
    tri[..., :2] -= tri[..., 2:3]*basis
    low = points[:, :2].min(0)-240
    proj = points[:, :2] - (points[:, 2:3]-550)*basis
    tri[..., :2] += 550*basis
    z = heightmap(tri, low, 1024)
    mask = np.zeros(len(points), 'f')
    for value in (448, 480, 512, 544):
        visible = ndimage.gaussian_filter((z < value+10).astype('f'), 4)
        chosen = np.clip(np.round((points[:, 2]-448)/32), 0, 3) == (value-448)/32
        if np.any(chosen):
            mask[chosen] = ndimage.map_coordinates(visible, (proj[chosen]-low).T[::-1], order=1)
    return mask


def planting(s, boulder, land, casters, p, num):
    seed = np.random.default_rng(1281 + num)
    step = 2.
    lo = p[:2] - 232.
    zlo = heightmap(land, lo, 232, step, maximum=False)
    zhi = heightmap(land, lo, 232, step)
    rock = heightmap(boulder, lo, 232, step)
    dist = ndimage.distance_transform_edt(rock < zlo)*step
    y, x = np.indices(dist.shape, dtype='f')*step
    y += lo[1]
    x += lo[0]
    direction = np.sign(p[1])
    edge = ground.bed_distance(x*direction, y*direction)
    fit = np.isfinite(zlo) & (zhi-zlo < 3.2) & (edge < -8.) & (dist >= 2.) & (dist < 42.)
    # Smaller isolated tufts fade into mown turf. Uneven placement avoids a
    # perfectly circular outline even along long planar facets of a boulder.
    patches = ground.field(fit.shape, 7, 1000 + num)
    density = np.exp(-dist/12.) * np.clip(.62 + .5*patches, 0, 1) * fit
    count = min(204, int(density.sum()*.3))
    density = density.reshape(-1)
    pick = seed.choice(len(density), count, replace=False, p=density/density.sum())
    points = np.column_stack((x.ravel()[pick], y.ravel()[pick], zlo.ravel()[pick]))
    exposure = solar_projection(casters, points)
    assert np.isfinite(points).all() and len(points) > 40
    mesh = Mesh('mg_tufts_'+str(num))
    for origin, d, sun in zip(points-p, dist.ravel()[pick], exposure):
        h = seed.uniform(5., 10.)*(.60+.56*np.exp(-d/21.))
        fill = .13 + .63*sun - .13*np.exp(-d/11.) + seed.uniform(-.13, .13)
        count = seed.integers(8, 14)
        for i in range(count):
            theta = np.pi*2*(i/count + seed.uniform(-.062, .062))
            tangent = np.array([np.cos(theta), np.sin(theta), 0.])
            angle = theta + seed.uniform(-1.3, 1.3)
            right = np.array([-np.sin(angle), np.cos(angle), 0.])
            radius = seed.uniform(0., 2.8)
            root = origin + tangent*radius - [0., 0., 3.0]
            top = root + tangent*(1.9 + radius*.64 + seed.uniform(-1., 1.))
            top += [1.3, -.35, 3.+h*seed.uniform(.66, 1.2)-radius*.49]
            bend = root*.46 + top*.54 - tangent*seed.uniform(.25, 1.18)
            half = right*seed.uniform(.43, .81)
            leaf = np.stack((root-half, root+half, bend-half*.61, bend+half*.61, top))
            # Convert Source coordinates to the local SMD frame.
            leaf = leaf[:, [1, 0, 2]]*[1., -1., 1.]
            mesh.pos.extend(leaf)
            shade = np.clip(fill+seed.uniform(-.14, .14), .02, .93)
            tone = [(shade, 0.), (shade, 0.), (shade, .45),
                    (shade+.06, .45), (shade, seed.uniform(.73, 1.))]
            verts = [vertex(v, (0., 0., 1.), uv) for v, uv in zip(leaf, tone)]
            for a, b, c in ((0, 1, 2), (2, 1, 3), (2, 3, 4)):
                mesh.tri.append(NAME+'\n'+verts[a]+verts[b]+verts[c])
    print(num, len(points), 'tufts,', len(mesh.tri), 'triangles, direct light', exposure.mean().round(3))
    return mesh


def build():
    shutil.copyfile(ROOT/'kit/gameinfo.txt', HERE/'tf/gameinfo.txt')
    v = VMap()
    s = Atlas(v)
    land = terrain_bound(s)
    cast = geometry(s, {})
    pigment()
    rocks = np.load(ROOT/'midprops/casters.npy', allow_pickle=False)[:1172]
    centers = json.loads((ROOT/'midprops/unique.json').read_text())
    entries = []
    for tri, ref in zip(np.split(rocks, [388, 776, 974]), centers[:4]):
        assert ref[0].startswith('mp_karst_')
        origin = np.asarray(ref[1])
        assert np.linalg.norm(tri.mean((0, 1))[:2] - origin[:2]) < 100
        m = planting(s, tri, land, cast, origin, int(ref[0].split('_')[-1]))
        m.finish()
        compile_one(m.name)
        binary = (HERE/'tf/models/greenline'/(m.name+'.mdl')).read_bytes()
        bounds = np.array(struct.unpack_from('<6f', binary, 104)).reshape(2, 3)
        assert prop_leaves(v, bounds[0]+origin, bounds[1]+origin)
        entries.append([m.name, origin.tolist(), [0., 0., 0.], *bounds.tolist()])
    (HERE/'unique.json').write_text(json.dumps(entries, indent=2)+'\n')


if __name__ == '__main__':
    build()
