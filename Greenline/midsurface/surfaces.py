"""Greenline finishes on the outside of Process mid, revision 106.

The coordinate frame follows room.Atlas. Positive X is the RED observatory,
positive Y the cross-passage and negative Y the fenced service return.
"""
import math

import numpy as np


# The point's concrete apron and battered curb share the ground pass so the
# paving joints run uninterrupted from the flat pad onto the slopes.
_PAVING = frozenset((
    278, 279, 280, 281, 282, 283, 284, 285, 5598, 5599, 5600,
    3473, 3474, 3475, 3478, 3479, 3480, 3481, 3482, 3483, 3487,
))


def _outside(s):
    """Make the cuts at existing thresholds, with returns around each opening."""
    x, y, z = s.ct.T
    _, _, bottom = s.low.T
    _, _, top = s.high.T
    core = (x <= 1024.1) & (np.abs(y) <= 1040.1)
    # Upper observatory wings and the roof above the route to second. Avoid
    # the eastward-facing walls of the stacked rooms behind the windows.
    wings = ((x <= 1408.1) & (np.abs(y) <= 1028.1)
             & ((bottom >= 895.9) | ((x <= 1220.1) & (top >= 896)))
             & ((x < 1280) | (z >= 1024)))
    # The first dogleg in the tower ends at x=1088. The shutter to its left
    # opens on a separate alcove, with painted reveals behind both leaves.
    lobby = ((x < 1088) & (np.abs(y) <= 96.1)
             & ((x < 1044) | (z > 545)))
    shutter = (x <= 1216.1) & (y >= -672) & (y <= -320) & (z <= 800)
    # Cross passage ends at the joint beneath the truss, y=1312.
    cross = ((x >= 448) & (x <= 1024) & (y <= 1312)
             & (y >= 1024) & ((z >= 879.9) | ((x >= 560) & (x <= 912))))
    upper = (x < 448) & (y >= 1024) & (y <= 1312) & (z >= 1008)
    # The return is visible from mid on the far side of the fence. Stop the
    # finish at the outside corner and leave the sewer stairwell intact.
    west = (y >= -2048.1) & (y < -1024) & (x <= 640.1)
    flank = west & ((z >= 1008)
                    | ((x >= 460) & (x <= 465.1) & ((y >= -2000) | (z >= 960)))
                    | ((y >= -1232) & (x >= 256) & (x <= 464))
                    | ((x >= 464) & (z <= 624) & (y >= -1840)))
    fence = ((y >= -1088) & (y <= -1024) & (x >= 256) & (x <= 900)
             & (z == 560))
    # The high roofline at the flank and the end return on the main wing.
    wing_end = ((y >= -1024.1) & (y <= -899.9) & (x >= 1024)
                & (x <= 1408.1) & (s.nrm[:, 1] < -.65))
    return ((core | wings | lobby | shutter | cross | upper | flank | fence | wing_end)
            & (z >= 350) & (z <= 1400))


def _curved(s, i):
    """Identify the outer 16-sided half cylinder, excluding door jambs."""
    x, y, z = s.ct[i]
    nx, ny, nz = s.nrm[i]
    return (abs(nz) < .001 and 767 < x < 1024 and abs(y) < 256 and z >= 576
            and abs((x-1024) * nx + y * ny - 255) < 3)


def _material(s, i):
    m = str(s.skins[i])
    # The source contains a pair of collapsed triangles at the hut corners.
    # Their native light offsets are -1. They have no visible polygon.
    if (i in _PAVING or s.v.faces['disp'][i] != -1 or s.v.faces['lofs'][i] < 0
            or m.startswith(('tools', 'glass', 'hazardstrip'))
            or m == 'no_entry' or s.typ[i] == 'func_respawnroomvisualizer'):
        return None
    a, b = s.low[i, 2], s.high[i, 2]
    nz = s.nrm[i, 2]
    # One outdoor paving finish, including the main exit slopes, upper
    # landings and service thresholds. XY is shared with the stairs and
    # point. The standing floor plates still mark the interior door cuts.
    if nz>.85 and b<=624.1 and m in ('ground_04','concretefloor003','concretefloor007b'):
        return 'mg_stone'
    if (abs(nz)<.01 and s.low[i,0]==672 and s.high[i,0]==864
            and round(abs(s.ct[i,1]),1) in (240.,256.,272.,288.) and a>=544 and b<=576):
        return 'stairface'
    # The painted passage ends under the truss. Use the existing 16-unit
    # threshold course to wrap the jambs and pavement in brushed metal.
    if (s.low[i, 1] == 1304 and s.high[i, 1] == 1320
            and m.startswith(('concrete', 'steeldoor'))):
        return 'trim'
    if m.startswith('metaldoor01_') or s.typ[i] == 'func_door':
        return 'shutter' if abs(nz) < .01 else 'trim'
    if m.startswith('metalgrate'):
        return 'grate'
    if m.startswith('metaltruss'):
        return 'truss'
    if m.startswith(('metaltrim', 'computerwall', 'floorplate', 'metaltrack')):
        return 'trim'
    if m.startswith(('ibeam', 'wood_bridge', 'steeldoor', 'blue003')):
        return 'white'
    if m.startswith('imetal'):
        return 'white' if abs(nz) < .1 else ('floor' if nz > 0 else 'ceiling')
    if nz < -.25:
        return 'ceiling'
    if m in ('wall011h','wall011d') and nz>.82 and a>=657:
        return 'canopy'
    if m=='imetal005' and nz>.995 and abs(a-736.)<.25:
        return 'canopy'
    if nz > .995:
        return 'floor'
    if nz > .25 and m.startswith('concretewall'):
        return 'white'
    if nz > .25:
        return 'ramp'
    if m == 'metaldoor001':
        return 'white'
    # Continue the ribbon of glass around the cylinder without a height jump.
    if a >= 767.9 and b <= 864.1 and _curved(s, i):
        return 'band'
    # Do not let the 512-unit repeating band duplicate on the high parapets.
    if a < 864 and b > 796:
        return 'band'
    return 'wall'


def select(s):
    """Return original BSP face IDs and Greenline material keys for mid."""
    keys = {}
    for j in np.flatnonzero(_outside(s)):
        i = int(j)
        k = _material(s, i)
        if k:
            keys[i] = k
    return keys


def post(s, i, k, sw, sh, a):
    """Fit six equal bays around the observatory and align their edges.

    The curved brushwork uses short flat facets. Match U exactly at adjoining
    vertices by measuring the angle of both ends, including cut doorway faces.
    Keep the V origin shared with the long wing's z=796..864 painted stripe.
    """
    if k == 'truss':
        # Two complete Warren bays, centered above the passage.
        a[0] = [s.side[i] * sw * 1.5, 0., 0., -608. * sw * 1.5]
        a[1] = [0., 0., -sh, 1256. * sh]
        return a
    if k not in ('lime', 'wall', 'band', 'drumcut') or not _curved(s, i):
        return a
    p = s.xyz[i][:, :2] * s.side[i]
    theta = np.arctan2(p[:, 1], 1024. - p[:, 0])
    j, l = theta.argmin(), theta.argmax()
    delta = p[l] - p[j]
    per_rad = 768. / math.pi
    u = sw * per_rad * (theta[l]-theta[j]) * delta / np.dot(delta, delta)
    a[0, :2] = s.side[i] * u
    a[0, 2] = 0.
    a[0, 3] = sw * per_rad * theta[j] - np.dot(u, p[j]) + np.dot(a[0, :3], s.pivot[i])
    return a
