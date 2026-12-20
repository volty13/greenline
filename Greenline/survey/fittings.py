"""Original procedural metalwork for the two Greenline last rooms.

Work in Source local space (x forward, y left, z up). No collision models.
Each placement uses its original anchor, orientation and visibility set.
"""
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from mesh import Mesh, vertex
from textiles import MODEL, uv, vtf, write_model_texture, write_vmt


STEEL = 'sp_porcelain'
PAINT = 'sp_vermilion'
X, Y, Z = np.eye(3)


def _lookup(name, colors):
    # These are lighting lookups. Averaging the whole table in a distant mip
    # washes the safety rails to peach wherever a bar is only one pixel wide.
    key = MODEL + name
    vtf(key, colors, clamp=True, mip=False)
    write_vmt(key, 'UnlitGeneric', {'$basetexture': key, '$model': 1, '$nocull': 1})


def finishes():
    # Broad diffuse and narrow reflected highlights baked into separate UV axes.
    # This keeps line weights and the orange safety color consistent in SDR/HDR.
    u, v = uv(256, 64)
    ramp = (u[..., None] * 255) * np.array([1.0, 1.0, 1.0])
    tint = (v[..., None] - .5) * np.array([4.0, 0.0, -21.0])
    _lookup(STEEL, ramp + tint)
    base = np.stack((145 + 141*u, 31 + 80*u**1.16, 6 + 24*u**1.3), axis=-1)
    highlight = v[..., None] ** 1.35
    c = base + highlight * np.array([72, 95, 93])
    _lookup(PAINT, c)


def smd(points):
    # StudioMDL rotates raw SMD axes +90 degrees on Z.
    q = np.array(points, dtype='f')
    return q[..., [1, 0, 2]] * [1, -1, 1]


def blank():
    """Keep disabled, nonsolid sprp slots valid without leaving a visible model."""
    m = Mesh('sp_blank')
    key = MODEL + m.name
    # A genuine 3D triangle avoids zero-bounds or degenerate mesh assumptions.
    # A zero-alpha texture and alpha test also work if a shader ignores nodraw.
    vtf(key, np.zeros((4,4,4), dtype='u1'), clamp=True, mip=False)
    write_vmt(key, 'UnlitGeneric', {
        '$basetexture': key, '$model': 1, '$no_draw': 1, '$noshadow': 1,
        '$alphatest': 1, '$alphatestreference': .5,
    })
    p = smd([(-.045,-.04,-.015),(.045,-.04,-.015),(-.045,.04,.015)])
    normal = np.cross(p[1]-p[0],p[2]-p[0])
    normal /= np.linalg.norm(normal)
    uv = [(.15,.15),(.85,.15),(.15,.85)]
    m.pos.extend(p)
    m.tri.append(m.name + '\n' + ''.join(vertex(q, normal, t) for q,t in zip(p,uv)))
    return m


def facet(m, points, shade, *, tint=.64, loop=False):
    p = np.asarray(points, dtype='f')
    tex = np.empty(p.shape[:2] + (2,), 'f')
    tex[..., 0] = np.asarray(shade) / 255.
    tex[..., 1] = tint
    m.grid(STEEL, smd(p), tex, loop=loop)


def cylinder(m, origin, axis, rings, *, paint=True, strength=1., n=12, offset=0.):
    """Turned detail. Each lathe ring is (distance, radius, contact shading)."""
    o = np.asarray(origin)
    t = np.linspace(0, 2*math.pi, n+1) + offset
    a = X if np.abs(axis[0]) < .5 else Y
    b = np.cross(axis, a)
    radial = np.cos(t[:, None])*a + np.sin(t[:, None])*b
    axial, radius, contact = np.array(rings).T[:, :, None]
    points = o + axial[..., None]*axis + radius[..., None]*radial
    # Use the smoothed radial normal on the end bevel, including on the studs.
    tangent = np.gradient(np.column_stack((axial, radius)), axis=0)
    slope = tangent / np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), .001)
    normals = radial * slope[:, 0, None, None] - axis * slope[:, 1, None, None]
    nx, ny, nz = np.moveaxis(normals, -1, 0)
    sun = .46 * nx - .33 * ny + .82 * nz
    sheen = np.exp(-((nz + .15*nx - .62)/.165)**2)
    # Vertical rods reflect two long streaks of light from the atrium.
    if axis[2] == 1:
        sheen = .60*np.exp(-((nx - .60)/.215)**2) + .43*np.exp(-((ny + .65)/.21)**2)
    lighting = np.clip(.50 + .215*nz + .235*sun + .04*np.abs(ny), .07, .98)
    gain = contact * strength
    if paint:
        u = np.clip(lighting * gain, .015, .995)
        v = np.clip((.025 + .66*sheen + .10*np.maximum(sun, 0)) * gain, .015, .97)
    else:
        u = np.clip((.31 + lighting*.56 + .25*sheen)*gain, .015, .985)
        v = np.full_like(u, .55)
    m.grid(PAINT if paint else STEEL, smd(points), np.stack((u,v), axis=2), loop=True)


def rail(style):
    # Short returns share a mounting post with the long run. At yaw 225 / 315
    # a diagonal of sqrt(20**2 + 20**2) reaches (3446,1122) / (3446,1438).
    m = Mesh('sp_rail_' + style)
    if style == 'return':
        lo, hi, posts, exposure = 0., math.hypot(20, 20), [0.], 1.12
    elif style == 'point':
        lo, hi, posts, exposure = -106., 106., [-106., -35.35, 35.35, 106.], 1.12
    elif style == 'gallery':
        lo, hi, posts, exposure = -109.9, 109.9, [-106., -35.35, 35.35, 106.], .84
    else:
        raise ValueError(style)
    for s in posts:
        p = (0., s, 0.)
        # Satin mounting foot, red powder-coated riser and a clean, domed crown.
        cylinder(m, p, Z, [(-.09,1.92,.59),(.29,1.92,.71),(.52,1.64,.97),
                           (.53,.82,.87)], paint=False, strength=exposure)
        cylinder(m, p, Z, [(.43,1.15,.53),(1.17,1.15,.70),(1.49,1.04,.85),
                           (2.75,1.04,.98),(30.61,1.04,1.),(31.5,1.04,.98),
                           (32.06,.76,.96),(32.28,.07,.95)], strength=exposure)
    for z, r in [(7.6,.82), (15.45,.82), (23.3,.82), (31.22,1.25)]:
        # Blackening just beside each weld adds separation at viewmodel distance.
        coords = {lo: .84, hi: .84, lo + r*1.7: 1., hi-r*1.7: 1.}
        for s in posts:
            if lo+4 < s < hi-4:
                coords.update({s-1.6:1., s:.82, s+1.6:1.})
        rings = [(y, r, value) for y, value in sorted(coords.items())]
        # The upper run overhangs its post by a fraction of a unit.
        end = r * (.08 if style == 'gallery' else .71)
        rings = [(lo-end, .06, .86),(lo-.78*end, r*.73,.89), *rings,
                 (hi+.78*end, r*.73, .89),(hi+end,.06,.86)]
        cylinder(m, (0,0,z), Y, rings, strength=exposure, n=14 if z>30 else 10)
    return m


def block(m, x0, x1, y0, y1, z0, z1, value=215, bevel=.22, tint=.61):
    """Thin metal boxes with an edged reveal along the front perimeter."""
    w = min(bevel, (x1-x0)*.8, (y1-y0)*.21, (z1-z0)*.21)
    assert w > 0
    a, b = y0+w, y1-w
    c, d = z0+w, z1-w
    def ring(x, y0, y1, z0, z1):
        return [(x,y0,z0), (x,y1,z0), (x,y1,z1), (x,y0,z1), (x,y0,z0)]
    back = ring(x0, y0,y1,z0,z1)
    edge = ring(x1-w, y0,y1,z0,z1)
    front = ring(x1, a,b,c,d)
    for k, brightness in enumerate((.52, .78, 1.12, .73)):
        p = [line[k:k+2] for line in (back, edge, front)]
        shade = value * np.array([.78*brightness, brightness, brightness*.54 + .48])[:, None]
        facet(m, p, np.minimum(253, shade), tint=tint)
    facet(m, [[front[0],front[1]], [front[3],front[2]]],
          [[value*.982], [value*1.012]], tint=tint)
    facet(m, [[back[1],back[0]], [back[2],back[3]]], value*.60)


def intake():
    m = Mesh('sp_intake')
    # Brushed frame and slow open louver blades. The internal shadow on each
    # blade is a real three-dimensional overlap viewed from below.
    block(m, -.1, 1.10, -31.8,31.8,-31.8,31.8, 77)
    for s in (-30.3,30.3):
        block(m, .2, 6.0, s-1.65,s+1.65,-31.8,31.8, 207, .42)
        block(m, .3, 5.93, -28.65,28.65,s-1.5,s+1.5, 211, .37)
        for z in (-29.,29.):
            cylinder(m, (5.95,s,z), X, [(0.,.51,.79),(.16,.42,.71),(.19,.04,.68)],
                     n=8, paint=False)
    for z in np.linspace(-26., 26., 11):
        profile = [(1.26,z+2.55,70), (5.64,z-.86,167), (5.6,z-1.53,202),
                   (4.72,z-1.88,119), (1.22,z+.87,66)]
        xyz = [[(x,-28.76,h), (x,28.76,h)] for x,h,_ in profile]
        facet(m, xyz, [[l] for _,_,l in profile])
    return m


def panel(display):
    m = Mesh('sp_service' + ('_display' if display else ''))
    block(m, -.08, 1.35, -24.,24.,0.,112., 132)
    block(m, 1.23, 2.81, -23.6,23.6,.62,14.4, 176, .35)
    block(m, 1.22, 2.80, -23.6,23.6,15.08,111.42, 213, .33)
    for a in range(5):
        z = 4.1 + 1.75*a
        block(m, 2.76, 2.86, -17.3,17.3,z,z+.64, 87)
    # Recessed latch with a small silver pull.
    block(m, 2.73, 2.91, 17.,20.3,39.,50., 95)
    block(m, 2.86, 3.28, 17.68,19.5,40.5,48.5, 169)
    if display:
        block(m, 2.58, 3.13, -16.8,16.8,72.,89., 151)
        block(m, 3.05, 3.24, -16.,16.,72.75,88.25, 59)
        # Quiet illuminated telemetry, no labels visible from across the room.
        for j,h in enumerate((1.1,1.4,1.4,2.,4.,5.,4.7,3.8,6.,5.,4.,2.,3.,5.3)):
            y = -13.1 + j*1.9
            block(m, 3.23, 3.29, y,y+1.36,75.,75.+h, 196, tint=.93)
        block(m, 3.23, 3.29, -13.1,1.4,84.3,85.0, 204)
        block(m, 3.23, 3.29, 10.,12.8,84.3,85., 227)
    return m


def _sign_face(label, name, width, height):
    # A quiet, neutral wayfinding plate. No duplicate decals or arrows.
    u, v = uv(1024, 256)
    base = 247 - v*8 - 13*np.exp(-v*60)
    image = Image.fromarray(np.uint8(np.stack((base-4,base-3,base-9), axis=2)))
    draw = ImageDraw.Draw(image)
    fonts = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts'
    size = int(10.0 * 256 / height)
    maxw = 775 if label != 'EXIT' else 768
    while True:
        font = ImageFont.truetype(str(fonts / 'segoeuib.ttf'), size)
        x0,y0,x1,y1 = draw.textbbox((0,0),label,font=font)
        if x1-x0 <= maxw or size < 48:
            break
        size -= 2
    color = (69,77,73)
    left = (1024 - (x1-x0) - (0 if label == 'EXIT' else 142)) * .5
    center = 512 if label == 'EXIT' else left + 142 + (x1-x0)*.5
    draw.text((center-(x0+x1)*.5, 128-(y0+y1)*.5), label, font=font, fill=color)
    if label == 'RESUPPLY':
        cx = left + 56
        draw.rectangle((cx-48,111,cx+48,145), fill=(127,161,10))
        draw.rectangle((cx-17,80,cx+17,176), fill=(127,161,10))
    if label == 'BATTLEMENTS':
        draw.polygon([(left,128),(left+49,79),(left+65,95),(left+42,117),
                      (left+99,117),(left+99,139),(left+42,139),(left+65,161),
                      (left+49,177)], fill=color)
    write_model_texture(name, np.asarray(image), clamp=True)


def signage(label):
    name = 'sp_' + label.lower()
    m = Mesh(name)
    width,height = {'EXIT':(48.,14.),'RESUPPLY':(60.,14.),'BATTLEMENTS':(66.,16.)}[label]
    _sign_face(label, name, width, height)
    w,h = width*.5, height*.5
    # Mount the printed face on an open bezel. A full coincident backing plate
    # previously competed with the ink in the depth buffer from across last.
    block(m, -.1, .80, -w-.75,w+.75,-h-.75,h+.75, 125, .19)
    for side in (-1,1):
        y = side*(w+.29)
        z = side*(h+.29)
        block(m, .76, 2.33, y-.36,y+.36,-h-.68,h+.68, 200, .12)
        block(m, .78, 2.30, -w+.05,w-.05,z-.36,z+.36, 206, .12)
    p = [[(2.46,-w,h),(2.46,w,h)],[(2.46,-w,-h),(2.46,w,-h)]]
    m.grid(name, smd(p), [[(0.,0.),(1.,0.)],[(0.,1.),(1.,1.)]], reverse=True)
    return m
