"""Clip Process F12's baked grass sprites in the two sealed lobby courts.

The original grass displacements (10987 RED, 10986 BLU) still serve as the
ground. Their high point is z625.993. While the new floor at z638 covers
the terrain, the old detail sprites reach z690.19. These are dprp v4
sprites, independent of both the surface material and static prop table.
"""
import struct

import numpy as np


# The 392-unit span includes the returns, not just the visible pane.
LEFT, RIGHT = 2198., 2590.
LEAVES = {1434: 148, 2858: 155}
RECORD_SIZE = 52
COUNT_OFFSET = 8 + 6 * 32
START = COUNT_OFFSET + 4


def _header(blob):
    if len(blob) < START or struct.unpack_from('<II', blob) != (0, 6):
        raise ValueError('Expected Process F12 dprp v4 with six sprite definitions')
    count, = struct.unpack_from('<I', blob, COUNT_OFFSET)
    if len(blob) != START + RECORD_SIZE * count:
        raise ValueError('Invalid detail sprite array length')
    return count


def prune_details(blob):
    """Filter the dprp payload after Mid, retaining original leaf order."""
    count = _header(blob)
    records = np.frombuffer(blob, 'u1', offset=START).reshape(count, RECORD_SIZE)
    sprite = records[:, 24:26].view('<u2')[:, 0]
    leaf = records[:, 26:28].view('<u2')[:, 0]
    x = records[:, :4].view('<f4')[:, 0]
    scale = records[:, 48:52].view('<f4')[:, 0]
    sizes = np.frombuffer(blob, '<f4', 48, 8).reshape(6, 8)
    if np.any(sprite >= len(sizes)):
        raise ValueError('Invalid detail sprite dictionary index')
    # The leaves cover y=0..256 in team space. Include blades rooted just
    # outside the plaster returns if their billboard can overlap the court.
    radius = np.maximum(-sizes[sprite, 0], sizes[sprite, 2]) * scale
    inside = (np.abs(x) + radius >= LEFT) & (np.abs(x) - radius <= RIGHT)
    remove = inside & np.isin(leaf, list(LEAVES))
    if np.any(records[remove, 44] != 1) or np.any(records[remove, 32:37]):
        raise ValueError('Unexpected model or light styles in court detail sprites')
    keep = records[~remove]
    result = blob[:COUNT_OFFSET] + struct.pack('<I', len(keep)) + keep.tobytes()
    verify_details(blob, result)
    return result


def verify_details(before, after):
    """Independently verify every retained byte and every omitted record.

    Walk both record streams in order. A mismatch may only be a deletion
    in one of the two identified leaves on the original grass footprint.
    The omitted counts are fixed by map revision and measured sprite widths.
    """
    initial, final = _header(before), _header(after)
    if before[:COUNT_OFFSET] != after[:COUNT_OFFSET]:
        raise ValueError('Detail sprite definitions changed')
    omitted = dict.fromkeys(LEAVES, 0)
    current = START
    for i in range(initial):
        start = START + RECORD_SIZE * i
        record = before[start:start + RECORD_SIZE]
        if record == after[current:current + RECORD_SIZE]:
            current += RECORD_SIZE
            continue
        x, y, z, kind, leaf, scale = struct.unpack_from('<3f12xHH20xf', record)
        if leaf not in LEAVES or kind >= 6 or record[44] != 1 or any(record[32:37]):
            raise ValueError(f'Unexpected detail sprite edit at index {i}')
        sign = 1 if leaf == 1434 else -1
        left, _, right = struct.unpack_from('<3f', before, 8 + 32 * kind)
        reach = max(abs(left), abs(right)) * scale
        if not (2048 <= sign*x <= 2592 and 0 <= sign*y <= 256 and 584 <= z <= 626
                and LEFT-reach <= sign*x <= RIGHT+reach):
            raise ValueError(f'Grass outside the sealed court changed at index {i}')
        omitted[leaf] += 1
    if current != len(after) or omitted != LEAVES:
        raise ValueError(f'Unexpected courtyard removal counts {omitted}')
    return initial - final
