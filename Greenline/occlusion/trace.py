"""Greenline ambient occlusion, offline and local to the last-point light bake.

Use one array covering all RED-coordinate receivers, with matching outward
normals. Receiver positions can include both teams in canonical coordinates.
The float32 result is 0 for open and tends to 1 in tight, fully enclosed spaces.

The wire boundary is C ABI, with only numpy and an installed x64 Rust toolchain.
Generated DLL and cache stay in this source directory, outside the playable BSP.
"""
from pathlib import Path
import ctypes as ct
import functools
import hashlib
import math
import os
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
SRC = HERE / 'trace.rs'
DLL = HERE / 'gl_trace.dll'


def _build():
    if DLL.exists() and DLL.stat().st_mtime_ns >= SRC.stat().st_mtime_ns:
        return
    subprocess.run([
        'rustc', '--edition', '2021', '--crate-name', 'gl_trace',
        '--crate-type', 'cdylib', '-C', 'opt-level=3',
        '-C', 'target-feature=+crt-static', '-C', 'target-cpu=native',
        '-C', 'panic=abort', '-C', 'strip=symbols',
        '-o', DLL.name, SRC.name,
    ], cwd=HERE, check=True)
    for name in ('gl_trace.dll.lib', 'gl_trace.dll.exp', 'gl_trace.pdb'):
        (HERE / name).unlink(missing_ok=True)


@functools.lru_cache(maxsize=1)
def _load():
    _build()
    lib = ct.CDLL(str(DLL))
    run = lib.gl_occlude
    p, u, f = ct.c_void_p, ct.c_size_t, ct.c_float
    run.argtypes = [p, u, p, p, u, p, f, f, u, u]
    run.restype = ct.c_int
    return run


def triangles(s, *, props=False):
    """Fan triangulate the original convex world polygons on RED.

    Both faces of a wall may occlude. Glazing, grilles, painted invisible
    layers, trusses with alpha cutouts, tool volumes and dynamic spawn doors
    are omitted. Optionally add the opaque Greenline fittings. This reads
    compiled local models and needs no engine access.
    """
    from design import material
    pieces = []
    for i in s.ids:
        if s.side[i] < 0 or s.typ[i] not in ('world', 'func_brush', 'func_illusionary'):
            continue
        if s.v.faces['disp'][i] != -1:
            continue
        k = material(s, i)
        if k in (None, 'glassclear', 'boothglass', 'hidden', 'grate', 'truss'):
            continue
        if s.skins[i].startswith(('metalgrate', 'glasswindow')):
            continue
        p = s.xyz[i]
        pieces.extend((p[0], p[j], p[j+1]) for j in range(1, len(p)-1))
    world = np.ascontiguousarray(pieces, dtype=np.float32).reshape((-1, 3, 3))
    if props:
        from occlusion.fittings import fittings
        return np.concatenate([world, fittings(s)])
    return world


def receivers(s, xyz, face_ids, margin=.35):
    """Keep extrapolated edge luxels on the receiver side of corners.

    Source lightmaps extend to integer texel boundaries. Some fringe texels
    therefore fall outside the actual brush face. For ambient contact alone,
    move them to the nearest point of the face and just inside the boundary.
    This avoids baking a sample from the wrong side of an adjoining wall.
    """
    f = np.asarray(face_ids).reshape(-1)
    pos = np.array(xyz, dtype=np.float32, order='C', copy=True)
    if pos.shape!=(len(f),3) or margin<0:
        raise ValueError('Invalid receiver array or margin.')
    if not len(f):
        return pos
    starts = np.r_[0, np.flatnonzero(f[1:]!=f[:-1])+1, len(f)]
    for l,r in zip(starts[:-1], starts[1:]):
        i = f[l]
        pts = pos[l:r]
        v = (s.xyz[i] * s.flip[i]).astype('f')
        ctr = v.mean(0)
        edge = np.roll(v, -1, axis=0)-v
        dist = np.einsum('ij,ij->i',edge,edge)
        valid = dist > 1e-6
        v,edge,dist = v[valid],edge[valid],dist[valid]
        if len(v)<3:
            continue
        inward = np.cross(edge,s.nrm[i].astype('f')) / np.sqrt(dist[:,None])
        inward *= np.sign(np.einsum('ij,ij->i',ctr-v,inward))[:,None]
        plane = np.einsum('ij,ij->i',v,inward)
        bad = (pts @ inward.T - plane).min(1) < margin
        if not bad.any():
            continue
        # Closest point among the finite boundary segments.
        q = pts[bad]
        u = np.einsum('ijk,jk->ij',q[:,None]-v,edge)/dist
        projected = v+np.clip(u,0.,1.)[:,:,None]*edge
        delta = projected-q[:,None]
        nearest = np.einsum('ijk,ijk->ij',delta,delta).argmin(1)
        p = projected[np.arange(len(q)),nearest]
        # Solve the most violated half-space first. Collinear fragments of the
        # same edge impose a single correction, even at T-junctions.
        limit = min(margin, .48*float((ctr @ inward.T - plane).min()))
        for _ in range(4):
            gaps = p @ inward.T - plane
            edge_id = gaps.argmin(1)
            inset = np.maximum(0.,limit - gaps[np.arange(len(q)),edge_id])
            if inset.max() < .0005:
                break
            p += inset[:, None] * inward[edge_id]
        pts[bad] = p
    return pos


def _digest(*arrs):
    h = hashlib.blake2b(digest_size=24)
    h.update(SRC.read_bytes())
    for a in arrs:
        h.update(repr((a.dtype.str, a.shape)).encode('ascii'))
        h.update(memoryview(a).cast('B'))
    return h.digest()


def trace(soup, xyz, normals, *, radius=100., bias=.25, rays=64, workers=None, cache=False):
    """Trace custom triangles with the same interface as sample()."""
    tri = np.ascontiguousarray(soup, dtype=np.float32)
    pos = np.ascontiguousarray(xyz, dtype=np.float32)
    nor = np.ascontiguousarray(normals, dtype=np.float32)
    if pos.ndim != 2 or pos.shape[1] != 3 or nor.shape != pos.shape:
        raise ValueError('Receiver positions and normals must both be [N,3].')
    if tri.ndim != 3 or tri.shape[1:] != (3, 3):
        raise ValueError('Expected triangle soup of shape [M,3,3].')
    if not len(pos) or not len(tri):
        return np.zeros(len(pos), np.float32)
    if not all(np.isfinite(a).all() for a in (tri,pos,nor)):
        raise ValueError('Non-finite receiver or scene geometry.')
    if not (math.isfinite(radius) and 0 <= bias < radius and 1 <= int(rays) <= 4096):
        raise ValueError('Invalid AO quality or radius.')
    lengths = np.sqrt(np.einsum('ij,ij->i', nor, nor))
    if (lengths < 1e-6).any():
        raise ValueError('Each receiver needs a nonzero normal.')
    nor = np.ascontiguousarray(nor / lengths[:, None])
    workers = min(10, max(1, (os.cpu_count() or 2)-2)) if workers is None else int(workers)
    if not 1 <= workers <= 32:
        raise ValueError('workers must be between 1 and 32')
    if cache:
        key = _digest(tri, pos, nor, np.asarray([bias, radius, rays], np.float64))
        path = HERE / 'ao_cache.bin'
        if path.is_file():
            with path.open('rb') as f:
                if f.read(len(key)) == key:
                    out = np.fromfile(f, np.float32)
                    if len(out)==len(pos) and ((out>=0.) & (out<=1.)).all():
                        return out
    out = np.empty(len(pos), np.float32)
    status = _load()(
        tri.ctypes.data, len(tri), pos.ctypes.data, nor.ctypes.data, len(pos),
        out.ctypes.data, radius, bias, int(rays), workers,
    )
    if status or not ((out>=0.) & (out<=1.)).all():
        raise RuntimeError(f'Native light baker failed with code {status}.')
    if cache:
        tmp = HERE / f'ao_cache.{os.getpid()}.{time.time_ns()}.tmp'
        try:
            with tmp.open('wb') as f:
                f.write(key)
                out.tofile(f)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    return out


def sample(s, xyz, normals, *, radius=100., bias=.25, rays=64, workers=None,
           cache=True, props=False, face_ids=None):
    """One deterministic AO value in [0,1] per receiver in canonical coordinates."""
    if face_ids is not None:
        xyz = receivers(s, xyz, face_ids)
    return trace(triangles(s, props=props), xyz, normals, radius=radius, bias=bias,
                 rays=rays, workers=workers, cache=cache and len(xyz)>=4096)


if __name__ == '__main__':
    sys.path.insert(0,str(HERE.parent))
    from room import Atlas, VMap
    s = Atlas(VMap())
    soup = triangles(s)
    n = int(sys.argv[1]) if len(sys.argv)>1 else 100_000
    rng = np.random.default_rng(42)
    a = soup[:,1]-soup[:,0]
    b = soup[:,2]-soup[:,0]
    w = np.linalg.norm(np.cross(a,b),axis=1).astype(float)
    pick = rng.choice(len(soup), n, p=w/w.sum())
    pick.sort()
    points = soup[pick]
    u,v = rng.random((2,n,1)).astype('f')
    u = np.sqrt(u)
    pos = (1-u)*points[:,0]+u*((1-v)*points[:,1]+v*points[:,2])
    nor = -np.cross(a,b)[pick]
    t = time.perf_counter()
    ao = trace(soup,pos,nor)
    elapsed = time.perf_counter()-t
    print(f'{len(soup)} triangles, {n} points, 64 rays per point, {elapsed:.3f}s')
    print('AO percentiles', np.percentile(ao,[0,10,25,50,75,90,95,99,100]).round(4))
