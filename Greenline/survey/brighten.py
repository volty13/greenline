"""Local RGB adjustments to the retained static-prop lighting of Process F12.

The keys are the original, zero-based sprp instance numbers, never model names.
Both sp_ and sp_hdr_ use the same structure and color space on this map.
"""
import struct
import numpy as np


def _span(a, b):
    return set(range(a, b + 1))


_GROUPS = {
    # Keep one transfer curve along each contiguous pipe run, including elbows.
    # The 178 nonsolid conduits (6..183) now use independent custom models.
    'conduit': _span(844, 847) | _span(1149, 1152) | _span(1188, 1191),
    'supply': _span(0, 5) | _span(194, 217) | {1351, 1352},
    'lamps': {265, 292, 301, 334, 407, 408, 409, 410, 1337, 1338}
             | _span(462, 471),
    'pucks': _span(273, 277) | _span(284, 286) | {309, 312, 322, 347, 348,
              404, 501, 525, 526} | _span(330, 333),
    'plant': _span(876, 891) | _span(934, 949) | _span(425, 442)
             | _span(444, 461),
    'wood': {757, 758, 763, 764, 767, 768, 1169, 1170},
    'red': {761, 762, 769, 770, 795, 798},
    'blue': {756, 760, 794, 797, 1164, 1171},
    'canisters': {759, 765, 766, 1168} | _span(1047, 1050),
    'room': _span(1172, 1183) | _span(1193, 1202) | {1209, 1210, 1148, 1187},
}
KINDS = {i: group for group, ids in _GROUPS.items() for i in ids}
assert len(KINDS) == sum(map(len, _GROUPS.values()))

# Low, mid, and high points in the existing encoded vertex light. The curves
# preserve self-shadow, including the underside of white pipes.
_X = (0, 12, 35, 65, 100, 145, 190, 239, 255)
_RAMPS = {
    'conduit':   (45, 99, 161, 197, 216, 228, 235, 243, 250),
    'supply':    (12, 35, 72, 108, 143, 175, 197, 226, 242),
    'lamps':     (9, 25, 55, 87, 124, 160, 194, 235, 248),
    'pucks':     (6, 21, 53, 89, 130, 168, 201, 241, 252),
    'plant':     (9, 33, 75, 124, 174, 202, 218, 234, 241),
    'wood':      (32, 82, 133, 152, 167, 183, 197, 208, 218),
    'red':       (30, 82, 122, 147, 161, 172, 182, 191, 199),
    'blue':      (30, 82, 122, 147, 161, 172, 182, 191, 199),
    'canisters': (31, 82, 124, 148, 166, 182, 198, 208, 214),
    'room':      (10, 27, 55, 89, 120, 157, 191, 224, 240),
}
# The physical channel order in TF2's little-endian VHV is B,G,R,A.
_BGR = {
    'conduit': (.967, 1.002, 1.006),
    'supply': (.958, 1.004, 1.0),
    'lamps': (.99, 1.0, 1.0),
    'pucks': (.97, 1.0, 1.0),
    'plant': (.42, 1.13, .96),
    'wood': (1.21, 1.03, .86),
    'red': (1.37, 1.18, .72),
    'blue': (.89, 1.05, 1.13),
    'canisters': (1.15, 1.15, .81),
    'room': (.76, 1.07, .97),
}


def grade(index: int, data: bytes) -> bytes:
    """Return a VHV blob, preserving every LOD, alpha, header and padding byte."""
    group = KINDS.get(int(index))
    if not group:
        return data
    version, crc, flags, stride, count, meshes = struct.unpack_from('<6I', data)
    if (version, flags, stride) != (2, 4, 4) or not 1 <= meshes <= 32:
        raise ValueError(f'Unexpected VHV layout for prop {index}')
    result = bytearray(data)
    total = 0
    for m in range(meshes):
        _, n, off = struct.unpack_from('<3I', data, 40 + 28 * m)
        if off < 40 + 28 * meshes or off + 4 * n > len(result):
            raise ValueError(f'Bad mesh range for prop {index}, mesh {m}')
        vertices = np.frombuffer(result, 'u1', count=4 * n, offset=off).reshape(-1, 4)
        current = vertices[:, :3].astype('f')
        value = current @ np.array((.12, .61, .27), 'f')
        luminance = np.interp(value, _X, _RAMPS[group])
        target = luminance[:, None] * _BGR[group]
        # A trace of the original chroma keeps direct-light gradients intact.
        target += .15 * (current - value[:, None])
        vertices[:, :3] = np.rint(np.clip(target, 0, 255)).astype('u1')
        total += n
    if total != count:
        raise ValueError(f'Incomplete VHV for prop {index}')
    return bytes(result)
