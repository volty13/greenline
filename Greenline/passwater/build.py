"""A recessed bamboo lightwell beside the sewer stairs on Process F12.

Run with kit/python-portable/python.exe -B passwater/build.py. The construction
uses two original wall faces and leaves doors, collision and sightlines intact.
"""
import json
import os
from pathlib import Path
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/'passwater'
TEMP = BASE/'build/passages/water'
sys.path[:0] = [str(BASE), str(BASE/'kit')]

# Developed elevation seen from inside the room. Positive X runs along the
# glass towards mid, Y is recess depth and Z starts at the top stair tread.
W, H = 496., 224.
L, R, B, T = 24., 472., 18., 201.
D = 140.
GLAZE = 2.
BED = 12.
BAYS = np.linspace(L, R, 7)
ORIGIN = [348., 1336., 736.]
ANGLE = [0, 180, 0]
HIDE = [7947, 9095]


def check_site(s):
    """Check both copies against the actual brush polygons, including eaves."""
    for side, i in zip((1, -1), HIDE):
        lo, hi = np.sort(np.array([[352., 1088., 624.], [492., 1584., 848.]])
                         * [side, side, 1.], axis=0)
        assert not s.model[i] and s.skins[i].startswith('concretewall012')
        assert np.allclose(s.ct[i], (352., 1336., 736.))
        assert np.allclose(s.high[i]-s.low[i], (0., W, H))
        overlap = ((s.lo < hi-.02) & (s.hi > lo+.02)).all(axis=1)
        assert not overlap.any(), np.flatnonzero(overlap)


def frame(m, pane):
    from passglass.build import panel
    from textiles import uv, gauss, sm, mix, write_model_texture
    # The existing wall course turns into a narrow porcelain surround. Its
    # datum continues unchanged around the return at the foot of the stairs.
    u, v = uv(1024, 512)
    x, z = W*u, H*(1.-v)
    lip = np.maximum.reduce((L-x, x-R, B-z, z-T))
    outer = np.minimum.reduce((x, W-x, z, H-z))
    brightness = 1.-.103*gauss(outer/7.)-.18*gauss(lip/5.)
    brightness += .045*gauss((x-164.)/164.)-.058*v
    base = mix((207., 207., 202.), (183., 189., 194.), sm(.59, .95, z/H))
    stripe = sm(43.86, 44.12, z)*sm(100.14, 99.88, z)
    rgb = mix(base, (160., 198., 13.), stripe)
    write_model_texture('pw_ceramic', rgb*brightness[..., None], clamp=True)
    for x0, x1, z0, z1 in ((0, W, 0, B), (0, W, T, H), (0, L, B, T), (R, W, B, T)):
        panel(m, 'pw_ceramic', [[(q, 0, r) for q in (x0, x1)] for r in (z0, z1)],
              (x0/W, x1/W), (1.-z0/H, 1.-z1/H))

    # Aluminium channels use the same edge and sill finish as the glass at
    # last. Each mullion has its own side highlights at glancing angles.
    def bar(c, width, vertical, a, b):
        front = -.47 if width > 4. else -.17
        section = np.array([-.5, -.5, -.4, -.34, .34, .4, .5, .5])*width+c
        depth = [5.4, front+.75, front+.12, front, front, front+.12, front+.75, 5.4]
        pos = np.array([[(q, d, h) if vertical else (h, d, q)
                         for q, d in zip(section, depth)] for h in (a, b)])
        coords = np.meshgrid([.002, .14, .24, .3, .7, .76, .86, .998], [.99, .01])
        m.grid('gd_batten' if vertical else 'gd_sill', pos, np.stack(coords, -1))

    for q in BAYS:
        edge = q == L or q == R
        bar(q, 4.3 if edge else 2.95, True, B+1., T-1.)
    for q in (B, T):
        bar(q, 5., False, L-2.15, R+2.15)

    # A single physical plane prevents stacked alpha at the glazing seams.
    # Low-contrast diagonal highlights remain continuous across all six bays.
    u, v = uv(1024, 512)
    dist = np.abs((6.*u+.5) % 1.-.5)
    line = gauss((dist-.048)/.014)
    shade = gauss(dist/.082)+gauss(v/.072)+gauss((1.-v)/.085)
    slant = u+.168*v
    shine = sm(.19, .20, slant)*sm(.276, .256, slant)
    shine += .4*sm(.289, .294, slant)*sm(.322, .318, slant)
    shine += .59*sm(.768, .774, slant)*sm(.81, .796, slant)
    shine *= sm(.85, .01, v)
    tint = mix((168., 220., 21.), (89., 168., 100.), np.clip(.62*shade, 0, 1))
    tint = mix(tint, (234., 253., 225.), np.clip(shine+.54*line, 0, 1))
    opacity = 30.+14.*shade+37.*line+49.*shine
    write_model_texture('pw_glaze', np.dstack((tint, opacity)), clamp=True, plus={
        '$translucent': 1, '$envmap': 'greenline/gl_atrium',
        '$envmaptint': '[.081 .101 .053]', '$surfaceprop': 'glass'})
    panel(pane, 'pw_glaze', [[(q, GLAZE, h) for q in (L, R)] for h in (B, T)])


def grove(m):
    # Reuse mid's folded bamboo blades, branches and articulated culms.
    # Its generator selects a local working directory, so restore our private
    # model staging directory before starting any construction.
    from midatrium import build as mid
    os.chdir(TEMP)

    class Stand(mid.Forest):
        def draw(self, material, points, coords, shadow):
            p = np.asarray(points)[..., [0, 2, 1]].copy()
            p[..., 2] += BED-mid.BED
            if material == 'gd_blade' and p[..., 2].min() < BED-.5:
                # A few long outer leaves droop to the soil. Shorten their
                # descent without flattening the folded edges of the tips.
                base = p[0, 1, 2]
                p[..., 2] = base+(p[..., 2]-base)*((base-BED+.4)/(base-p[..., 2].min()))
            assert np.all(p.min(axis=(0, 1)) >= (L+.6, 6., BED-.5)), p.min(axis=(0, 1))
            assert np.all(p.max(axis=(0, 1)) <= (R-.6, D-.2, T-.2)), p.max(axis=(0, 1))
            m.grid(material, p, coords)
            self.shadows.append(np.concatenate([p[:, 0], p[::-1, shadow]], axis=0))

    trees = Stand()
    trees.r = random.Random(12085)
    # Large clumps sit at unequal intervals. Individual trees alternate
    # between the near edge and the higher back row for parallax on ascent.
    for stem in (
        (76, -5, 107, 1.9, 47, 2), (89, -4, 153, 2.4, 74, 1),
        (102, 9, 132, 2.1, 96, 3), (111, 21, 86, 1.6, 39, 2),
        (152, -6, 101, 1.6, 100, 4),
        (189, -14, 147, 2.2, 70, 2), (201, -2, 156, 2.5, 48, 1),
        (217, 8, 118, 1.9, 83, 2), (231, 15, 142, 1.8, 104, 4),
        (250, 9, 89, 1.45, 54, 2), (272, 5, 125, 1.76, 82, 3),
        (320, -8, 82, 1.49, 100, 3), (348, -14, 128, 1.86, 75, 2),
        (371, -6, 156, 2.3, 92, 3), (382, 7, 161, 2.25, 50, 1),
        (402, 7, 137, 2., 66, 2), (416, 5, 95, 1.5, 85, 3),
    ):
        trees.stalk(*stem)

    # A low planting bed is visible when descending. Long arcs of fine leaves
    # at uneven intervals soften the joint between the glass and the ground.
    rng = trees.r
    for _ in range(75):
        x, y = rng.uniform(L+11., R-11.), rng.uniform(17., 112.)
        for _ in range(5):
            trees.leaf(np.array([x+rng.uniform(-2., 2.), mid.BED-.2, y]),
                       rng.uniform(-8., 8.), rng.uniform(9., 23.),
                       rng.uniform(-5., 5.), rng.uniform(1., 2.6), rng.randint(1, 6))
    return trees.shadows


def silhouettes(shapes, size, projection):
    """Project actual stem and leaf contours onto the two diffuse receivers."""
    w, h = size
    im = Image.new('L', (w*2, h*2))
    draw = ImageDraw.Draw(im)
    for shape in shapes:
        x, y = projection(*shape.T)
        draw.polygon(list(zip(2*w*x, 2*h*y)), fill=255)

    def blur(radius):
        soft = im.filter(ImageFilter.GaussianBlur(radius*2))
        return np.asarray(soft.resize(size, Image.Resampling.BOX), dtype='f')/255.

    return .235*blur(2.6)+.102*blur(9.)


def chamber(m, shapes):
    from passglass.build import panel
    from textiles import uv, gauss, sm, mix, fbm, write_model_texture
    # The green backlight gives a pale gradient above the canopy. Its own
    # slotted daylight falls onto the stems and continues across the side walls.
    w, h = R-L, T-BED
    for name in ('screen', 'left', 'right'):
        screen = name == 'screen'
        size = (1024, 512) if screen else (512, 512)
        u, v = uv(*size)
        if screen:
            x, y = L+u*w, D
            pos = [[(q, D, z) for q in (L, R)] for z in (BED, T)]
        else:
            x, y = L if name == 'left' else R, u*D
            pos = [[(x, q, z) for q in (0., D)] for z in (BED, T)]
        z = T-v*h
        # The reveal deepens at the glass edge. Preserve contour shadows
        # under the sill and in each lower corner without a hard black border.
        edge = np.minimum(u, 1.-u)*(w if screen else D)
        ambient = 1.-.137*gauss(edge/15.)-.168*gauss((z-BED)/18.)-.12*gauss((T-z)/5.)
        sweep = x-.28*y-.51*z
        slat = sm(-5., 5., (sweep+26.) % 112.-10.)*sm(111., 99., (sweep+26.) % 112.)
        light = .57+.4*slat+.15*gauss((z-142.)/79.)
        if screen:
            shadow = silhouettes(shapes, size, lambda a, b, c:
                ((a+.37*(D-b)-L)/w, (T-c+.74*(D-b))/h))
            ambient *= 1.-shadow
        else:
            light *= (.72 if name == 'left' else .87)*(.37+.63*sm(1., D, y))
        tint = mix((110., 151., 28.), (218., 246., 28.), light)
        tint = mix(tint, (233., 255., 169.), .37*gauss((z-175.)/32.))
        tint += (gauss((z-193.)/2.)*31.+gauss((z-193.)/7.)*12.)[..., None]
        write_model_texture('pw_'+name, tint*ambient[..., None], clamp=True)
        panel(m, 'pw_'+name, pos)

    u, v = uv(512, 256)
    x, y = L+u*w, D*(1.-v)
    shade = silhouettes(shapes, (512, 256), lambda a, b, c:
        ((a-.28*(c-BED)/.6-L)/w, 1.-(b-(c-BED)/.6)/D))
    fleck = fbm(u, v, n=35, m=10, layers=3)
    moss = mix((65., 92., 18.), (166., 184., 52.), np.clip(.52+.3*fleck, 0., 1.))
    moss *= (1.-.38*gauss(y/20.)-.24*gauss((D-y)/16.)-shade)[..., None]
    write_model_texture('pw_moss', moss, clamp=True)
    panel(m, 'pw_moss', [[(q, r, BED) for q in (L, R)] for r in (0., D)])

    edge = np.minimum(x-L, R-x)
    slit = sm(14., 18., y)*sm(126., 122., y)*sm(9., 12., edge)
    div = gauss(((x-L+w/12.) % (w/6.)-w/12.)/1.82)
    diffuse = mix((158., 186., 121.), (249., 255., 242.), slit)
    diffuse *= (1.-.109*gauss(edge/11.)-.43*div-.21*gauss(y/11.))[..., None]
    write_model_texture('pw_diffuser', diffuse, clamp=True, plus={'$color2': '[1.08 1.08 1.04]'})
    panel(m, 'pw_diffuser', [[(q, r, T) for q in (L, R)] for r in (0., D)])


def build():
    (TEMP/'tf').mkdir(exist_ok=True, parents=True)
    os.chdir(TEMP)
    shutil.copyfile(BASE/'kit/gameinfo.txt', TEMP/'tf/gameinfo.txt')
    from mesh import Mesh
    from passglass import build as glass
    from props import prop_leaves
    from room import VMap, Atlas

    stock = VMap(TEMP.parent/'stock.bsp')
    check_site(Atlas(stock))
    glass.TEMP = TEMP

    class Fitted(Mesh):
        def grid(self, material, points, coords, *args, **kwargs):
            local = np.asarray(points)+[-W*.5, 4., -H*.5]
            super().grid(material, local, coords, *args, **kwargs)

    rim, stalks, room, pane = pieces = [Fitted('pw_'+n) for n in ('bay', 'grove', 'court', 'lens')]
    frame(rim, pane)
    chamber(room, grove(stalks))

    casters = []
    for piece in pieces:
        verts = glass.compile_private(piece)
        world = glass.place(verts, ORIGIN, ANGLE)
        xyz = world.reshape(-1, 3)
        assert np.all(xyz.min(axis=0) >= [351.49, 1087.99, 623.99]), xyz.min(axis=0)
        assert np.all(xyz.max(axis=0) <= [492.01, 1584.01, 848.01]), xyz.max(axis=0)
        if piece is rim or piece is stalks:
            casters.extend((world, world*[-1., -1., 1.]))

    # A consistent BSP leaf set keeps every layer visible when viewed from
    # an oblique angle. All pieces share an origin inside the stair hall.
    lo, hi = [-5, -249, -113], [145, 249, 113]
    for side in (-1, 1):
        bounds = np.sort((np.array([lo, hi])+ORIGIN)*[side, side, 1.], axis=0)
        leaves = prop_leaves(stock, *bounds)
        assert leaves
        print('PVS', side, len(leaves), 'leaves')
    props = [[p.name, ORIGIN, ANGLE, lo, hi] for p in pieces]
    for path in (TEMP/'tf').rglob('pw_*'):
        if path.suffix not in ('.vmt', '.vtf', '.mdl', '.vvd', '.vtx'):
            continue
        if path.suffix == '.vtf':
            glass.check_vtf(path.read_bytes(), path.name)
        dest = OUT/path.relative_to(TEMP)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    (OUT/'hide.json').write_text(json.dumps(HIDE)+'\n')
    (OUT/'props.json').write_text(json.dumps(props, indent=2)+'\n')
    np.save(OUT/'casters.npy', np.concatenate(casters).astype('f'))


if __name__ == '__main__':
    build()
