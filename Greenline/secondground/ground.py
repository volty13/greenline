"""Process F12 second courts. Render texture-only changes to the stock meshes.

Regenerate the VTF/VMTs with kit/python-portable/python.exe -B secondground/ground.py.
The lighting pass uses sample() to paint onto the exact same triangle mesh.
"""
from functools import lru_cache
from pathlib import Path
import struct
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'kit')]
from midground import ground as mid
import textiles as tx


# Audited against Process F12 revision 106, excluding all prior remaps. The
# raised control point owns its deck. Only the connecting runs are ours.
COURT = (
    10985, 11001, 11002, 11003, 11015, 11016, 11017, 11018,
)
CRAG = (
    10995, 10997, 11008, 11010, 11897, 11898, 11902, 11904,
)
APRON = (6186, 10342)
MEADOW = (
    5790, 5791, 5792, 5794, 6108, 6116, 6155, 6156, 6157, 6179, 6187, 6267, 6268, 9490,
    9497, 10338, 10339, 10340, 10341, 10354, 10943, 10960, 10961, 10962, 10990, 10991,
    10992, 10993, 10994, 10996, 10998, 10999, 11006, 11007, 11009, 11011, 11899, 11900, 11901,
    11903,
)
EDGE = (
    168, 169, 171, 172, 174, 176, 177, 178, 179, 180, 181, 182, 184, 185, 186, 187, 188, 189,
    192, 193, 610, 611, 617, 620, 630, 631, 634, 635, 948, 950, 955, 956, 2812, 2813, 2814,
    2815, 2816, 2817, 2818, 2819, 3171, 3172, 3178, 3180, 3186, 3187, 3221, 3222, 3228, 3231,
    3238, 3239, 3586, 3624, 3625, 3626, 3627, 3639, 3640, 3648, 3733, 3738, 3760, 3762, 3789,
    3791, 3792, 3793, 3807, 3889, 3891, 3920, 3921, 3956, 3958, 3978, 5122, 5123, 5124, 5125,
    5126, 5127, 5128, 5129, 5130, 5131,
)
STEPS = (
    173, 190, 371, 375, 404, 405, 607, 609, 614, 618, 621, 622, 629, 636, 701, 702, 703, 704,
    949, 951, 953, 954, 1033, 1034, 1084, 1085, 1345, 1346, 1347, 1351, 1352, 1353, 1360,
    1361, 1413, 1414, 1415, 1419, 1420, 1421, 1436, 1437, 1657, 1658, 1662, 1663, 1698, 1699,
    1700, 1701, 1813, 1814, 1815, 1816, 1826, 1827, 1828, 1829, 2212, 2213, 2630, 2631, 2632,
    2633, 2634, 2635, 2637, 2638, 2945, 2946, 2947, 2948, 2949, 2950, 2952, 2953, 3455, 3456,
    3457, 3458, 3459, 3460, 3463, 3464,
)
TRACK = (
    3622, 3623, 3638, 3718, 3739, 3761, 3790, 3794, 3890, 3957, 3968, 3985, 4579,
    4608,
)
PAVED = (
    170, 175, 183, 191, 368, 369, 370, 372, 373, 374, 376, 377, 378, 388, 389, 390, 391, 392,
    608, 612, 613, 615, 616, 619, 632, 633, 856, 857, 858, 859, 860, 861, 952, 1859, 1860,
    1861, 1862, 1863, 1864, 3198, 3199, 5447, 5448, 5465, 5466, 5467, 5468, 5469, 5470, 5576, 5577, 5578,
    5579, 5580, 5581, 5582, 5583, 5607, 5608, 5609, 5610, 6184, 6185, 6188, 6191, 6269, 7087,
    7088, 7652, 7657, 7659, 7864, 7865, 9160, 9161, 9482, 9485, 9486, 9944, 9946, 10169,
)


def select(s):
    groups = {'sg_court': COURT, 'mg_crag': CRAG, 'mg_meadow': MEADOW,
              'sg_edge': EDGE, 'sg_tread': STEPS, 'sg_track': TRACK, 'mg_stone': PAVED,
              'sg_apron': APRON}
    keys = {i: k for k, ids in groups.items() for i in ids}
    assert len(keys) == sum(map(len, groups.values())) == 323
    assert all(s.v.faces[i]['disp'] >= 0 and s.v.norm[i, 2] > .999 for i in COURT)
    assert all(s.v.norm[i, 2] > .74 and not s.model[i] for i in PAVED + STEPS + TRACK + EDGE + APRON)
    return keys


def specs():
    result = mid.specs()
    del result['mg_court']
    result.update(sg_edge=('greenline/gl_white', 256, 256, 4., 4.),
                  sg_apron=('greenline/sg_apron', 2048, 256, 2., 2.),
                  sg_tread=('greenline/sg_tread', 512, 64, 4., 4.),
                  sg_track=('greenline/sg_track', 1024, 1024, 2., 2.),
                  sg_court=('greenline/sg_court', 4096, 2048, 2., 2.))
    return result


def contours():
    """Lawn outlines in team-local XY. Control points are tangent to the
    adjoining straights, so the two main lanes continue along the ramp axes.
    A pair ends a line. Six values give the handles and end of a cubic."""
    return [
        # Western bank, between the tile threshold at choke and lower walk.
        [(390,1400), (595,1400), (595,1600),
         (595,1661, 684,1708, 765,1789),
         (804,1828),
         (885,1909, 879,1958, 830,2060),
         (795,2133, 728,2204, 637,2270),
         (520,2355), (390,2355)],
        # Opposite bank. The approach is straight and centered between
        # (x-y) = -1024 and -768 for its final run into the west incline.
        [(390,2680), (390,2600), (620,2480),
         (762,2406, 841,2343, 902,2190),
         (946,2080, 980,2004, 1036,2060),
         (1310,2334), (1325,2680)],
        # Boulders separating choke and the IT doorway.
        [(925,1400), (925,1600),
         (925,1693, 989,1798, 1102,1798),
         (1190,1798),
         (1340,1798, 1395,1760, 1395,1616),
         (1395,1400)],
        # Rock and ferns immediately right of the west ramp.
        [(1278,2278), (1310,2120),
         (1318,2080, 1314,2082, 1304,2072),
         (1170,1938),
         (1159,1927, 1172,1912, 1196,1912),
         (1354,1912),
         (1458,1912, 1508,1945, 1519,2028),
         (1525,2073, 1550,2066, 1572,2110),
         (1600,2300)],
        # Grass below the upper catwalk, between IT and lobby.
        [(1677,1400), (1677,1600),
         (1677,1706, 1733,1768, 1838,1768),
         (1944,1768, 2035,1698, 2035,1600),
         (2035,1400)],
        # Lobby side of east incline. (x-y) = 0 continues the outer rail.
        [(2301,1400), (2301,1600),
         (2301,1757, 2148,1818, 2017,1872),
         (1966,1893, 1913,1913, 1940,1940),
         (2272,2272), (2660,2272), (2660,1400)],
        # The inner edge follows the diagonal wall behind the pickup shelf.
        [(1640,2440), (1640,2110),
         (1640,2050, 1760,2016, 1792,2048),
         (2190,2446)],
    ]


def _outline(path):
    """Sample each contour, retaining the exact derivative for subpixel cuts."""
    pos, tang = [], []
    start = np.array(path[0])
    for step in path[1:] + [path[0]]:
        control = np.array(step).reshape(-1,2)
        end = control[-1]
        if np.array_equal(start,end):
            continue
        n = int(np.ceil(np.linalg.norm(np.diff(np.vstack((start, control)), axis=0), axis=1).sum()*1.5))
        t = np.arange(n)[:,None]/n
        a = 1.-t
        if len(control) == 1:
            xy = a*start + t*end
            d = np.broadcast_to(end-start,xy.shape)
        else:
            c, b, _ = control
            xy = a**3*start + 3*a*a*t*c + 3*a*t*t*b + t**3*end
            d = a*a*(c-start)+2*a*t*(b-c)+t*t*(end-b)
        pos.append(xy)
        tang.append(d)
        start = end
    p, v = np.vstack(pos), np.vstack(tang)
    orientation = np.sign(np.sum(p[:,0]*np.roll(p[:,1], -1)-p[:,1]*np.roll(p[:,0], -1)))
    normals = v[:,::-1]*[-orientation,orientation]
    return p, normals / np.linalg.norm(normals,axis=1,keepdims=True)


@lru_cache(maxsize=1)
def _lawn():
    """Only store a narrow signed-distance strip. Use the actual curve normals
    inside it rather than quantizing the joint to whole pixels on a mask."""
    from PIL import Image, ImageDraw
    from scipy.spatial import cKDTree
    from scipy.ndimage import distance_transform_edt
    mask = Image.new('L', (2049,1025))
    outlines = [_outline(path) for path in contours()]
    for p,_ in outlines:
        ImageDraw.Draw(mask).polygon((p-[512,1568]).ravel().tolist(), fill=1)
    grass = np.asarray(mask,dtype=bool)
    d = (distance_transform_edt(grass) - distance_transform_edt(~grass)).astype('f')
    y,x = np.nonzero(np.abs(d)<26.)
    samples = np.stack((x+512,y+1568),axis=1)
    points,normal = (np.vstack(v) for v in zip(*outlines))
    _,i = cKDTree(points).query(samples)
    d[y,x] = np.einsum('ij,ij->i', samples-points[i],normal[i])
    return d


def field_at(x, y):
    """Signed lawn clearance in team-canonical XY. Positive is grass."""
    from scipy.ndimage import map_coordinates
    x,y = np.broadcast_arrays(np.asarray(x),np.asarray(y))
    uv = np.stack((y.ravel()-1568, x.ravel()-512))
    return map_coordinates(_lawn(),uv,order=1,mode='nearest').reshape(x.shape)


def paving(x, y):
    d = field_at(x,y)
    rail = 0.
    taper = 0.
    for x0,wide in ((1200,-1), (1968,1)):
        run = ((x-x0)+(y-2096))*.70710678
        cross = ((x-x0)-(y-2096))*.70710678
        w = tx.sm(-238,-125,run)*tx.sm(230,150,run)*tx.sm(135,104,np.abs(cross))
        width = np.where(cross*wide > 0, np.float32(6.364), np.float32(5.657))
        taper += w*(11.25/width-1)
        rail += w
    return d, taper, rail



def prune_details(blob):
    """Filter the retired low meadow sprites. Preserve sorted leaf order."""
    models, sprites = struct.unpack_from('<II', blob)
    if (models, sprites) != (0, 6):
        raise ValueError('Expected Process F12 revision 106 dprp v4')
    offset = 8 + 32*sprites
    count, = struct.unpack_from('<I', blob, offset)
    assert len(blob) == offset + 4 + 52*count
    records = np.frombuffer(blob, 'u1', offset=offset+4).reshape(count, 52)
    x, y, z = np.ndarray((count, 3), '<f', blob, offset+4, strides=(52, 4)).T
    x, y = x*np.sign(y), np.abs(y)
    inside = (x > 520) & (x < 2410) & (y > 1560) & (y < 2580) & (z < 570)
    assert np.all(records[inside, 44] == 1) and np.all(records[inside, 32:37] == 0)
    keep = records[~inside]
    return blob[:offset] + struct.pack('<I', len(keep)) + keep.tobytes()


def axes(s, i, k, sw, sh):
    uv = np.zeros((2, 4), dtype='f')
    side = 1 if s.c[i, 1] > 0 else -1
    x, y = s.c[i, :2]*side
    if i in COURT:
        uv[0] = [side*sw, 0, 0, -512*sw]
        uv[1] = [0, side*sh, 0, -1568*sh]
    elif i in APRON:
        uv[0] = [side*sw, 0, 0, -1952*sw]
        uv[1] = [0, side*sh, 0, -2576*sh]
    elif i in CRAG:
        # A continuous running distance along the entire quarry wall.
        pts = np.array([[-384,3712], [640,3712], [1232,3200], [2096,3200], [2816,3584]])
        runs = np.diff(pts, axis=0)
        lengths = np.linalg.norm(runs, axis=1)
        j = np.searchsorted(pts[1:, 0], x)
        tangent = runs[j] / lengths[j]
        uv[0, :2] = tangent*sw*side
        uv[0, 3] = (lengths[:j].sum() - tangent @ pts[j])*sw
        uv[1, 2] = -sh
    elif i in STEPS:
        if x < 320:
            rise = (-1, 0)
        elif x < 720:
            rise = (0, -1)
        elif y > 2850:
            rise = (0, 1)
        else:
            rise = (1 if x < 1664 else -1, 1)
        asc = rise / np.linalg.norm(rise)
        t = s.xyz[i][:, :2] @ (asc*side)
        rate = 64 / np.ptp(t)
        uv[1, :2] = asc * side * rate
        uv[1, 3] = -t.min()*rate
        uv[0, :2] = np.array([asc[1], -asc[0]])*side*sw
    else:
        uv[0, 0], uv[1, 1] = side*sw, side*sh
    uv[:, 3] += uv[:, :3] @ s.pivot[i]
    return uv


def sample(s, i, grid):
    """Map the 2 px/HU court atlas to original world displacement triangles.

    Source assigns UVs to the base quad before pushing displacement vertices.
    The choke rises and moves forward up to 21 HU at its bottom trim. Sampling
    the displaced bounds directly there would create a visible lighting step.
    Pass in the raw world-space grid from mid.daylight.terrain, on either team.
    """
    assert i in COURT
    side = 1 if s.c[i, 1] > 0 else -1
    q = (s.xyz[i][:, :2] * side - [512, 1568]) * 2
    x0, y0 = np.rint(q.min(axis=0)).astype(int)
    x1, y1 = np.rint(q.max(axis=0)).astype(int)
    h, w = y1-y0, x1-x0
    assert 0 <= x0 < x1 <= 4096 and 0 <= y0 < y1 <= 2048
    step = len(grid)-1
    u = (np.arange(w,dtype='f')+.5)*(step/w)
    v = (np.arange(h,dtype='f')+.5)*(step/h)
    col, row = u.astype(int), v.astype(int)
    a = (u-col.astype('f'))[None, :]
    b = (v-row.astype('f'))[:, None]
    col, row = col[None, :], row[:, None]
    diag = (col+row) % 2 == 0
    ab = np.where(diag, np.minimum(a,b), np.maximum(0.,a+b-1.))
    coords = np.empty((h,w,3), 'f')
    for axis, g in enumerate(grid[::-1, ::-1].transpose(2, 0, 1)):
        coords[..., axis] = (g[row, col]*(1.-a-b+ab) + g[row, col+1]*(a-ab)
                             + g[row+1, col]*(b-ab) + g[row+1, col+1]*ab)
    return (slice(y0,y1),slice(x0,x1)), coords



def asphalt():
    """Dark aggregate, with small flecks of sand and a very matte binder."""
    shape = 1024, 1024
    rng = np.random.default_rng(8631)
    grain = mid.field(shape, 158, 182)*1.3 + mid.field(shape, 74, 183)*1.08
    grain += mid.field(shape, 26, 184)*1.36 + mid.field(shape, 8, 185)*1.65
    grain += mid.field(shape, 3.1, 186)*2.55 + mid.field(shape, 1.65, 187)*3.3
    grain += rng.standard_normal(shape, dtype='f') * 5.3
    grit = mid.field(shape, 1.87, 190)
    grain += 17*tx.sm(1.2, 2.4, grit) - 13*tx.sm(-1.3, -2.35, grit)
    aggregate = tx.sm(.9, 2., mid.field(shape, 2.8, 191))
    return mid.pixels(np.array([111,118,123], 'f') + grain[..., None]
                      + aggregate[..., None]*np.array([10,7,3], 'f'))


def treads():
    """Twin dark inset grip lines near the stair nosing, no painted glare."""
    shape = 64, 512
    y = (np.arange(shape[0], dtype='f') + .5)[:, None]
    grain = mid.field(shape, 22, 333) + mid.field(shape, 4, 334) * 1.4
    grain += np.random.default_rng(335).standard_normal(shape, dtype='f')*2.
    grain += 9*tx.gauss((y-1.6)/1.8) - 11*tx.gauss((y-61.5)/2.6)
    grain -= 14*(tx.gauss(y/1.1) + tx.gauss((64-y)/1.1))
    for pos in (9.5, 16.5):
        d = y-pos
        grain -= 51*tx.sm(1.95, .77, np.abs(d))
        grain += 8*tx.gauss((d-2.2)/.92)
    return mid.pixels(np.array([205,204,197], 'f') + grain[..., None])


def coordinates(s):
    """Undistort the paving in XY, especially over slopes and across joins."""
    from mid import daylight
    xy = np.empty((2048,4096,2), 'f')
    xy[..., 0] = 512 + (np.arange(4096, dtype='f')+.5) * .5
    xy[..., 1] = 1568 + (np.arange(2048, dtype='f')+.5)[:, None] * .5
    # The handful of border texels beyond the actual terrain are gutters.
    # Extend the local displacement in those gutters for mipmapped views.
    ideal = xy.copy()
    for i in COURT:
        if s.c[i, 1] < 0:
            continue
        sl, p = sample(s, i, daylight.terrain(s, i))
        xy[sl] = p[..., :2]
    delta = xy - ideal
    delta[:64, :, :] = delta[64]
    delta[1984:, :, :] = delta[1983]
    delta[1472:, 1088:] = delta[1471, 1088:]
    delta[:, :64] = delta[:, 64:65]
    delta[:, 3776:] = delta[:, 3775:3776]
    return ideal + delta


def mid_tile(key):
    raw = (ROOT / 'midground/tf/materials/greenline' / (key + '.vtf')).read_bytes()
    tile = np.frombuffer(raw, 'u1')[-1024*1024*3:].reshape(1024, 1024, 3)
    if key == 'mg_stone':
        return tile.reshape(512, 2, 512, 2, 3).mean(axis=(1,3), dtype='f')
    return tile


def apron():
    """Two limestone slabs set flush in the lawn under the forward gate."""
    h, w = 256, 2048
    j = np.arange(h)[:, None] + 2576*2
    i = np.arange(w)[None, :] + 1952*2
    lawn = mid_tile('mg_meadow')[j % 1024, i % 1024].astype('f')
    slabs = mid_tile('mg_stone')[(j-32) % 512, (i+128) % 512]
    d = np.abs((i+.5)*.5 - 2240) - 104
    rng = np.random.default_rng(2832)
    # Narrow charcoal rebate under the bevel. Leave contiguous grass at the
    # ends of both meshes, whose brush cuts differ on the two halves.
    slabs += (9*tx.gauss((d+1.6)/.78) - 38*tx.gauss(d/1.05))[...,None]
    lawn *= (1 - (.24*tx.gauss(d/2) + .07*tx.gauss(d/6))*tx.sm(7., 4., d))[...,None]
    cut = d + rng.standard_normal((h,w), dtype='f') * .28
    return mid.pixels(tx.mix(lawn, slabs, tx.sm(.35, -.55, cut)))


def court(track, lawn, coords):
    from scipy.ndimage import map_coordinates
    slab = mid_tile('mg_stone')
    h, w, _ = lawn.shape
    out = np.empty_like(lawn)
    rng = np.random.default_rng(8644)
    for y0 in range(0, h, 96):
        sl = slice(y0, min(h, y0+96))
        x, y = coords[sl].transpose(2, 0, 1)
        d, taper, rail = paving(x, y)
        # World-space texel centres. Slabs meet the exact grid at the three
        # lower exits and repeat on the western climb to the upper landing.
        uv = np.stack([y*2.-.5, x*2.-.5])
        def tile(data):
            return np.stack([map_coordinates(c, uv, order=1, mode='grid-wrap', output='f')
                             for c in data.transpose(2,0,1)], axis=2)
        court = tile(track)
        # The uncompensated grain in the upper octave continues right onto
        # the two ramp meshes despite the different displacement UV stretch.
        speckle = rng.standard_normal(d.shape, dtype='f')
        court += (speckle*3.1*(1.-rail))[...,None]
        # End the three thresholds on the same true slab joint. Both inside
        # corners of each clear opening sit on stone before the lane bends.
        joint = np.minimum(y-1664., np.hypot(x-548, y-2470)-485)
        court = tx.mix(court, tile(slab), tx.sm(.43,-.43,joint))
        court -= (48*tx.gauss(joint/.64) + 10*tx.gauss(joint/1.52))[...,None]
        # Pale inlaid border with an isolated black reveal, subtle outer
        # chamfer, and tight contact shadow where the turf meets the curb.
        grain = rng.standard_normal(d.shape,dtype='f')*1.72
        curb = np.array([219,215,205],'f') + grain[..., None]
        edge = d*(1+taper)
        court = tx.mix(court, curb, tx.sm(-11.5,-10.65,edge))
        bevel = 9*tx.gauss((edge+9.62)/.76) + 5*tx.gauss((edge+1.9)/.97)
        reveal = 44*tx.gauss((edge+11.25)/.66) + 9*tx.gauss((edge+11.25)/1.6)
        court += (bevel - reveal - 37*tx.gauss(d/1.09))[...,None]
        vegetation = lawn[sl].astype('f')
        vegetation *= (1 - .25*tx.gauss(d/1.95) - .09*tx.gauss(d/8))[...,None]
        cut = d + speckle*.34
        out[sl] = mid.pixels(tx.mix(vegetation, court, tx.sm(.4,-.54,cut)))
    return out


def emit(key, data):
    name, w, h, _, _ = specs()[key]
    assert data.shape == (h, w, 3)
    tx.vtf(name, data, clamp=key in ('sg_court', 'sg_apron'))
    tx.write_vmt(name, 'LightmappedGeneric', {'$basetexture': name, '$surfaceprop': 'concrete'})
    print(name, w, h, data.mean((0,1)).round(2), flush=True)


def generate():
    from room import VMap, Atlas
    src = ROOT / 'build/passages/stock.bsp'
    if not src.is_file():
        raise FileNotFoundError('Stage stock cp_process_f12 revision 106 in ' + str(src))
    s = Atlas(VMap(src))
    select(s)
    tx.MATROOT = HERE / 'tf/materials'
    track = asphalt()
    emit('sg_apron', apron())
    emit('sg_track', track)
    emit('sg_tread', treads())
    lawn = mid.turf((2048,4096),seed=5481)
    emit('sg_court', court(track, lawn, coordinates(s)))


if __name__ == '__main__':
    generate()
