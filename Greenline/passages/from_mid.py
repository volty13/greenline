"""Exterior stops and room interiors from Process mid to second, revision 106.

Use RED world coordinates, then rotate the survey 180 degrees for BLU.
The sewer stairs and medkit platform cross X=0 within a single route.
"""

import numpy as np


def select(s):
    """Map original render face IDs to sewer, choke or it."""
    from middle import surfaces_for

    skin = s.skins
    available = (np.isin(s.typ, ('world', 'func_brush', 'func_illusionary', 'func_door'))
                 & ~np.char.startswith(skin, 'tools') & (skin != 'no_entry'))
    available[s.ids] = False
    available[list(surfaces_for(s))] = False
    keys = {}
    trim = skin == 'metaltrim01'

    for side in (1, -1):
        # Test complete polygons. A yard face can share a doorway's centerline.
        xl, yl = s.lo[:, :2].T if side == 1 else -s.hi[:, :2].T
        xh, yh = s.hi[:, :2].T if side == 1 else -s.lo[:, :2].T
        zl, zh = s.lo[:, 2], s.hi[:, 2]

        def box(x0, x1, y0, y1, z0, z1):
            return ((xl >= x0 - .125) & (xh <= x1 + .125)
                    & (yl >= y0 - .125) & (yh <= y1 + .125)
                    & (zl >= z0 - .125) & (zh <= z1 + .125))

        # Narrow stairwell and the high gallery around the medkit platform.
        # The two exit collars reach just outside the shutters. Stop there,
        # before the apron and the upper ribbon windows on the yard side.
        sewer = (box(-96, 352, 1040, 1680, 512, 912)
                 | box(-320, 352, 1512, 2176, 624, 912)
                 | box(352, 432, 1680, 2048, 624, 848)
                 | box(-64, 240, 2176, 2288, 624, 816)
                 | box(432, 460, 1776, 1936, 624, 784)
                 | box(8, 168, 2288, 2316, 624, 784))

        # The near half of the pass is already in mid. Include the rear
        # truss, flared returns, descending ramp and beveled opening only.
        choke = (box(608, 864, 1312, 1632, 544, 1280)
                 | box(864, 912, 1552, 1600, 544, 896)
                 | box(560, 608, 1632, 1680, 624, 896)
                 | box(512, 960, 1376, 1472, 896, 1280)
                 | box(448, 1024, 1344, 1472, 1280, 1280))
        choke &= skin != 'ground_04'  # The exterior apron at the left bevel.

        # IT starts at the tower dogleg, then splits above/below the footbridge.
        # Upper and lower yard doors share the Y=1600 facade. Keep that exterior
        # intact except for the door liners. At X=2048 meet the lobby portal.
        it = (box(1044, 1536, -132, 512, 544, 796)
              | box(1280, 1792, 512, 1280, 480, 960)
              | box(1408, 1664, 1280, 1600, 480, 664)
              | box(1408, 2048, 1280, 1584, 704, 880)
              | box(2032, 2048, 1424, 1584, 704, 848)
              | box(1440, 1648, 1584, 1600, 704, 848))
        it &= ((yl < 1599.875) & (xl < 2047.875)) | trim

        for route, inside in (('sewer', sewer), ('choke', choke), ('it', it)):
            ids = np.flatnonzero(inside & available)
            keys.update(dict.fromkeys(map(int, ids), route))
    return dict(sorted(keys.items()))
