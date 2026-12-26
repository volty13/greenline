"""Checks for the Source 2013 assets generated for the local Greenline package."""
from __future__ import annotations

from pathlib import Path
import re
import struct
import numpy as np
if __package__:
    from .reflections import BLU, check_probes
else:
    from reflections import BLU, check_probes


def require(ok, message):
    if not ok:
        raise ValueError(message)


def in_last(xyz):
    """Bounds include the skylight, lower service pit and door recesses."""
    x, y, z = np.asarray(xyz, dtype=float).T
    return ((x*y > 0) & (np.abs(x) >= 2520) & (np.abs(x) <= 4400) &
            (np.abs(y) >= 144) & (np.abs(y) <= 2600) & (z >= 96) & (z <= 1560))


def pathkey(name):
    name = str(name).replace('\\', '/').lower()
    require(':' not in name and not set(name.split('/')) & {'', '.', '..'},
            f'Invalid package path {name!r}')
    return name


def word(data, p):
    return struct.unpack_from('<I', data, p)[0]


def cstring(data, p):
    require(0 <= p < len(data), 'Studio string offset outside MDL')
    return data[p:data.index(b'\0', p)].decode('ascii')


def check_vtf(src, name):
    """Studio texture pipeline emits VTF 7.2, uncompressed RGBA8888 or RGB888."""
    require(src[:4] == b'VTF\0' and len(src) >= 80, f'{name} malformed VTF')
    major, minor, off, w, h, flags, frames, first = struct.unpack_from('<3IHHIHH', src, 4)
    fmt, count, thumb, tw, th, depth = struct.unpack_from('<IBIBBH', src, 52)
    require(major == 7 and w and h and frames and 0 < count <= max(w, h).bit_length(),
            f'{name} invalid header or mip chain')
    require(0 < off < len(src) and not (w & (w - 1) or h & (h - 1)),
            f'{name} bad VTF size')
    if minor <= 2 and fmt in (0, 2):
        sides = (6 if first == 65535 else 7) if flags & 0x4000 else 1
        pixels = sum(max(1, w >> i) * max(1, h >> i) * max(1, depth >> i) for i in range(count))
        preview = 8 * ((tw + 3) // 4) * ((th + 3) // 4)
        need = off + preview + frames * sides * pixels * (4 if fmt == 0 else 3)
        require(len(src) == need, f'{name} has {len(src)} bytes, expected {need} bytes')
    return w, h, bool(flags & 0x4000)


def check_mdl(name, load, present):
    """Read model and material indices directly from the compiled Studio header."""
    data = load(name)
    require(data[:4] == b'IDST' and word(data, 4) == 48 and word(data, 76) == len(data),
            f'{name} invalid MDL v48')
    require(word(data, 152) & 0x10, f'{name} not compiled with $staticprop')
    require(pathkey('models/' + cstring(data, 12)) == name, f'{name} incorrect model path in MDL')
    vvd = load(name[:-4] + '.vvd')
    vtx = load(name[:-4] + '.dx90.vtx')
    require(vvd[:4] == b'IDSV' and word(vvd, 4) == 4 and word(vtx, 0) == 7 and
            word(data, 8) == word(vvd, 8) == word(vtx, 16), f'{name} VVD/VTX version or checksum mismatch')
    vertices = word(vvd, 16)
    require(0 < vertices and 1 <= word(vvd, 12) == word(vtx, 20) <= 8 and
            word(vvd, 56) + vertices * 48 <= len(vvd), f'{name} invalid vertex table')
    ntex, tex, ndir, dirs, nref, skins, skin = struct.unpack_from('<7I', data, 204)
    require(0 < ntex and 0 < ndir and nref > 0 and 0 < skins and dirs + 4 * ndir <= len(data) and
            tex + 64 * ntex <= len(data) and skin + 2 * nref * skins <= len(data),
            f'{name} invalid material or skin table')
    skin_ids = np.frombuffer(data, '<u2', nref * skins, skin)
    require(skin_ids.max() < ntex, f'{name} invalid model material index')
    prefixes = [cstring(data, word(data, p)).replace('\\', '/') for p in range(dirs, dirs + 4 * ndir, 4)]
    for p in range(tex, tex + 64 * ntex, 64):
        material = cstring(data, p + word(data, p))
        choices = [pathkey(f'materials/{prefix}{material}.vmt') for prefix in prefixes]
        require(any(present(path) for path in choices), f'{name} missing {choices}')
    bounds = np.array(struct.unpack_from('<6f', data, 104)).reshape(2, 3)
    require(np.isfinite(bounds).all() and (bounds[0] <= bounds[1]).all(), f'{name} invalid bounds')
    return skins, bounds


def compare_vhv(old, new, name):
    """Allow only VHV vertex RGB edits. Topology, checksums and alpha must match."""
    require(len(new) == len(old), f'{name} VHV size changed')
    version, crc, flags, stride, count, meshes = struct.unpack_from('<6I', old)
    require((version, flags, stride) == (2, 4, 4), f'{name} unexpected VHV layout')
    test = bytearray(new)
    total = 0
    for m in range(meshes):
        lod, n, start = struct.unpack_from('<3I', old, 40 + 28 * m)
        end = start + 4 * n
        require(40 + 28 * meshes <= start <= end <= len(test), f'{name} invalid VHV mesh')
        for channel in range(3):
            test[start + channel:end:4] = old[start + channel:end:4]
        total += n
    require(total == count and test == old, f'{name} non-color vertex data changed')


def world_box(local, transform):
    # Source AngleMatrix rotates local X forward, Y left, Z up.
    p, y, r = np.radians(transform[3:6])
    sp, sy, sr = np.sin([p, y, r])
    cp, cy, cr = np.cos([p, y, r])
    rotation = np.array([[cp*cy, sp*sr*cy-cr*sy, sp*cr*cy+sr*sy],
                         [cp*sy, sp*sr*sy+cr*cy, sp*cr*sy-sr*cy],
                         [-sp, cp*sr, cp*cr]])
    center = rotation @ local.mean(axis=0) + transform[:3]
    extent = np.abs(rotation) @ ((local[1] - local[0]) / 2)
    return center - extent, center + extent


TEX = re.compile(r'(?im)^\s*"?\$(basetexture2?|envmap|envmapmask|normalmap|bumpmap2?|detail|selfillummask|phongexponenttexture)"?\s+"?([^"\s]+)')


def check_assets(base, new, models, retired, folders, stats, warn, *, sky_files=(), lamp_files=(), point_files=()):
    """Resolve the actual packed names first. Optional loose paths support development builds."""
    original = {pathkey(e.filename): e for e in base.zip.infolist()}
    packed = {pathkey(e.filename): e for e in new.zip.infolist()}
    require(len(packed) == len(new.zip.infolist()), 'Duplicate paths in pak')
    require(all(e.compress_type in (0, 14) for e in packed.values()), 'Unsupported pak compression')
    loose = {}
    for folder in folders:
        for sub in ('materials/greenline', 'materials/models/greenline', 'models/greenline'):
            for f in (folder / sub).rglob('*'):
                if f.is_file():
                    loose[pathkey(f.relative_to(folder))] = f
    used = set()

    def present(k):
        return k in loose or k in packed

    def load(k):
        require(present(k), f'Missing dependency {k}')
        if k in loose and k not in packed:
            used.add(k)
            return loose[k].read_bytes()
        return new.zip.read(packed[k])

    # testzip also detects bad CRCs, bad headers and overlapping zip records
    bad = new.zip.testzip()
    require(bad is None, f'Damaged pak member {bad}')
    colored, removed = 0, 0
    old_props = base.parse_props()[-1]
    for k, item in original.items():
        match = re.fullmatch(r'sp_(?:hdr_)?(\d+)\.vhv', k)
        if k not in packed:
            require(match and int(match[1]) in retired, f'Missing original asset {k}')
            removed += 1
        elif (item.CRC, item.file_size) != (packed[k].CRC, packed[k].file_size):
            require(match, f'Original asset overwritten {k}')
            require(in_last(struct.unpack_from('<3f', old_props, int(match[1]) * 72)),
                    f'Lighting changed on prop outside last: {k}')
            compare_vhv(base.zip.read(item), load(k), k)
            colored += 1
        elif match and int(match[1]) in retired:
            warn(f'{k} still present for a replaced prop')
    extra = set(packed).difference(original)
    for k in extra:
        require((k in sky_files or k in lamp_files or k in point_files or
                 k.startswith(('materials/greenline/', 'materials/models/greenline/', 'models/greenline/')))
                and Path(k).suffix in ('.vmt', '.vtf', '.mdl', '.vtx', '.vvd', '.phy'), f'Unexpected asset in pak {k}')
    custom = extra.union(loose)
    textures = {}
    for k in sorted(custom):
        if k.endswith('.vtf'):
            textures[k] = check_vtf(load(k), k)
    vmts = {}
    for k in sorted(custom):
        if not k.endswith('.vmt'):
            continue
        decl = load(k).decode('utf-8-sig')
        require(decl.count('{') == decl.count('}') > 0, f'{k} malformed material')
        for key, raw in TEX.findall(decl):
            value = pathkey(raw)
            if value in ('env_cubemap', '_rt_fullframefb') or ('greenline/' not in value and k not in sky_files):
                continue
            tex = f'materials/{value}.vtf'
            require(tex in textures, f'{k} references missing {tex}')
            if key.lower() == 'basetexture':
                vmts[k] = textures[tex]
            if key.lower() == 'envmap':
                require(textures[tex][2], f'{k} envmap is not a cubemap')
    tex_dims = np.frombuffer(new.lumps[2], '<i').reshape(-1, 8)[:, 4:6]
    for name, dims in zip(new.names[len(base.names):], tex_dims[len(base.names):]):
        k = pathkey(f'materials/{name}.vmt')
        require(present(k), f'Texdata references missing {k}')
        if k in vmts and tuple(dims) != vmts[k][:2]:
            warn(f'{k} BSP dimensions {dims.tolist()} differ from VTF {vmts[k][:2]}')
    compiled = {}
    missed = []
    hidden = []
    for i, name, prop, leaf_ids in models:
        if name not in compiled:
            compiled[name] = check_mdl(name, load, present)
        skins, local = compiled[name]
        require(0 <= prop[11] < skins, f'Prop {i} invalid skin {prop[11]} on {name}')
        if not leaf_ids.size:
            continue
        lo, hi = world_box(local, prop)
        leaves = new.leaves[leaf_ids]
        intersects = np.all((leaves['mins'] <= hi + 3) & (leaves['maxs'] >= lo - 3), axis=1)
        if not intersects.any():
            # Retired visuals keep the old prop's visibility leaves. The tiny
            # replacement may be centred behind a window outside those leaves.
            # Report it separately only after checking position-independent
            # attributes that rule out a missing piece of visible architecture.
            if (i in retired and name == 'models/greenline/sp_blank.mdl' and prop[9] == 0
                    and np.max(np.abs(local)) < .1 and re.search(
                        rb'"\$no_draw"\s+"1"',load('materials/models/greenline/sp_blank.vmt'))):
                hidden.append(i)
                continue
            missed.append((i, name))
    if hidden:
        stats.append(f'Invisible retired props outside their old visibility leaves: {hidden}')
    if BLU in new.names:
        probe = check_probes(load)
        if probe['rotation_error'] > 1:
            warn('BLU floor reflection differs from a 180-degree rotation of the RED room')
        stats.append(f'Floor cubemaps: {probe["size"]}px, {probe["faces"]} faces, {probe["mips"]} mip levels per team, '
                     f'rotation error {probe["rotation_error"]}/255, border p99 {probe["border_p99"]}/255')
    if missed:
        warn(f'{len(missed)} custom props have no leaf intersecting their model bounds: {missed[:8]}')
    if used:
        warn(f'Loose assets needed ({len(used)}). Repeat without --loose for the packed build.')
    stats.append(f'Pak CRCs and dependencies: {len(packed)} files, {len(compiled)} custom models, '
                 f'{sum(k.endswith(".vmt") for k in custom)} materials, {len(textures)} textures, '
                 f'{colored} recolored and {removed} retired VHV records')

