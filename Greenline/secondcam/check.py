"""Check the Process second-point photos and actual Soldier walks.

Run without arguments for an offline check of the camera file and walk starts.
Use --photos RUN [RUN ...] to verify registered captures, or --walk RUN for
secondwalk. RUN is the subdirectory name under qa.
"""
import argparse
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'kit')]
from passages.check_play import capture, positions
from source_map import VMap


def route(name):
    rows = {}
    for line in (ROOT / 'qa' / (name + '.txt')).read_text().splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        key, cmd = line.split(':', 1)
        assert re.fullmatch('[a-z0-9]+', key) and key not in rows, key
        match = re.search(r'setpos_exact ([^;]+);setang ([^;]+)', cmd)
        if match:
            row = np.array(' '.join(match.groups()).split(), float)
            assert row.shape == (6,) and np.isfinite(row).all(), key
            row[2] += 68.
        else:
            assert name == 'secondwalk', line
            row = None
        rows[key] = row
    return rows


def offline(bsp, photos, walk):
    for key, pose in (photos | walk).items():
        if pose is None:
            continue
        i = 0
        while i >= 0:
            node = bsp.nodes[i]
            plane = bsp.planes[node['plane']]
            i = node['ch'][int(plane[:3] @ pose[:3] < plane[3])]
        leaf = bsp.leaves[-i-1]
        assert leaf['cluster'] >= 0 and not leaf['contents'] & 1, (key, leaf)
    print(f'{len(photos)} camera eyes and {sum(p is not None for p in walk.values())} '
          'walk starts in open BSP leaves')


def frames(run, route, width=None):
    folder, log = capture(run)
    assert 'Server shutting down' in log and 'class=3' in log, run
    # The session records play, wideview and mirror before the requested route.
    actual = positions(log)[3:3+len(route)]
    assert actual.shape == (len(route), 6) and np.isfinite(actual).all(), run
    for key in route:
        with Image.open(folder / (key + '.png')) as im:
            if width:
                assert im.width == width and im.width * 9 == im.height * 16, (key, im.size)
            im.thumbnail((640, 360))
            samples = np.asarray(im.convert('RGB'))
            assert samples.std() > 8, (key, 'flat frame')
            r, g, b = np.moveaxis(samples, 2, 0)
            assert ((r > 220) & (b > 218) & (g < 35)).mean() < .0007, (key, 'magenta')
    return actual, log


def photos(run, shots, width=2560):
    actual, _ = frames(run, shots, width)
    error = actual - np.stack(list(shots.values()))
    error[:, 3:] = (error[:, 3:] + 180.) % 360. - 180.
    for name, delta in zip(shots, error):
        assert np.max(abs(delta)) < .02, (name, delta)
    print(f'{run} passed {len(shots)} photos at {width} by {width * 9 // 16}. '
          f'Largest registration error {np.max(abs(error)):.5f}')


def on_point(bsp, team, eye):
    # The two original capture volumes have different top planes. Both are
    # convex with clipped corners, so check the eye against every face.
    area = next(e for e in bsp.ents if e.get('classname') == 'trigger_capture_area'
                and e.get('area_cap_point') == 'cp_' + team + '2')
    model = bsp.models[int(area['model'][1:])]
    faces = bsp.faces[model['first']:model['first'] + model['n']]
    planes = bsp.planes[faces['planenum']]
    return np.all(planes[:, :3] @ eye <= planes[:, 3] + .02)


def movement(run, steps, bsp):
    rows, log = frames(run, steps)
    assert log.rfind('noclip OFF') > log.rfind('noclip ON'), 'walk mode required'
    views = dict(zip(steps, rows[:, :3]))
    for key, start in steps.items():
        if start is None:
            continue
        stem = key.removesuffix('start')
        team = stem[-3:]
        path = np.array([xyz for k, xyz in views.items() if k.startswith(stem)])
        road = stem.startswith(('west', 'east'))
        if road:
            # Drop onto the undulating terrain under gravity before moving.
            assert np.max(abs(path[0,:2] - start[:2])) < 1., (key, path[0])
            assert 435 < path[0,2] - 68 < 470, (key, path[0])
        else:
            assert np.max(abs(path[0] - start[:3])) < 1., (key, path[0])
        path *= [1, 1, 1] if team == 'red' else [-1, -1, 1]
        path[:, 2] -= 68.
        x, y, z = path.T
        if stem.startswith(('cap', 'twin')):
            assert on_point(bsp, team, views[stem+'stop']), (stem, 'outside point', path)
            assert np.ptp(x) < 3 and abs(y[-1]-y[0]) > 460, (stem, path)
            assert z[-1] >= 767 and np.min(np.diff(z)) > -2, (stem, path)
        elif road:
            assert x[1] > x[0] + 85 and y[1] > y[0] + 85, (stem, path)
            assert abs((x[1]-x[0])-(y[1]-y[0])) < 6, (stem, path)
            assert z[1] > z[0] + 12 and z.max() >= 575.5, (stem, path)
        elif stem.startswith('drop'):
            assert y[-1] > 1820 and z[-1] < 540, (stem, path)
        elif stem.startswith('roll'):
            assert x[-1] > 2688 and abs(z[-1]-576) < 2, (stem, path)
        elif stem == 'loftred':
            assert y[-1] > 2080 and abs(z[-1]-704) < 2, path
        elif stem == 'pitblu':
            assert y[-1] > 1850 and 426 < z[-1] < 520, path
        else:
            raise ValueError(stem)
        print(stem, 'feet at stop', path[-1].round(1))
    assert np.linalg.norm(views['yardhome'][:2] - [-710, 88]) < 1
    print('Reached both point volumes from both ramps and traversed the yard routes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--photos', nargs='+', default=[])
    parser.add_argument('--width', type=int, default=2560, help='expected photo width')
    parser.add_argument('--walk')
    args = parser.parse_args()
    shots, steps = route('second'), route('secondwalk')
    stock = VMap(ROOT / 'build/passages/stock.bsp')
    offline(stock, shots, steps)
    for run in args.photos:
        photos(run, shots, args.width)
    if args.walk:
        movement(args.walk, steps, stock)
