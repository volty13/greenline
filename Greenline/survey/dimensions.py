"""Read-only local model bounds for checking original fixture placement."""
import struct
from source_map import TF


def model_bounds(wanted):
    """Return {model_path: (x0,y0,z0,x1,y1,z1)} for full models/*.mdl paths."""
    root = TF / 'tf/tf2_misc_dir.vpk'
    d = root.read_bytes()
    _, version, size = struct.unpack_from('<3I', d)
    start = 12 if version == 1 else 28
    p = start
    left = {k.lower() for k in wanted}
    out = {}

    def word():
        nonlocal p
        end = d.index(0,p)
        name = d[p:end].decode('UTF-8','replace')
        p = end + 1
        return name

    while ext := word():
        while folder := word():
            while stem := word():
                crc, preload, archive, offset, n, token = struct.unpack_from('<IHHIIH', d, p)
                p += 18
                assert token == 65535
                name = (folder+'/'+stem+'.'+ext).lower()
                if name in left:
                    hdr = d[p:p+preload]
                    file = root if archive == 32767 else root.with_name(f'tf2_misc_{archive:03d}.vpk')
                    if len(hdr) < 128:
                        with file.open('rb') as f:
                            f.seek(offset + start + size if archive == 32767 else offset)
                            hdr += f.read(128 - len(hdr))
                    assert hdr[:4] == b'IDST'
                    out[name] = struct.unpack_from('<6f',hdr,104)
                    left.remove(name)
                    if not left:
                        return out
                p += preload
    return out
