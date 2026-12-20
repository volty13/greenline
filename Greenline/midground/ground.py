"""Outdoor finishes for the Process F12 courtyard, revision 106.

The two planted beds share one continuous painting per side of mid. Compute
texture coordinates from the world, not the face's local edge orientation.
Keep the original displacement meshes, normals, lightmap UVs and vertex alpha.

Regenerate with kit/python-portable/python.exe -B midground/ground.py.
"""
from pathlib import Path
import struct
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'kit'))
import textiles as tx


CENTRE = (278, 279, 280, 281, 282, 283, 284, 285, 5598, 5599, 5600)
BEVELS = (3473, 3474, 3475, 3478, 3479, 3480, 3481, 3482, 3483, 3487)
COURT = (10988, 10989, 11000, 11012, 11013, 11014, 11091, 11092, 11093, 11094)
MEADOW = (10983, 10984, 11004, 11005)
RIDGE = tuple(range(10971, 10983))


def select(s):
    keys = {i: 'mg_court' for i in COURT}
    keys.update({i: 'mg_stone' for i in CENTRE + BEVELS})
    keys.update({i: 'mg_meadow' for i in MEADOW})
    for i in RIDGE:
        keys[i] = 'mg_crag' if s.v.norm[i, 2] < .6 else 'mg_meadow'
    assert all(int(s.v.faces[i]['disp']) >= 0 and
               str(s.v.mats[i]).startswith('nature/blend')
               for i in COURT + MEADOW + RIDGE)
    assert all(s.v.norm[i, 2] > .85 and abs(s.hi[i, 2] - 480) < .01
               for i in CENTRE + BEVELS)
    return keys


def prune_details(blob):
    """Drop the old meadow sprites from the ten paved courtyard displacements.

    Process F12 dprp v4 has no model dictionary and six sprite definitions.
    Sprite order remains sorted by leaf. All records beyond the courtyard stay
    byte-identical, including the grasses behind its security fences. Neither of
    the map's two empty lighting-style arrays has per-instance references.
    """
    model_count, sprite_count = struct.unpack_from('<II', blob)
    if (model_count, sprite_count) != (0, 6):
        raise ValueError('Expected Process F12 revision 106 detail sprites')
    offset = 8 + 32*sprite_count
    count, = struct.unpack_from('<I', blob, offset)
    assert count == 18841 and len(blob) == offset + 4 + 52*count
    records = np.frombuffer(blob, 'u1', offset=offset+4).reshape(count, 52)
    x, y, z = np.ndarray((count, 3), '<f', blob, offset+4, strides=(52, 4)).T
    inside = (np.abs(x) <= 1024) & (np.abs(y) <= 1024) & (z > 440) & (z < 565)
    assert inside.sum() == 4603
    assert np.all(records[inside, 44] == 1) and np.all(records[inside, 32:37] == 0)
    keep = records[~inside]
    return blob[:offset] + struct.pack('<I', len(keep)) + keep.tobytes()


def specs():
    return {'mg_' + key: ('greenline/mg_' + key, w, h, rate, rate)
            for key, w, h, rate in (
                ('court', 4096, 2048, 2.),
                ('stone', 1024, 1024, 4.),
                ('crag', 512, 512, 1.),
                ('meadow', 1024, 1024, 2.))}


def axes(s, i, k, sw, sh):
    a = np.zeros((2, 4), dtype='f')
    if k == 'mg_crag':
        nx, ny, _ = s.v.norm[i]
        a[0, :2] = [-ny * sw, nx * sw]
        a[1, 2] = -sh
    elif k == 'mg_court':
        # A half turn around mid, never around a displacement's local pivot.
        # Both flanks have the same designed borders even across the x=0 seam.
        direction = 1 if s.c[i, 1] > 0 else -1
        a[0, 0] = direction * sw
        a[0, 3] = 1024 * sw
        a[1, 1] = direction * sh
    else:
        a[0, 0], a[1, 1] = sw, sh
    a[:, 3] += a[:, :3] @ s.pivot[i]
    return a


def pixels(arr):
    return np.clip(np.rint(arr), 0, 255).astype('u1')


def field(shape, period, seed, dy=None):
    """Seamless, low-frequency field on a torus, sampled at pixel centres."""
    h, w = shape
    dy = dy or period
    n, m = max(1, round(w / period)), max(1, round(h / dy))
    seeds = np.random.default_rng(seed).standard_normal((m, n), dtype='f')
    # Linear interpolation with smooth easing, no large coordinate volumes.
    def interpolate(a, length):
        x = (np.arange(length, dtype='f')+.5) * (a.shape[1]/length)
        i = x.astype('i')
        f = x - i.astype('f')
        f = f*f*(3-2*f)
        return a[:, i] * (1-f) + a[:, (i+1) % a.shape[1]] * f
    return interpolate(interpolate(seeds, w).T, h).T.copy()


def limestone():
    # Large buff slabs with a precise scored channel and a tiny chamfer.
    shape = 1024, 1024
    x = (np.arange(shape[1], dtype='f')+.5) / 4.
    r = np.random.default_rng(411)
    dist = (x + 64) % 128 - 64
    grain = field(shape, 220, 111)*1.45 + field(shape, 48, 112)*1.25
    grain += field(shape, 16, 113)*1.14 + field(shape, 6, 114)*1.06
    grain += r.standard_normal(shape, dtype='f')*1.7
    # A few darker, washed-in flecks of fine aggregate.
    grain -= 9*tx.sm(1.6, 3.1, field(shape, 2, 115))
    grain -= 5*tx.sm(1.5, 3.0, field(shape, 4, 116))
    # A half-turn must sample exactly the same pores on the low bevels. This
    # keeps the shared stone continuous where the south lawn atlas rotates.
    grain = (grain + grain[::-1, ::-1]) * np.sqrt(np.float32(.5))
    def joint(d):
        return (-35.*tx.gauss(d/.54) - 5.*tx.gauss(d/1.94)
                + 8.*tx.gauss((np.abs(d)-.93)/.4))
    grain += joint(dist)[None, :] + joint(dist)[:, None]
    return pixels(grain[..., None] + np.array([211, 207, 198], 'f'))


def turf(shape, seed):
    """Short blades on broad gradients. Each blade has a root shadow, a
    lighter tip, and a slight curve that follows the cut of its local tuft.
    The tiling version at the distant fence also wraps individual blades.
    """
    h, w = shape
    rng = np.random.default_rng(seed)
    long = field(shape, 235, seed+1, 330)
    tint = field(shape, 137, seed+2) * 3.8 + field(shape, 33, seed+3) * 3.2
    value = long * 5.3 + field(shape, 68, seed+4, 90)*6.8
    value += field(shape, 23, seed+5)*8 + field(shape, 8, seed+6)*9.4
    value += field(shape, 3, seed+7)*9.2
    # Slight differences from one pass of the mower to the next.
    lines = np.arange(w, dtype='f') * (2*np.pi*round(w/384)/w)
    value += np.tanh(np.sin(lines)*5)[None, :]*2.8
    # Swirl the grain around local tufts. The same mass of leaves is visible
    # along a blade from its blue-green base to its sunlit yellow-green tip.
    local = field(shape, 30, seed+8)*.95 + field(shape, 13, seed+9)*.58
    blades = np.zeros(shape, 'f')
    for layer in range(3):
        n = h*w // 10
        x = rng.random(n, dtype='f') * w
        y = rng.random(n, dtype='f') * h
        a = local[y.astype('i') % h, x.astype('i') % w] + .72
        a += rng.standard_normal(n, dtype='f')*1.34
        length = rng.uniform(2.1, 6.4, n).astype('f')
        dx, dy = np.sin(a) * length, np.cos(a) * length
        bias = rng.standard_normal(n, dtype='f')*13
        for t in (0., .20, .40, .60, .80, 1.):
            u = (x + dx*t + dy*(t-t*t)*.46 + w).astype('i') % w
            v = (y + dy*t - dx*(t-t*t)*.46 + h).astype('i') % h
            blades[v, u] = bias + (t-.6)*32
    value += blades + rng.standard_normal(shape, dtype='f')*4.3
    c = np.empty((h, w, 3), 'f')
    c[..., 0] = (135 + value*1.14 + tint)*1.08
    c[..., 1] = (169 + value*.94 + tint*.2)*1.05
    c[..., 2] = (36 + value*.37 - tint*.33)*.86
    return pixels(c)


def bed_distance(x, y):
    # Signed distances to the two connected terraces around the boulders.
    # Follow the shallow bevel around the hut and open up a route along the
    # shutter. The west end continues through the chain-link fence.
    def bed(xa, ya, xb, yb, r):
        q = np.abs(x - .5*(xa+xb)) - (.5*(xb-xa)-r)
        p = np.abs(y - .5*(ya+yb)) - (.5*(yb-ya)-r)
        return np.hypot(np.maximum(q, 0), np.maximum(p, 0)) + np.minimum(np.maximum(q, p), 0) - r
    def merge(d1, d2, radius, elbow):
        f = np.maximum(0, radius - np.abs(d1-d2)) / radius
        return np.minimum(d1, d2) - np.where(elbow, f*f*radius*.25, 0)
    d = bed(-1100, 589, 648, 868, 29)
    d = merge(d, bed(218, 223, 648, 728, 32), 54, (x < 350) & (y > 460))
    d = merge(d, bed(-1100, 702, -407, 1120, 28), 56, (x > -530) & (y < 990))
    return d


def court(slabs, lawn):
    """A low perimeter curb makes the edge readable from the high camera.
    Shade the thin channel, expose the pale bevel, and soften the grass cut.
    """
    h, w, _ = lawn.shape
    tile = ((slabs[::2, ::2].astype('f') + slabs[1::2, ::2] +
             slabs[::2, 1::2] + slabs[1::2, 1::2]) * .25)
    data = np.empty_like(lawn)
    x = (np.arange(w, dtype='f')+.5)[None, :] / 2. - 1024
    r = np.random.default_rng(38)
    for y0 in range(0, h, 128):
        rows = slice(y0, y0+128)
        y = (np.arange(y0, y0+128, dtype='f')+.5)[:, None] / 2.
        d = bed_distance(x, y)
        pave = np.tile(tile[y0%512:y0%512+128], (1, w//512, 1))
        curb = tx.sm(-.75, .2, d) * tx.sm(11., 10., d)
        stone = np.array([227., 224., 215.], 'f')
        pave = tx.mix(pave, stone, .76*curb)
        pave += (8.*tx.gauss((d-9.0)/.72) - 49.*tx.gauss((d-10.7)/.63)
                 - 11.*tx.gauss((d-10.7)/1.52) - 21.*tx.gauss(d/1.8)
                 + r.standard_normal(d.shape, dtype='f') * 1.2*curb)[..., None]
        vegetation = lawn[rows].astype('f')
        vegetation *= (1 - .24*tx.gauss(d/1.8) - .08*tx.gauss(d/8))[..., None]
        cut = d + r.standard_normal(d.shape, dtype='f')*.32
        data[rows] = pixels(tx.mix(vegetation, pave, tx.sm(-.55, .28, cut)))
    return data


def crag():
    shape = (512, 512)
    d = field(shape, 155, 20)*4.4 + field(shape, 41, 22)*3.1
    d += field(shape, 12, 23)*2.65 + field(shape, 3, 24)*2.1
    d += field(shape, 51, 26, 4)*1.36
    return pixels(np.array([202, 195, 176], 'f') + d[..., None])


def generate():
    tx.MATROOT = HERE/'tf/materials'
    def emit(k, data, surface):
        name, w, h, _, _ = specs()['mg_'+k]
        assert data.shape == (h, w, 3)
        tx.vtf(name, data, clamp=k == 'court')
        tx.write_vmt(name, 'LightmappedGeneric', {'$basetexture': name, '$surfaceprop': surface})
        print(name, w, h, data.mean((0, 1)).round(2), flush=True)
    slab = limestone()
    emit('stone', slab, 'concrete')
    emit('crag', crag(), 'rock')
    emit('meadow', turf((1024, 1024), 450), 'grass')
    emit('court', court(slab, turf((2048, 4096), 570)), 'dirt')


if __name__ == '__main__':
    generate()
