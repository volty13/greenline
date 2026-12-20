"""Rebuild all Greenline survey assets. Run from Greenline/survey:
    ../kit/python-portable/python.exe -B build_fittings.py
"""
import json
import struct
import sys
from collections import Counter
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE.parent / 'kit')]
from source_map import VMap
from props import PROP
from mesh import compile_one
from brighten import grade, KINDS
from fittings import finishes, rail, intake, panel, signage, blank
from conduit import variant, pearl, conduit, verify_runs


def plan(props, names):
    models = {}
    for i, p in enumerate(props):
        x,y,z = abs(p[0]),abs(p[1]),p[2]
        if not (p[0] * p[1] > 0 and 2670 <= x <= 4230 and 242 <= y <= 2310 and 450 <= z <= 1400):
            continue
        typ = Path(names[p[6]]).stem
        if 6 <= i <= 183:
            assert typ.startswith('3pipe_')
            models[i] = variant(typ,p)
        if typ == 'handrail216':
            models[i] = 'sp_rail_point' if z == 576 else 'sp_rail_gallery'
        if typ == 'handrail28':
            models[i] = 'sp_rail_return'
        if typ == 'vent001':
            models[i] = 'sp_intake'
        if typ.startswith('computer_industrial'):
            center = abs(x - 3456) < 3 or (x == 4212 and y == 1280)
            models[i] = 'sp_service_display' if center else 'sp_service'
        if typ == 'sign_gameplay01':
            # Original RED and BLU skins carry the same wayfinding function.
            models[i] = {0:'sp_battlements', 2:'sp_resupply', 4:'sp_exit'}[p[10] // 2]
        if typ.startswith('2pipe_') and 3832 <= x <= 3835:
            models[i] = 'hide'  # Window plinth below the new garden
        if i in (661,772):
            assert typ == 'security_fence256_lower'
            models[i] = 'hide'  # Sealed utility bay receives a fixed window
        # Leave the inside of the garden and the two transfer passages lit.
        if (typ == 'groundlight002' and z > 700) or (
                typ.startswith('light_fluorescent') and z > 700 and i not in KINDS):
            models[i] = 'hide'  # New ceiling and soffit LEDs by the trim pass
        if i in models:
            assert p[9] == 0 and i not in KINDS, (i, names[p[6]], p[9])
    groups = [Counter(v for i,v in models.items() if sign * props[i][0] > 0) for sign in (-1, 1)]
    assert groups[0] == groups[1], groups
    expected = dict(sp_rail_point=2, sp_rail_return=2, sp_rail_gallery=4, sp_intake=3,
                    sp_service=6, sp_service_display=3, sp_battlements=1, sp_exit=4,
                    sp_resupply=2, hide=43)
    lines = sum(n for k,n in groups[0].items() if k.startswith('sp_line_'))
    if lines != 89 or {k:n for k,n in groups[0].items() if not k.startswith('sp_line_')} != expected:
        raise ValueError(f'Unexpected last-room prop selection: {groups[0]}')
    return models


def verify_vhv(vmap, props):
    checked = 0
    for i in KINDS:
        p = props[i]
        if not (p[0] * p[1] > 0 and 2670 <= abs(p[0]) <= 4230 and 242 <= abs(p[1]) <= 2310):
            raise ValueError(f'Out-of-room instance {i}')
        for prefix in ('sp_', 'sp_hdr_'):
            orig = vmap.zip.read(f'{prefix}{i}.vhv')
            graded = grade(i, orig)
            assert len(graded) == len(orig) and orig[:512] == graded[:512]
            assert orig[3::4] == graded[3::4] and orig != graded
            checked += 1
    print(f'Checked {checked} per-instance VHV records')


def build():
    if BASE != Path.cwd():
        raise RuntimeError('Run the build inside Greenline/survey')
    vm = VMap()
    version, names, _, count, raw = vm.parse_props()
    if (version, count) != (10,1353):
        raise ValueError('Expected cp_process_f12')
    props = list(PROP.iter_unpack(raw))
    models = plan(props, names)
    print(Counter(models.values()))
    verify_runs(models, props)
    verify_vhv(vm, props)
    finishes()
    pearl()
    parts = [blank(), rail('point'), rail('return'), rail('gallery'), intake(), panel(False),
             panel(True), signage('BATTLEMENTS'), signage('EXIT'), signage('RESUPPLY')]
    parts.extend(conduit(n) for n in sorted(set(models.values())) if n.startswith('sp_line_'))
    assert {s if s != 'hide' else 'sp_blank' for s in models.values()} == {p.name for p in parts}
    for m in parts:
        geom = m.finish()
        compile_one(m.name)
        path = BASE/'tf/models/greenline'/f'{m.name}.mdl'
        b = path.read_bytes()
        if b[:4] != b'IDST' or not struct.unpack_from('<I', b, 152)[0] & 16:
            raise ValueError(f'Not a static prop: {path}')
        # Check StudioMDL's compiled local coordinate basis, including asymmetric
        # plates, the corner rail, and the x-facing sign. No yaw changes in BSP.
        extent = np.asarray(struct.unpack_from('<6f', b, 104)).reshape(2, 3)
        coords = np.array(m.pos)[:,[1, 0, 2]] * [-1, 1, 1]
        want = np.array([coords.min(0),coords.max(0)])
        print(m.name, geom['n'], 'tris', extent.round(2).tolist(), flush=True)
        if np.max(abs(extent - want)) > .32:
            raise ValueError(f'Unexpected model basis {m.name}, expected {want}')
        checksum = struct.unpack_from('<I', b, 8)[0]
        for ext, offset in (('.vvd', 8), ('.dx90.vtx', 16)):
            data = path.with_suffix(ext).read_bytes()
            assert struct.unpack_from('<I', data, offset)[0] == checksum
        # Check material lookup paths and that the compiled sign text is upright.
        nm, mo = struct.unpack_from('<2I', b, 204)
        for i in range(nm):
            j = mo + i*64
            start = j + struct.unpack_from('<I', b, j)[0]
            mat = b[start:b.index(0,start)].decode('ascii')
            root = BASE / 'tf/materials/models/greenline'
            assert (root / f'{mat}.vmt').is_file()
            assert (root / f'{mat}.vtf').read_bytes()[:4] == b'VTF\0'
        if m.name in {'sp_resupply', 'sp_exit', 'sp_battlements'}:
            data = path.with_suffix('.vvd').read_bytes()
            n = struct.unpack_from('<I', data, 16)[0]
            off = struct.unpack_from('<I', data, 56)[0]
            vertices = np.frombuffer(data,'<f',count=12*n,offset=off).reshape(-1,12)
            face = vertices[vertices[:,4] > 2.45]
            assert len(face) == 4 and np.all(face[:,7] > .99)
            assert np.all((face[:,5] > 0) == (face[:,10] > .5))
            assert np.all((face[:,6] < 0) == (face[:,11] > .5))
    (BASE / 'replacements.json').write_text(json.dumps(models, indent=2) + '\n')


if __name__ == '__main__':
    from booth import build as build_booth
    build()
    build_booth()
