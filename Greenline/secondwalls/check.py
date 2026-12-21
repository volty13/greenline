"""Offline second yard QA. Run kit/python-portable/python.exe -B secondwalls/check.py."""
import json
import os
from pathlib import Path
import struct
import sys
os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'kit')]
from room import Atlas, VMap
from secondground import ground
from secondpoint import point
from secondwalls import surfaces
from validation.edges import shared_segments


def check():
    stock = VMap(ROOT/'build/passages/stock.bsp')
    old = VMap(surfaces.PREVIOUS)
    s = Atlas(stock)
    keys = surfaces.select(s)
    specs = surfaces.specs()
    ids = list(keys)
    assert np.all(old.mats[ids] == stock.mats[ids])
    assert np.all(old.faces['lofs'][ids] == stock.faces['lofs'][ids])
    others = (set(ground.select(s)) | set(point.select(s))
              | set(json.loads((ROOT/'secondglass/hide.json').read_text())))
    assert not others.intersection(ids)

    # Check even slightly beyond the selector box. Exclude tools, the
    # respawn gates and displacement surfaces handled by other packages.
    x, y, z = s.c.T
    x = x*np.sign(y)
    available = ((x >= -512) & (x <= 3700) & (abs(y) >= 1024) & (abs(y) <= 3700)
                 & (z > 192) & (z < 1800) & (old.mats == stock.mats)
                 & (stock.faces['disp'] < 0) & (stock.faces['lofs'] >= 0)
                 & ~np.char.startswith(s.skins, 'tools') & (s.skins != 'no_entry')
                 & (s.typ != 'func_respawnroomvisualizer'))
    expected = set(np.flatnonzero(available)) - others
    assert expected == set(ids), sorted(expected.symmetric_difference(ids))
    for name, w, h, *_ in specs.values():
        path = 'materials/' + name
        old.zip.getinfo(path + '.vmt')
        with old.zip.open(path + '.vtf') as f:
            assert struct.unpack_from('<HH', f.read(20), 16) == (w, h), name

    axes = {}
    for i, key in keys.items():
        _, w, h, sw, sh = specs[key]
        a = axes[i] = surfaces.axes(s, i, key, sw, sh)
        assert np.isfinite(a).all() and abs(np.cross(*a[:,:3]) @ stock.norm[i]) > .1, i
        if key == 'hatch':
            uv = stock.poly(i) @ a[:,:3].T + a[:,3]
            assert np.allclose(uv.min(0), [0, 0], atol=.01), i
            assert np.allclose(uv.max(0), [w, h], atol=.01), i

    # End points and midpoints on common edges must give identical tile
    # phase. Include packed passage returns on the same plane, particularly
    # the small split faces at the choke entrance.
    family = {'wall', 'band'}
    cladding = [i for i in ids if keys[i] in family]
    for i in np.flatnonzero(np.isin(old.mats, [specs[k][0] for k in family])):
        if abs(y[i]) < 1000 or x[i] < -600 or x[i] > 3690:
            continue
        cladding.append(i)
        axes[i] = old.tinfo[old.faces[i]['tx'],:8].reshape(2,4)
        keys[i] = 'band' if old.mats[i] == specs['band'][0] else 'wall'

    def trace(i, p):
        a = axes[i]
        uv = (p - s.pivot[i]) @ a[:,:3].T + a[:,3]
        row = uv[:,1] % 2048
        lime = (keys[i] == 'band') & (row > 1410) & (row < 1677)
        return uv, lime

    checked = 0
    for i, j, a, b in zip(*shared_segments(cladding, s.xyz)):
        if stock.norm[i] @ stock.norm[j] < .99999 or (i not in ids and j not in ids):
            continue
        p = np.linspace(a, b, 17)
        u, m = trace(i, p)
        v, n = trace(j, p)
        err = abs((u-v+256)%512-256)
        assert err.max() < .05, (i, j, 'phase', err.max())
        # A vertical green panel terminates deliberately at the pier sill.
        sill = abs(a[0]) == abs(b[0]) == 2400 and a[2] == b[2] == 704
        assert sill or np.array_equal(m, n), (i, j, 'accent')
        checked += 1
    print(len(ids), 'untouched architectural faces,', checked, 'continuous joints,',
          len(specs), 'packed material pairs,', sum(k == 'hatch' for k in keys.values()),
          'fitted hatches')


if __name__ == '__main__':
    check()
