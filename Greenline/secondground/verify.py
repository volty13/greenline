"""Offline checks for secondground. Run with kit/python-portable/python.exe -B."""
from collections import Counter
import os
from pathlib import Path
import struct
import sys

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'kit')]
from mid import daylight
from room import Atlas, VMap
from secondground import ground
from source_map import decomp
from validation.assets import check_vtf
from validation.edges import shared_segments


def prior(s, keys, path):
    # Read just the affected lumps. Avoid materializing the embedded ZIP.
    with path.open('rb') as src:
        def read(index):
            src.seek(8+index*16)
            offset, length = struct.unpack('<II', src.read(8))
            src.seek(offset)
            return decomp(src.read(length)) if length else b''
        ids = list(keys)
        faces = np.frombuffer(read(7) or read(58), s.v.faces.dtype)
        assert np.array_equal(faces[ids], s.v.faces[ids])
        assert all(faces['lofs'][ids] >= 0)
        data = read(35)
        n, = struct.unpack_from('<I', data)
        assert 4+16*n <= len(data)
        for j in range(n):
            tag, _, ver, ofs, size = struct.unpack_from('<4sHHii', data, 4+16*j)
            if tag == b'prpd' and ver == 4:
                src.seek(ofs)
                return decomp(src.read(size))
    raise AssertionError('Missing dprp v4')


def assets(specs):
    for key in ('sg_court', 'sg_tread', 'sg_track', 'sg_apron'):
        name, w, h, *_ = specs[key]
        path = ground.HERE / 'tf/materials' / name
        raw = path.with_suffix('.vtf').read_bytes()
        assert check_vtf(raw, name) == (w, h, False)
        text = path.with_suffix('.vmt').read_text().lower()
        assert name in text and 'lightmappedgeneric' in text and '$envmap' not in text
        if key == 'sg_apron':
            # Verify grass match at both ends on both sets of brush cuts.
            atlas = np.frombuffer(raw, 'u1')[-w*h*3:].reshape(h, w, 3)
            x = np.arange(w)[None,:] + 1952*2
            y = np.arange(h)[:,None] + 2576*2
            expected = ground.mid_tile('mg_meadow')[y % 1024, x % 1024]
            changed = np.any(expected != atlas, axis=2).any(axis=0)
            assert np.all((x[0,changed] > 2128*2) & (x[0,changed] < 2352*2))


def edges(s, keys, specs):
    def trace(i, p):
        a = ground.axes(s, i, keys[i], *specs[keys[i]][-2:])
        assert np.isfinite(a).all() and abs(np.cross(*a[:,:3]) @ s.v.norm[i]) > .1
        return (p - s.pivot[i]) @ a[:, :3].T + a[:, 3]

    for i, key in keys.items():
        uv = trace(i, s.xyz[i])
        if i in ground.STEPS:
            assert abs(uv[:,1].min()) < .005 and abs(uv[:,1].max()-64) < .005
        elif i in ground.APRON or i in ground.COURT:
            assert uv.min() >= 16 and (uv <= np.array(specs[key][1:3])-16).all()
        elif i in (3198, 3199):
            # The small pickup shelf is a pale landing set in the dark lane.
            assert key == 'mg_stone'
            p = s.xyz[i]
            p = p[:, :2] * np.sign(s.c[i,1])
            # Its right rear corner is the start of the diagonal wall.
            assert ground.field_at(*p.T).max() < .01

    count = Counter()
    for i, j, a, b in zip(*shared_segments(list(keys), s.xyz)):
        k = keys[i]
        if keys[j] != k:
            continue
        p = np.linspace(a,b,13)
        diff = abs(trace(i,p)-trace(j,p))
        assert diff.max() < .02, (i,j,k,diff.max())
        count[k] += 1
    print('UV-continuous spans', dict(count))


def landings(s):
    # Test the full straight approach and entire real overlap between terrain
    # and steel rails on each ramp. The rail width alternates by 0.7 HU.
    for x0,x1 in ((608,912), (1408,1664), (2048,2288)):
        clearance = ground.field_at(np.arange(x0,x1+1), 1600)
        assert clearance.max() < -12., (x0, x1)
    count = 0
    for i in ground.TRACK:
        if abs(s.lo[i,2]-440.) > .05:
            continue
        x0 = 1200 if abs(s.c[i,0]) < 1600 else 1968
        u = np.linspace(-124, 52 if x0 == 1200 else 40, 181)
        p = s.xyz[i][:, :2] * np.sign(s.c[i,1])
        off = (p[:,0]-x0-p[:,1]+2096)/np.sqrt(2)
        for width in (off.min(), off.max()):
            x = x0 + (u+width)/np.sqrt(2)
            y = 2096 + (u-width)/np.sqrt(2)
            d, taper, w = ground.paving(x, y)
            assert np.max(abs(d*(1+taper)+11.25)) < .02, (i, width)
            assert np.min(w) > .999
            outside = np.sign(width)*64*np.sqrt(2)
            x = x0 + (u+outside)/np.sqrt(2)
            y = 2096 + (u-outside)/np.sqrt(2)
            assert abs(ground.field_at(x,y)).max() < .02, i
            count += 1
    assert count == 8
    print('Aligned ramp rails', count)


def terrain(s):
    for side in (-1, 1):
        filled = np.zeros((2048,4096), 'u1')
        for i in ground.COURT:
            if side*s.c[i,1] < 0:
                continue
            grid = daylight.terrain(s, i)
            sl, p = ground.sample(s, i, grid)
            assert np.min(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0))[...,2]) > 0
            assert np.max(abs(p[0,0]-grid[-1,-1])) < 1
            assert np.max(abs(p[-1,-1]-grid[0,0])) < 1
            filled[sl] += 1
        assert filled.max() == 1 and filled.sum() == (1856*704+512*256)*4
    print(f'{filled.sum():,} texels each side, no holes or inverted triangles')


def run():
    work = ROOT / 'build/passages'
    s = Atlas(VMap(work/'stock.bsp'))
    keys, specs = ground.select(s), ground.specs()
    detail = prior(s, keys, work/'cp_process_f12.bsp')
    pruned = ground.prune_details(detail)
    assert len(detail)-len(pruned) == 4988*52 and ground.prune_details(pruned) == pruned
    print(len(keys), 'new surfaces, 4988 obsolete detail sprites removed')
    assets(specs)
    edges(s, keys, specs)
    landings(s)
    terrain(s)


if __name__ == '__main__':
    run()
