r"""Build original seamless Greenline architectural finishes.

Run from the shell directory with ..\kit\python-portable\python.exe -B materials.py.
The map uses the dimensions in materials.json to keep details at their design size.
"""
import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from textiles import MATROOT, gauss, mix, sat, sm, uv, vtf, write_vmt


ROOT = Path(__file__).resolve().parent
PREFIX = 'greenline/gl_'
CUBE = PREFIX + 'atrium'
MATERIALS = {}
SAMPLES = {}
GLOSS = 1.


def texture(rgb):
    return Image.fromarray(np.uint8(np.clip(np.rint(rgb), 0, 255)))


def vector(c):
    return '[' + ' '.join(f'{v:.4f}' for v in c) + ']'


def emit(key, extent, rgb, prop, tint=None, **options):
    """Keep texture paths relative to materials/ for both BSP import and VMT."""
    path = PREFIX + key
    data = texture(rgb)
    if isinstance(extent, int):
        extent = (extent, extent)
    MATERIALS[key] = [path, *extent]
    SAMPLES[key] = data
    vtf(path, data)
    params = {'$basetexture': path, '$surfaceprop': prop}
    if tint is not None and GLOSS > 0:
        params['$envmap'] = CUBE
        params['$envmaptint'] = vector(np.asarray(tint) * GLOSS)
    params.update({'$' + k: v for k, v in options.items()})
    write_vmt(path, 'LightmappedGeneric', params)


def band(x, lo, hi, blur):
    return sm(lo - blur, lo + blur, x) * sm(hi + blur, hi - blur, x)


def nearest(x, step):
    return (x + step * 0.5) % step - step * 0.5


class Plate:
    """Pixel-centred coordinates, measured in Hammer units."""
    def __init__(self, base, size=256, px=1024, seed=4):
        self.size = size
        self.n = px
        self.u, self.v = uv(px, px)
        self.x, self.y = self.u * size, self.v * size
        self.rng = np.random.default_rng(seed)
        self.rgb = np.broadcast_to(np.array(base, 'f'), (*self.u.shape, 3)).copy()

    def scatter(self, a, color=(1., 1., 1.)):
        self.rgb += a[..., None] * np.asarray(color, 'f')

    def coat(self, color, weight):
        self.rgb = mix(self.rgb, color, sat(weight))

    def cloud(self, nx, ny=None):
        ny = ny or nx
        a = self.rng.standard_normal((ny, nx), dtype='f')
        return ndimage.map_coordinates(
            a, (self.v * ny, self.u * nx), order=3, mode='grid-wrap'
        )

    def finish(self, grain=0.7, cloud=0.6, brush=0, color=(1., 1., 1.)):
        """Fine grain with subtle roll pressure and a satin lacquer response."""
        patina = self.rng.standard_normal(self.u.shape, dtype='f') * grain
        patina += self.cloud(4) * cloud + self.cloud(19) * (cloud * .5)
        if brush:
            patina += self.cloud(5, self.n) * brush
            patina += self.cloud(11, 64) * (brush * .6)
        self.scatter(patina, color)

    def seam(self, step, width, dark, highlight, roll, skew, tint, dy=False):
        """A narrow reveal, a shadow shoulder and a glint on the opposing lip."""
        a = nearest(self.y if dy else self.x, step)
        d = np.abs(a)
        aa = .53 * self.size / self.n
        cut = sm(width + aa, width - aa, d)
        e = (d - width - aa * .55) / roll
        shade = 0.18 * np.exp(-np.maximum(e, 0) * .54)
        shade += .34 * gauss(e) * (a < 0)
        shade *= np.maximum(0, 1 - cut)
        self.coat(dark, cut * skew + shade * skew)
        rim = gauss(e) * (a > 0) * (1 - cut)
        self.coat(highlight, rim * tint)

    def panels(self, sx, sy, width=.14, dark=(99, 102, 98),
               highlight=(255, 253, 248), roll=.22, joint=.82, lip=.95, jitter=1.):
        a = self.x % sx
        b = self.y % sy
        dx = np.minimum(a, sx-a)
        dy = np.minimum(b, sy-b)
        # A fraction of a tone between batches keeps the seam visible at distance.
        n = self.rng.uniform(-1, 1, (round(self.size/sy), round(self.size/sx)))
        n = (n - np.mean(n)).astype('f')
        indices = n[(self.y // sy).astype(int), (self.x // sx).astype(int)]
        edge = np.exp(-dx / 2.1) + np.exp(-dy / 2.1)
        t = jitter * (indices * 2.0 + (1.0-b/sy-a/sx) * .8 - edge * 1.55)
        self.scatter(t, (1., .97, .87))
        self.seam(sx, width, dark, highlight, roll, joint, lip, False)
        self.seam(sy, width, dark, highlight, roll, joint, lip, True)


def architectural():
    p = Plate((227, 227, 223), seed=301)
    p.finish(.71, .47)
    p.panels(128, 128, width=.147, roll=.24, dark=(89, 92, 83), joint=.82)
    emit('wall', 256, p.rgb, 'metal', (.022, .022, .019))
    wall = p.rgb

    p = Plate((166, 213, 8), seed=302)
    p.finish(.76, 1.12, color=(1.03, .91, .57))
    # Pale ceramic edges remain just visible through the saturated coating.
    p.panels(128, 128, width=.16, dark=(59, 83, 8), roll=.215,
             highlight=(250, 255, 224), lip=.94, joint=.84, jitter=1.20)
    seam = nearest(p.y, 128.)
    p.coat((242., 244., 219.), band(seam, -.094, .294, .115))
    emit('lime', 256, p.rgb, 'metal', (.024, .031, .0025))

    # V starts at Z=1024 and runs downward. The stripe follows the panel cuts.
    low = np.concatenate((wall, wall), axis=0)
    top, bottom = ((1024 - z) * 4 for z in (672, 604))
    low[top:bottom] = p.rgb[top-1024:bottom-1024]
    emit('band', (256, 512), low, 'metal', (.022, .025, .009))

    p = Plate((227, 225, 221), seed=65)
    p.finish(.9, .65)
    # Small translucent flecks sit under the floor's clear epoxy topcoat.
    p.scatter(sm(1.63, 2.64, p.cloud(593)) * -5.0)
    p.panels(128, 128, width=.143, dark=(85, 90, 81), roll=.21,
             joint=.76, lip=1., jitter=1.48)
    emit('floor', 256, p.rgb, 'tile', (.165, .165, .162))

    p = Plate((225, 223, 219), 128, 512, seed=919)
    p.finish(1.36, .51)
    # Short glazed anti-slip ridges in pairs, flush with each transverse joint.
    x = abs(nearest(p.x + 16., 32))
    y = nearest(p.y, 32)
    span = sm(14.2, 13.6, x)
    for dy in (1.125, 2.25):
        p.scatter(span * (11.0 * gauss((y-dy-.21)/.25) - 13.0 * gauss((y-dy+.11)/.29)))
    p.panels(32, 32, width=.112, dark=(119, 122, 114), joint=.56,
             lip=.73, roll=.18, jitter=.68)
    emit('ramp', 128, p.rgb, 'tile', (.064, .064, .061))

    p = Plate((219, 220, 213), 256, 1024, seed=64)
    p.finish(.68, .47)
    p.panels(64, 64, width=.146, dark=(84, 87, 74),
             roll=.21, joint=.75, lip=.78, jitter=1.12)
    emit('ceiling', 256, p.rgb, 'metal')

    p = Plate((227, 226, 222), 128, 512, seed=107)
    p.finish(.65, .44)
    p.panels(32, 32, width=.118, dark=(132, 135, 125),
             roll=.192, joint=.69, lip=.80, jitter=1.31)
    emit('porcelain', 128, p.rgb, 'tile', (.054, .055, .052))


def finishes():
    p = Plate((184, 189, 184), 64, 256, seed=711)
    p.finish(.69, 1.12, brush=1.19)
    emit('trim', 64, p.rgb, 'metal', (.126, .135, .125))

    p = Plate((239, 239, 237), 64, 256, seed=702)
    p.finish(.77, .39)
    emit('white', 64, p.rgb, 'metal', (.036, .036, .035))

    p = Plate((231, 73, 9), 64, 256, seed=703)
    p.finish(.85, .56, color=(1., .69, .54))
    emit('rail', 64, p.rgb, 'metal', (.159, .048, .014))

    p = Plate((84, 89, 81), 64, 256, seed=704)
    p.finish(.88, .53, brush=.81)
    emit('shadow', 64, p.rgb, 'metal', (.048, .053, .049))

    p = Plate((213, 214, 208), 128, 512, seed=24)
    p.finish(.98, .5, brush=.81)
    # Rolled seams form a shallow S-shaped section at an eight-unit pitch.
    d = nearest(p.y, 8.)
    rib = 5.2 * np.cos((d - 2.) * math.pi / 4.)
    rib += 22. * gauss((d - .54)/.49) + 10 * gauss((d - 1.68)/.65)
    rib -= 41 * gauss(d/.24) + 20 * gauss((d + .45)/.67)
    rib -= 8 * np.exp(-np.abs(d) / 2.)
    p.scatter(rib)
    emit('shutter', 128, p.rgb, 'metal', (.061, .065, .054))

    p = Plate((136, 186, 15), 128, 512, seed=83)
    p.finish(.42, 1.20, color=(1., .92, .48))
    p.scatter(2. * p.cloud(9, 3), (1., .87, .4))
    p.panels(64, 128, width=.17, dark=(39, 67, 16), roll=.245,
             highlight=(241, 252, 175), lip=1., joint=.93, jitter=1.26)
    emit('glass', 128, p.rgb, 'glass', (.151, .194, .064))

    p = Plate((173, 194, 193), 128, 256, seed=47)
    p.finish(.42, 1.06)
    alpha = np.full((p.n, p.n), 48., 'f') + p.cloud(3) * .7
    emit('glassclear', 128, np.dstack((p.rgb, alpha)), 'glass',
         (.34, .375, .37), translucent=1, nocull=1)

    p = Plate((209, 229, 174), 128, 256, seed=48)
    p.finish(.34, .44)
    alpha = np.full((p.n, p.n), 31., 'f')
    emit('boothglass', 128, np.dstack((p.rgb, alpha)), 'glass',
         (.117, .144, .078), translucent=1, nocull=1)


def metal_grille():
    """Rectangular open electroforged mesh aligned to 64-unit bays."""
    p = Plate((68, 76, 62), 64, 512, seed=7)
    x = nearest(p.x, 64./12)
    y = nearest(p.y, 8.)
    # Uprights catch the skylight. Short recessed ties sit in the dark.
    long = sm(.647, .526, abs(x))
    tie = sm(.504, .381, abs(y))
    ribs = 39 + 36 * band(x, -.40, .18, .07) + 86 * gauss((x+.41)/.103)
    ribs -= 39 * gauss((x-.48)/.115)
    ribs += 5.3 * np.cos(2.*math.pi*p.x/64*5.)
    ties = 18 + 39 * gauss((y-.24)/.102) - 16 * gauss((y+.34)/.23)
    ties -= 20 * gauss(x/1.26)
    p.scatter(ties * (1.-long) + ribs * long)
    p.finish(2.52, 1.54)
    a = 255. * np.maximum(long, tie)
    # Keep bars visible at angles where the box-filtered coverage falls to 30%.
    emit('grate', 64, np.dstack((p.rgb, a)), 'metalgrate',
         (.097, .103, .093), alphatest=1, alphatestreference=.255)


def ivory_truss():
    """Open Warren truss, with one continuous pair of 96-unit diagonals."""
    u, v = uv(1024, 256)
    x, y = u * 192., v * 48.
    # Keep both the high and low nodes just underneath the flange plates.
    slope = (48. - 2. * 2.55) / 96.
    centre = 2.55 + slope * abs(nearest(x, 192.))
    d = (y - centre) / math.hypot(1., slope)
    web = sm(1.86, 1.68, abs(d))
    depth = np.minimum(y, 48. - y)
    rail = sm(3.65, 3.47, depth)
    coverage = np.maximum(rail, web)
    # Rolled faces catch a narrow line of light along the exposed upper edge.
    shading = -3.2 * d - 43. * sm(1.09, 1.48, d)
    shading += 19.5 * gauss((d + 1.30) / .31)
    shading -= 24. * gauss((depth - 3.3) / .87)
    color = np.array((232., 232., 226.), 'f') + shading[..., None]
    flange = np.where(y < 24., depth, 3.56 - depth)
    level = 16. * gauss((flange - .48) / .34)
    level -= 38. * sm(2.48, 3.21, flange) + 2.2 * (flange - 1.65)
    lip = np.array((240., 240., 235.), 'f') + level[..., None]
    rgb = mix(color, lip, rail)
    rgb += np.random.default_rng(1160).standard_normal(y.shape, dtype='f')[..., None] * .64
    alpha = coverage * 255.
    emit('truss', (192, 48), np.dstack((rgb, alpha)), 'metal',
         (.024, .024, .021), alphatest=1, alphatestreference=.44)


def probe(dx, dy, dz):
    """A soft box-projected skylight and lime clerestory for view-dependent glints."""
    X, Y, Z, F = 1., .84, .83, .14
    tx = X / np.maximum(abs(dx), 1.e-6)
    ty = Y / np.maximum(abs(dy), 1.e-6)
    tz = np.where(dz > 0, Z, F) / np.maximum(abs(dz), 1.e-6)
    t = np.minimum(np.minimum(tx, ty), tz)
    x, y, z = dx*t, dy*t, dz*t
    s = np.where(tx < ty, y / Y, x / X)
    # A softly reflected band of windows, shaded by the sills.
    wall = np.broadcast_to(np.array((54., 59., 56.), 'f'), (*x.shape, 3)).copy()
    bays = sm(.49, .43, abs(nearest(s, 1.)))
    tint = band(z, .059, .295, .028) * bays
    wall = mix(wall, (129, 158, 36), tint)
    wall = mix(wall, (145, 158, 126), band(z, .48, .68, .02) * bays)
    wall *= (1 - .24 * gauss(nearest(s, .25) / .021))[..., None]
    wall += ((gauss((s+.62)/.12)+gauss((s-.07)/.135))*83.)[..., None]
    wall += (gauss(nearest(s-.5, 1.)/.042)*114.)[..., None]
    wall += (gauss((z-.32)/.016)*86.)[..., None]
    wall += (gauss((z-.706)/.021)*75.)[..., None]
    wall = mix(wall, (42, 44, 43), sm(.03, -.093, z))
    # A glazed octagon with four transverse rafters, broken by the mullions.
    aperture = np.maximum(np.maximum(abs(x)/.78, abs(y)/.65),
                          (abs(x) + abs(y)) / 1.13)
    rim = sm(1.02, .929, aperture)
    sky = np.broadcast_to(np.array((205., 232., 255.), 'f'), wall.shape).copy()
    cross = np.maximum(gauss(x/.027), gauss(y/.027))
    cross = np.maximum(cross, gauss((abs(x)-abs(y))/.037))
    sky *= (1.-cross*.40)[..., None]
    roof = mix((140., 138., 126.), sky, rim)
    roof += (gauss((aperture - 1.045) / .05)*110.)[..., None]
    roof = np.minimum(roof, 255.)
    floor = mix((51, 53, 48), (101, 109, 91),
                gauss((x+.16)/.49) * gauss(y/.45))
    room = mix(wall, floor, sm(-.112, -.14, z))
    return mix(room, roof, sm(.753, .83, z))


def atrium(n=128):
    """VTF 7.2 stores seven faces in each mip, in increasing level size."""
    u, v = (s*2.-1. for s in uv(n, n))
    h = np.ones_like(u)
    r2 = u*u + v*v
    w = np.sqrt(np.maximum(0, 1.-r2))
    rays = [(h,-v,-u), (-h,-v,u), (u,h,v), (u,-h,-v), (u,-v,h), (-u,-v,-h),
            (2*u*w, 2*v*w, 1.-2*r2)]
    faces = [texture(probe(*ray)) for ray in rays]
    avg = np.mean((np.array(faces[:6], 'f') / 255.)**2.2, axis=(0, 1, 2))
    levels = []
    while True:
        levels.append(b''.join(im.tobytes() for im in faces))
        if faces[0].width == 1:
            break
        sz = faces[0].width // 2
        faces = [im.resize((sz, sz), Image.Resampling.BOX) for im in faces]
    header = bytearray(80)
    struct.pack_into('<4sIIIHHIHH', header, 0, b'VTF\0', 7, 2, 80, n, n, 0x400c, 1, 0)
    struct.pack_into('<3f', header, 32, *avg)
    struct.pack_into('<fIBIBBH', header, 48, 1., 2, len(levels), 13, 0, 0, 1)
    path = MATROOT / (CUBE + '.vtf')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(header) + b''.join(reversed(levels)))


def build():
    assert ROOT == Path.cwd(), 'Run from Greenline/shell'
    if GLOSS > 0:
        atrium()
    architectural()
    finishes()
    metal_grille()
    ivory_truss()
    (ROOT / 'materials.json').write_text(
        json.dumps(MATERIALS, indent=2, ensure_ascii=True) + '\n', encoding='ascii'
    )
    for k, data in SAMPLES.items():
        rgb = np.asarray(data)
        mean = rgb.mean(axis=(0, 1)).round(1)
        print(f'{k:12s} {data.width:5d} px   {MATERIALS[k][1]:3d} HU  {mean}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gloss', type=float, default=1.,
                        help='Scale all reflection coefficients. Zero builds matte VMTS.')
    GLOSS = parser.parse_args().gloss
    build()
