"""Independent, read-only Greenline / Process F12 BSP regression check.

Run from the Greenline source folder with the included interpreter.
    .\\kit\\python-portable\\python.exe -B validation\\check.py build\\cp_process_f12.bsp
    .\\kit\\python-portable\\python.exe -B validation\\test_check.py

The reference map must be the untouched local revision 106. This script checks
static data and estimates brush coverage. Test a real recording to verify network
state, recorded beams and sprites, then check glass and props in the engine.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'kit')]
import numpy as np
from source_map import ORIG, VMap, u32
from assets import check_assets, in_last, pathkey, require
from reflections import bowl_layout
from visibility import inspect_sightlines

EXPECTED = 'cebe58a8014d26498b4a7eee49f6ed33372aa115131488d96b2ca8364d2a64f9'
# Every other lump must be unchanged, including solidity, visibility, displacements,
# physics, brush splits, game triggers, nav portals and both ambient index tables.
RENDER_LUMPS = {0, 2, 6, 7, 8, 15, 30, 31, 35, 40, 43, 44, 45, 53, 54, 55, 56, 58}
PROP = struct.Struct('<6f3HBBiff3ffHHIHH')


def diff_ids(test):
    return np.flatnonzero(test)[:8].tolist()


def chunks(v):
    ranges = []
    for i, (start, size, version, raw_size) in enumerate(v.info):
        if not size:
            continue
        require(start >= 1036 and start % 4 == 0 and start + size <= len(v.raw), f'Bad span of lump {i}')
        require((raw_size or size) == len(v.lumps[i]), f'Incorrect expanded size of lump {i}')
        ranges.append((start, start + size, i))
    ranges.sort()
    for (p0, p1, a), (q0, q1, b) in zip(ranges, ranges[1:]):
        require(p1 <= q0, f'Overlapping lumps {a} and {b}')
    # Unlike other lumps, game sections use absolute file offsets into the BSP.
    start, size, _, _ = v.info[35]
    b = v.lumps[35]
    count = u32(b)
    pos = start + 4 + 16 * count
    for i in range(count):
        tag, flags, _, offset, n = struct.unpack_from('<4sHHII', b, 4 + 16*i)
        if not tag.strip(b'\0'):
            continue
        span = 17 + u32(v.raw, offset + 8) if flags & 1 else n
        require(pos <= offset <= offset + span <= start + size, f'Bad section range of game lump {tag!r}')
        pos = offset + span


def check_corner_normals(base,new,stats,*,painted=None):
    """Validate remapping independently from the assembler, using the old planes."""
    data=new.lumps[30]
    original=base.lumps[30]
    require(data.startswith(original) and len(data)%12==0,'Original shading normals were overwritten')
    vectors=np.frombuffer(data,'<f').reshape(-1,3)
    old_count=len(original)//12
    require(old_count<=len(vectors)<65536,'Invalid normal table size')
    require(np.isfinite(vectors[old_count:]).all(),'Invalid non-finite shading normal')
    require(np.allclose(np.linalg.norm(vectors[old_count:],axis=1),1.,rtol=0.,atol=.00001),
            'New shading normal is not a unit vector')
    index=np.frombuffer(new.lumps[31],'<u2')
    old=np.frombuffer(base.lumps[31],'<u2')
    require(np.array_equal(new.faces['n'],base.faces['n']),'Face vertex count changed')
    faces=np.repeat(np.arange(len(base.faces)),base.faces['n'].astype(int))
    require(len(index)==len(old)==len(faces),'Unexpected corner index count')
    require(index.max()<len(vectors),'Invalid corner index')
    if painted is None:
        painted=np.char.startswith(new.mats,'greenline/gl_') & (new.mats!='greenline/gl_void')
    require(np.all(new.faces['disp'][painted]==-1),'Displaced surface in flat finish')
    relocated=index!=old
    require(not np.any(relocated&~painted[faces]),'Stock or invisible face normals changed')
    used=np.unique(index[index>=old_count])
    require(np.array_equal(used,np.arange(old_count,len(vectors))),'Unreferenced shading normal')
    active=painted[faces]
    error=np.linalg.norm(vectors[index[active]]-base.norm[faces[active]],axis=1)
    require(np.all(error<.00002),'Corner normal does not follow the original face plane')
    stats.append(f'Planar shading on {int(painted.sum())} visible faces, {int(relocated.sum())} '
                 f'corner corrections on {len(np.unique(faces[relocated]))} faces, all stock normals intact')


def layout(base, new, stats):
    require(hashlib.sha256(base.raw).hexdigest() == EXPECTED, 'Original is not the expected Process F12 build')
    require(new.raw[:8] == base.raw[:8] and new.raw[1032:1036] == base.raw[1032:1036],
            'BSP type, version or map revision changed')
    chunks(new)
    require([a[2] for a in base.info] == [a[2] for a in new.info], 'Lump versions changed')
    changed = {i for i in range(64) if base.lumps[i] != new.lumps[i]}
    unsafe = sorted(changed - RENDER_LUMPS)
    require(not unsafe, f'Unexpected changes outside the rendering sections: {unsafe}')
    if 30 in changed or 31 in changed:
        check_corner_normals(base,new,stats)
    require([(t, v) for t, v, _ in base.gl] == [(t, v) for t, v, _ in new.gl], 'Game section order changed')
    for (tag, _, old), (_, _, part) in zip(base.gl, new.gl):
        require(tag == 'sprp' or old == part, f'Unexpected game section change: {tag}')
    stats.append(f'BSP v{u32(new.raw, 4)} rev {u32(new.raw, 1032)}, {len(new.models)} brush models, '
                 f'physics, PVS, nodes, solids and displacements intact. Changed lumps {sorted(changed)}')


def entities(base, new, stats, warn):
    # Parse lists, not dictionaries. Repeated Hammer output keys have gameplay effects.
    def parse(v):
        return [re.findall(r'"([^"]+)"\s*"([^"]*)"', s) for s in re.findall(r'\{([^{}]*)\}', v.ent)]
    a, b = parse(base), parse(new)
    require(new.ent.endswith('\0') and '\0' not in new.ent[:-1], 'Bad entity string terminator')
    require(len(a) == len(b) == len(base.ents), f'Entity count changed: {len(a)} to {len(b)}')
    permitted = {
        'point_spotlight': 'rendercolor renderamt spotlightwidth spotlightlength hdrcolorscale spawnflags mindxlevel maxdxlevel',
        'env_lightglow': 'rendercolor renderamt verticalglowsize horizontalglowsize outermaxdist mindist maxdist hdrcolorscale glowproxysize mindxlevel maxdxlevel',
        'env_sprite': 'rendercolor renderamt scale hdrcolorscale spawnflags mindxlevel maxdxlevel',
        'light': '_light _lighthdr _lightscalehdr',
        'light_spot': '_light _lighthdr _lightscalehdr',
        'func_illusionary': 'rendercolor renderamt rendermode mindxlevel maxdxlevel',
    }
    edited = Counter()
    for i, (orig, updated) in enumerate(zip(a, b)):
        if orig == updated:
            continue
        cls = dict(orig)['classname']
        visual = set(permitted.get(cls, '').split())
        invariant = lambda row: [(k, v) for k, v in row if k.lower() not in visual]
        require(invariant(orig) == invariant(updated), f'Entity {i} ({cls}) identity, position, order or logic changed')
        require(in_last(np.fromstring(dict(orig)['origin'], sep=' ')), f'Visual entity {i} outside last changed')
        if dict(orig).get('spawnflags') != dict(updated).get('spawnflags'):
            edited['changed spawn flags'] += 1
        edited[cls] += 1
    if edited['changed spawn flags']:
        warn('Visual entity spawn flags changed. Verify recorded beam/sprite state in a real demo.')
    stats.append(f'{len(a)} entities retain slots, target names, origin, model and outputs. Visual edits: {dict(edited)}')


def material_table(base, v, stats, *, extra_overlays=()):
    for i in (2, 6, 43, 44):
        require(v.lumps[i].startswith(base.lumps[i]), f'Shared material data in lump {i} was modified')
    offsets = np.frombuffer(v.lumps[44], '<i')
    require(np.all((offsets >= 0) & (offsets < len(v.lumps[43]))) and v.lumps[43].endswith(b'\0'),
            'Material name outside texture string table')
    tex = np.frombuffer(v.lumps[2], '<i').reshape(-1, 8)
    require(np.all((tex[:, 3] >= 0) & (tex[:, 3] < len(offsets))) and np.all(tex[:, 4:] > 0),
            'Invalid texdata dimensions or name')
    require(np.isfinite(tex[:, :3].view('<f')).all(), 'Bad material reflectivity')
    require(len(v.tinfo) < 32768 and np.all((v.tid >= 0) & (v.tid < len(tex)))
            and np.isfinite(v.tinfo[:, :16]).all(), 'Bad texinfo matrix or index')
    require(len(v.lumps[45]) == len(base.lumps[45]) and len(v.lumps[45]) % 352 == 0, 'Overlay count changed')
    disabled = 0
    for p in range(0, len(v.lumps[45]), 352):
        oid, tx, count = struct.unpack_from('<ihH', v.lumps[45], p)
        n = count & 0x3fff
        require(oid == u32(base.lumps[45], p), f'Overlay {oid} renumbered')
        require(0 <= tx < len(v.tinfo) and n <= 64, f'Bad overlay texinfo or face count at {oid}')
        if v.lumps[45][p:p+352] != base.lumps[45][p:p+352]:
            require(oid in extra_overlays or in_last(struct.unpack_from('<3f', base.lumps[45], p+328)),
                    f'Overlay {oid} changed outside last')
        ids = struct.unpack_from(f'<{n}i', v.lumps[45], p+8)
        require(all(0 <= i < len(v.faces) for i in ids), f'Overlay {oid} has invalid face index')
        disabled += n == 0
    stats.append(f'{len(v.tinfo)} texinfo records, {len(tex)} materials, {disabled} overlays with face list disabled')
    split = bowl_layout(v)
    if split:
        stats.append(f'Bowl reflections: {split["red"]} RED and {split["blu"]} BLU floor faces, '
                     'identical local UV and texture dimensions')


def lighting(base, v, stats, warn, *, ambient_area=in_last):
    for fl, light, mode in [(7, 8, 'LDR'), (58, 53, 'HDR')]:
        f = np.frombuffer(v.lumps[fl], v.faces.dtype)
        original = np.frombuffer(base.lumps[fl], v.faces.dtype)
        require(len(f) == len(original), f'{mode} face count changed')
        for k in ('planenum', 'side', 'onNode', 'first', 'n', 'disp', 'fog', 'area', 'orig', 'misc'):
            require(np.array_equal(f[k], original[k]), f'{mode} face geometry or order changed: {k}')
        require(np.all((0 <= f['tx']) & (f['tx'] < len(v.tinfo))), f'{mode} texinfo index exceeds table')
        styles = (f['style'] != 255).sum(axis=1)
        lit = f['lofs'] >= 0
        require(np.all((f['lofs'] == -1) | (lit & (f['lofs'] % 4 == 0))) and
                np.all((styles > 0) == lit), f'{mode} bad style/offset pair')
        require(len(v.lumps[light]) % 4 == 0, f'{mode} partial RGBExp32 at end of lighting')
        require(np.all((f['lsize'][lit] >= 0) & (f['lsize'][lit] <= 127)), f'{mode} oversized lightmap')
        per_luxel = 1 + 3 * ((v.tflags[f['tx']] & 0x800) != 0)
        size = (f['lsize'] + 1).prod(axis=1) * per_luxel * styles * 4
        ends = f['lofs'] + size
        overrun = lit & (ends > len(v.lumps[light]))
        require(not overrun.any(), f'{mode} lightmap overrun on faces {diff_ids(overrun)}')
        order = np.flatnonzero(lit)[np.argsort(f['lofs'][lit])]
        gaps = f['lofs'][order] - np.r_[0, ends[order[:-1]]]
        require(not (gaps < 0).any(), f'{mode} overlapping lightmaps at {order[gaps < 0][:6].tolist()}')
        if (gaps < 4).any():
            warn(f'{mode} {int((gaps<4).sum())} lightmaps have no room for an average sample')
        # Test the 3D-to-luxel transform of every lit brush vertex, including seams.
        ids = np.repeat(np.arange(len(f)), f['n'])
        starts = np.cumsum(f['n']) - f['n']
        src = f['first'][ids] + np.arange(len(ids)) - starts[ids]
        xyz = v.verts[v.sidx[src]]
        mat = v.tinfo[f['tx'][ids], 8:16].reshape(-1, 2, 4)
        local = (mat[:, :, :3] * xyz[:, None, :]).sum(axis=2) + mat[:, :, 3] - f['lmin'][ids]
        clipped = ((local < -.03) | (local > f['lsize'][ids] + .03)).any(axis=1)
        invalid = np.unique(ids[clipped & lit[ids] & (f['disp'][ids] < 0)])
        require(not invalid.size, f'{mode} clipped lightmap UVs on {len(invalid)} faces: {invalid[:10].tolist()}')
        stats.append(f'{mode} {lit.sum()} lit faces, {(f["lsize"] != original["lsize"]).any(axis=1).sum()} resized, '
                     f'largest dimension {f["lsize"][lit].max() + 1}, {len(v.lumps[light])/1048576:.1f} MiB')
    if v.lumps[7] != v.lumps[58]:
        a, b = (np.frombuffer(v.lumps[i], v.faces.dtype) for i in (7, 58))
        require(np.array_equal(a['tx'], b['tx']), 'Different material assignments between LDR and HDR')
    for idx, light in [(51, 55), (52, 56)]:
        ar = np.frombuffer(v.lumps[idx], '<u2').reshape(-1, 2)
        old = np.frombuffer(base.lumps[light], 'u1').reshape(-1, 28)
        new = np.frombuffer(v.lumps[light], 'u1').reshape(-1, 28)
        require(len(ar) == len(v.leaves) and ar.sum(axis=1).max() <= len(new)
                and np.array_equal(old[:, 24:], new[:, 24:]), f'Ambient sample index or position changed in lump {light}')
        ids = np.flatnonzero((old[:, :24] != new[:, :24]).any(axis=1))
        if ids.size:
            # Leaf-relative unorm8 xyz values are the last three bytes before padding.
            leaves = v.leaves[np.repeat(np.arange(len(ar)), ar[:, 0])[ids]]
            pos = leaves['mins'] + (leaves['maxs'].astype(float)-leaves['mins']) * new[ids,24:27] / 255.
            outside = int((~ambient_area(pos)).sum())
            if outside:
                warn(f'{outside} of {len(ids)} modified ambient probes in lump {light} are outside last')
    for i in (15, 54):
        old = np.frombuffer(base.lumps[i], '<f').reshape(-1, 22)
        now = np.frombuffer(v.lumps[i], '<f').reshape(-1, 22)
        require(now.shape == old.shape and np.isfinite(now[:, 3:6]).all(), f'Bad world lights in lump {i}')
        changed = (old[:, 3:6] != now[:, 3:6]).any(axis=1)
        outside = changed & ~in_last(old[:, :3])
        if outside.any():
            warn(f'{outside.sum()} world lights changed outside last in lump {i}')
        if old[:, :3].tobytes() != now[:, :3].tobytes() or old[:, 6:].tobytes() != now[:, 6:].tobytes():
            warn(f'World light data beyond RGB intensity differs in lump {i}')


def props(base, v, stats, warn, *, allowed=in_last):
    ver, old_names, src, count, raw = base.parse_props()
    version, names, ids, n, data = v.parse_props()
    require(version == ver == 10 and n >= count and len(data) == n * PROP.size, 'Invalid sprp v10 length')
    require(len(names) < 1024 and names[:len(old_names)] == old_names, 'Original static model dictionary changed')
    require(len(ids) <= 65535 and np.array_equal(ids[:len(src)], src), 'Original prop leaf table changed')
    require(ids.max() < len(v.leaves), 'Static prop references a missing leaf')
    replaced, models, retired = [], [], set()
    for i in range(n):
        pos = i * PROP.size
        p = PROP.unpack_from(data, pos)
        index, first, length, solid = p[6:10]
        require(index < len(names) and first + length <= len(ids), f'Invalid model or leaf index on prop {i}')
        require(np.isfinite(p[:6]).all(), f'Invalid transform on prop {i}')
        if i < count:
            q = PROP.unpack_from(raw, pos)
            require(solid == q[9], f'Solidity changed on prop {i}')
            if raw[pos:pos+PROP.size] == data[pos:pos+PROP.size]:
                continue
            require(not solid, f'Collision prop {i} was modified')
            require(allowed(q[:3]), f'Prop {i} changed outside selected area')
            replaced.append(i)
            if index != q[6] or length == 0 or p[20] & 64:
                retired.add(i)
        else:
            require(not solid and length, f'Prop {i} has collision or no leaves')
        require(allowed(p[:3]), f'Prop {i} placed outside selected area')
        if index >= len(old_names):
            name = pathkey(names[index])
            require(name.startswith('models/greenline/') and name.endswith('.mdl'), f'Unexpected model {name}')
            require(p[20] & 64, f'Prop {i} needs new per-vertex lighting or NO_PER_VERTEX_LIGHTING')
            models.append((i, name, p, ids[first:first+length]))
    solid_count = sum(PROP.unpack_from(raw, i*PROP.size)[9] != 0 for i in range(count))
    stats.append(f'{solid_count} solid props identical, {len(replaced)} non-solid edits, {n-count} non-solid additions')
    return models, retired


def check(args):
    base = VMap(args.base)
    new = VMap(args.bsp)
    stats, warnings = [], []
    layout(base, new, stats)
    entities(base, new, stats, warnings.append)
    material_table(base, new, stats)
    lighting(base, new, stats, warnings.append)
    models, retired = props(base, new, stats, warnings.append)
    check_assets(base, new, models, retired, args.loose, stats, warnings.append)
    if not args.baseline:
        require((base.mats != new.mats).any() and models, 'No custom faces or models in map')
    inspect_sightlines(base, new, stats, warnings.append, args.baseline)
    for line in stats:
        print(line)
    for message in warnings:
        print('REVIEW:', message)
    print(f'PASS structural checks, {len(warnings)} review notes. SHA-256 {hashlib.sha256(new.raw).hexdigest()}')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bsp', type=Path, help='Greenline copy of cp_process_f12.bsp')
    parser.add_argument('--base', default=ORIG, type=Path, help='Original reference BSP')
    parser.add_argument('--loose', action='append', default=[], type=Path, metavar='TF',
                        help='Also resolve dependencies in this development tf/ folder (repeatable)')
    parser.add_argument('--baseline', action='store_true', help='Permit an untouched reference in a smoke test')
    try:
        return check(parser.parse_args())
    except Exception as exc:
        print(f'FAIL {type(exc).__name__}: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

