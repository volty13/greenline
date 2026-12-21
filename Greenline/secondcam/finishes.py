"""Measure the actual StudioMDL triangles at the choke and behind second's glass."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'kit')]
from occlusion.fittings import model, place
from props import PROP
from secondglass.survey import ROOMS
from source_map import VMap
from midcargo.verify import paint


def meshes(bsp):
    """Check the compiled payload and both transforms, including rotated glass."""
    bodies = {}
    packets = (('secondtrim', 'unique'), ('secondglass', 'props'))
    for package, manifest in packets:
        folder = ROOT / package
        for key, pos, ang, *_ in json.loads((folder / (manifest + '.json')).read_text()):
            if not key.startswith(('syc_clinic_', 'syc_station_', 'yg_upper', 'yg_trio', 'yg_gallery')):
                continue
            path = folder / 'tf/models/greenline' / (key + '.mdl')
            bodies[key] = model(path)
            if bsp:
                for suffix in ('.mdl', '.dx90.vtx', '.vvd'):
                    part = path.with_suffix(suffix)
                    assert bsp.zip.read('models/greenline/' + part.name) == part.read_bytes(), key
            if key.endswith('_pane') and not key.startswith('yg_trio'):
                assert b'yg_seaglass\0' in path.read_bytes(), key
            if not bsp:
                yield key, place(bodies[key], pos, ang)
                if package == 'secondglass':
                    yield key, place(bodies[key], np.array(pos)*[-1,-1,1], [0,ang[1]+180,0])
    if bsp:
        _, names, _, _, records = bsp.parse_props()
        for row in PROP.iter_unpack(records):
            name = Path(names[row[6]]).stem
            if name in bodies:
                assert row[9] == 0, name
                yield name, place(bodies[name], row[:3], row[3:6])


def lip(tri, name):
    """Intersect the front of the cap at three heights, including the two mitres."""
    clinic = 'clinic' in name
    x = 864 if clinic else 608
    sign = -1 if clinic else 1
    end = 1552 if clinic else 1632
    delta = 11*(np.sqrt(2)-1)
    # Corner intersections of the projected 11-unit profile, facing mid.
    path = np.array([(x + sign*11, end), (x + sign*11, 1072-delta),
                     (x - sign*(48-delta), 1013), (1024 if clinic else 448, 1013)])
    for p, q in zip(path, path[1:]):
        length = np.linalg.norm(q-p)
        along = (q-p)/length
        local = tri[:,:,:2]-p
        at_wall = np.max(np.abs(local @ [along[1],-along[0]]), axis=1) < .003
        u, h = local[at_wall] @ along, tri[at_wall,:,2]
        for z in (888., 891., 894.):
            a, b = np.roll(u,1,1), np.roll(h,1,1)
            mask = (h > z) != (b > z)
            point = (a[mask]-u[mask])*(z-h[mask])/(b[mask]-h[mask])+u[mask]
            segments = np.sort(point.reshape(-1,2),axis=1)
            edge = 0.
            for lo, hi in sorted(segments.tolist()):
                assert lo <= edge+.005, (name,p,q,z,'break in lip',edge,lo)
                edge = max(edge,hi)
            assert edge >= length-.005, (name,p,q,z,'cut short',edge,length)


def inspect(bsp=None):
    seen = set()
    for name, tri in meshes(bsp):
        team = int(np.sign(tri[:,:,0].mean()))
        assert team and (name,team) not in seen
        seen.add((name,team))
        tri = tri * [team, team, 1.]
        if name.startswith('syc_'):
            assert name.endswith('_r' if team > 0 else '_b')
            lip(tri, name)
            continue
        room = next(r for r in ROOMS if r.name == name.split('_')[1])
        local = (tri-room.front) @ room.axes.T + [room.w/2., 0., room.h/2.]
        if name == 'yg_trio':
            boards = local[(abs(local[:,:,1]-118.94)<.002).all(axis=1)]
            assert len(boards) == 14
            for i in range(7):
                x = 102.+7*i
                slat = boards[abs(boards[:,:,0].min(axis=1)-x)<.002]
                assert len(slat) == 2
                assert np.allclose(slat.min(axis=(0,1)), [x,118.94,.04], atol=.002)
                assert np.allclose(slat.max(axis=(0,1)), [x+5,118.94,127.96], atol=.002)
        if name == 'yg_upper':
            assert np.isclose(local[:,:,1].max(), 80.)
            # Even a full-height white fin would have vertices above and
            # below the aperture. Test triangle extents, not vertex centres.
            inside = ((local.min(axis=1)<[248.,79.,59.]) &
                      (local.max(axis=1)>[8.,7.,4.])).all(axis=1)
            assert not inside.any(), (name,team,'obstructed room')
            lights = local[(local[:,:,2]>59).all(1) & (local[:,:,1]>10.).all(1) &
                           (local[:,:,1]<79.).all(1)]
            assert np.allclose([lights[:,:,0].min(), lights[:,:,0].max()],
                               [62.65,193.35],atol=.002)
        if name in ('yg_upper_pane','yg_gallery_pane'):
            pane = local[local[:,:,0].max(axis=1)<257]
            xx = np.unique(np.round(pane[:,:,0],2))
            assert len(pane) == 6 and np.allclose(xx, np.linspace(2.67,253.33,4),atol=.01)
            assert np.allclose(pane[:,:,1], 2.42, atol=.002)
    assert len(seen) == 16, seen
    if bsp:
        # The two rooms share the same 64-unit wall height. Compare all
        # columns, including both returns where they meet the rear panel.
        for key in ('yg_upper_back', 'yg_gallery_back', 'yg_upper_left', 'yg_upper_right'):
            w,h = (512,128) if key.endswith('back') else (256,256)
            pixels = paint(bsp.zip,key,w,h).astype(int)
            band = pixels[:,:,1]-pixels[:,:,2] > 65
            start = np.argmax(band,axis=0)
            end = h-np.argmax(band[::-1],axis=0)
            assert np.all(np.abs(start-h*.16) < 2), key
            assert np.all(np.abs(end-h*.43) < 2), key
            assert np.array_equal(end-start,band.sum(axis=0)), key
    print('Four continuous choke ledges, 14 full-height slats, two clear upper rooms and matching panes.')


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('bsp', type=Path, nargs='?')
    path = args.parse_args().bsp
    inspect(VMap(path) if path else None)
