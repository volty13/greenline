"""Approximate a first-person view against BSP brush faces without launching TF2.

This view is for finding unpainted brush faces. It deliberately omits static props,
overlays, transparency and engine-specific PVS and culling decisions.
"""
import math
import numpy as np
from assets import in_last, require


def brush_geometry(v):
    entities = {int(e['model'][1:]): e for e in v.ents if e.get('model', '').startswith('*')}
    polygons = []
    renderable = []
    for model_id, model in enumerate(v.models):
        e = entities.get(model_id, {})
        offset = np.fromstring(e.get('origin', '0 0 0'), sep=' ')
        included = not model_id or e.get('classname') in ('func_brush', 'func_illusionary', 'func_door')
        for face_id in range(model['first'], model['first'] + model['n']):
            mat = str(v.mats[face_id])
            visible = included and not mat.startswith(('tools/', 'toolspro/', 'overlays/no_entry'))
            assert face_id == len(polygons)
            polygons.append(v.poly(face_id) + offset)
            renderable.append(visible)
    centers = np.array([p.mean(axis=0) for p in polygons])
    return polygons, centers, np.array(renderable)


def clip(poly):
    below = poly[:, 2] < 2.0
    if not below.any():
        return poly
    points = []
    for a, b in zip(np.roll(poly, 1, axis=0), poly):
        if (a[2] < 2.) != (b[2] < 2.):
            points.append(a + (b - a) * (2 - a[2]) / (b[2] - a[2]))
        if b[2] >= 2.:
            points.append(b)
    return np.array(points)


def project(geometry, side, pose=None, width=384):
    polygons, centers, renderable = geometry
    eye = np.array([2920.162 * side, 847.659 * side, 641.878])
    pitch, yaw = np.radians([.963, 35.958 + (180 if side < 0 else 0)])
    if pose is not None:
        eye = np.array(pose[:3])
        pitch, yaw = np.radians(pose[3:5])
    sp, sy = math.sin(pitch), math.sin(yaw)
    cp, cy = math.cos(pitch), math.cos(yaw)
    camera = np.array([[sy, -cy, 0], [sp * cy, sp * sy, cp], [cp * cy, cp * sy, -sp]])
    x, y, z = centers.T
    valid = renderable & (x*side > 2350) & (x*side < 4780) & (y*side > 0) & (y*side < 2900) & (z < 1670)
    height = width * 9 // 16
    focal = height * (2/3)
    depth = np.zeros((height, width))
    owner = np.full((height, width), -1, np.int32)
    for i in np.flatnonzero(valid):
        view = (polygons[i] - eye) @ camera.T
        if view[:, 2].max() < 2.:
            continue
        view = clip(view)
        if len(view) < 3:
            continue
        # Interpolate inverse depth linearly over each projected triangle.
        pts = view[:, :2] * [focal, -focal] / view[:, 2:] + [width/2, height/2]
        low, high = pts.min(axis=0), pts.max(axis=0)
        if high[0] < 0 or high[1] < 0 or low[0] >= width or low[1] >= height:
            continue
        invz = 1. / view[:, 2]
        for j in range(1, len(pts) - 1):
            corners = [0, j, j+1]
            tri = pts[corners]
            x0, y0 = np.floor(np.maximum(tri.min(axis=0), 0)).astype(int)
            x1, y1 = np.ceil(np.minimum(tri.max(axis=0), [width, height])).astype(int)
            if x1 <= x0 or y1 <= y0:
                continue
            a = tri[1] - tri[0]
            b = tri[2] - tri[0]
            area = a[0]*b[1] - a[1]*b[0]
            if abs(area) < 1e-8:
                continue
            yy, xx = np.ogrid[y0:y1, x0:x1]
            dx, dy = xx + .5 - tri[0, 0], yy + .5 - tri[0, 1]
            s = (b[1]*dx - b[0]*dy) / area
            t = (a[0]*dy - a[1]*dx) / area
            q = invz[corners]
            current = depth[y0:y1, x0:x1]
            d = q[0] + (q[1]-q[0])*s + (q[2]-q[0])*t
            replace = (s >= -1e-7) & (t >= -1e-7) & (s+t <= 1+1e-7) & (d > current)
            current[replace] = d[replace]
            owner[y0:y1, x0:x1][replace] = i
    return owner


def inspect_sightlines(base, new, stats, warn, baseline):
    geometry = brush_geometry(base)
    x, y, z = geometry[1].T
    changed = base.mats != new.mats
    # Compare outside the playable changes, even when the new map repacks samples.
    outside = ~in_last(geometry[1])
    require(not (outside & changed).any(), 'Materials changed on faces outside the last rooms')
    for fl, light, mode in [(7, 8, 'LDR'), (58, 53, 'HDR')]:
        old = np.frombuffer(base.lumps[fl], base.faces.dtype)
        newfaces = np.frombuffer(new.lumps[fl], new.faces.dtype)
        for field in ('tx', 'style', 'lmin', 'lsize'):
            require(np.array_equal(old[field][outside], newfaces[field][outside]),
                    f'{mode} field {field} changed outside last')
        size = ((old['lsize'] + 1).prod(axis=1) * (1 + 3 * ((base.tflags[old['tx']] & 0x800) != 0))
                * (old['style'] != 255).sum(axis=1) * 4)
        a = memoryview(base.lumps[light])
        b = memoryview(new.lumps[light])
        affected = []
        for i in np.flatnonzero(outside & (old['lofs'] >= 0)):
            p, q = int(old['lofs'][i]), int(newfaces['lofs'][i])
            if a[p-4:p+size[i]] != b[q-4:q+size[i]]:
                affected.append(int(i))
        require(not affected, f'{mode} lighting changed outside last on {len(affected)} faces: {affected[:6]}')
    stats.append(f'{outside.sum()} faces outside the last rooms retain original texture and lightmap data')
    # When the baker appends lightmaps, all unpainted records can be proven
    # untouched directly, including ones inside the conservative room envelope.
    stock = ~changed
    if all(new.lumps[i].startswith(base.lumps[i]) for i in (8,53)) and all(
        np.array_equal(np.frombuffer(base.lumps[i],base.faces.dtype)[stock],
                       np.frombuffer(new.lumps[i],new.faces.dtype)[stock]) for i in (7,58)):
        stats.append(f'All {stock.sum()} stock face records and both original lighting buffers retained')
    inside = (x*y > 0) & (abs(x) >= 2600) & (abs(x) <= 4310) & (abs(y) >= 185) & (abs(y) <= 2500)
    escaped = np.flatnonzero(changed & ~inside)
    if len(escaped):
        warn(f'{len(escaped)} material changes outside the last-room envelope: '
             f'{[(int(i), geometry[1][i].round().astype(int).tolist()) for i in escaped[:5]]}')
    for side, label in ((1, 'RED'), (-1, 'BLU')):
        view = project(geometry, side)
        pixels = np.bincount(view[view >= 0], minlength=len(changed))
        total = max(1, int(pixels.sum()))
        painted = int(pixels[changed].sum()) / total
        stats.append(f'{label} last: {(changed & (x*side > 0)).sum()} retextured faces, '
                     f'{painted:.2%} of estimated first-person brush pixels changed')
        if not baseline and painted < .95:
            warn(f'{label} estimated brush coverage below 95%')
        # Report face IDs even when the original texture is intentionally kept.
        missing = np.flatnonzero(~changed & (pixels > total * .001))
        if missing.size and not baseline:
            top = sorted(missing, key=lambda i: -pixels[i])[:8]
            stats.append('  Stock faces above 0.1%: ' + ', '.join(
                f'#{i} {new.mats[i]} ({pixels[i]/total:.2%})' for i in top))

