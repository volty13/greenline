"""Second-to-last interiors on cp_process_f12 revision 106."""

import numpy as np


def select(s):
    """Return original render face IDs for the lobby, upper and flank routes."""
    # Atlas rotates each end into RED space. Use the complete polygon extents
    # so a face crossing a doorway onto the yard does not get painted halfway.
    x0, y0, z0 = s.low.T
    x1, y1, z1 = s.high.T

    def box(west, east, south, north, floor, ceiling):
        return ((x0 >= west - .125) & (x1 <= east + .125)
                & (y0 >= south - .125) & (y1 <= north + .125)
                & (z0 >= floor - .125) & (z1 <= ceiling + .125))

    available = (~s.zone
                 & np.isin(s.typ, ('world', 'func_brush', 'func_illusionary', 'func_door'))
                 & ~np.char.startswith(s.skins, 'tools')
                 & (s.skins != 'no_entry'))
    trim = s.skins == 'metaltrim01'

    # Both stairs, their underpass, the control booth and its recessed office.
    # Keep only the door collar on the second-facing plane. The high X=2048
    # collar on the other side of the landing belongs to IT.
    lobby = (box(2048, 2704, 256, 1600, 472, 880)
             | box(1920, 2048, 384, 576, 592, 768))
    lobby &= (y0 < 1599.875) | trim
    lobby &= ~(trim & box(2048, 2048, 1424, 1584, 704, 848))

    # Across the open catwalk the diagonal upper door has two thin shells.
    # The outer concrete continues along the yard. Keep the inner shell, the
    # threshold, and the long unbroken ceiling and return wall up to last.
    upper = (box(2408, 2872, 2016, 2296, 704, 896)
             & ~np.char.startswith(s.skins, 'concretewall014'))
    upper |= box(2464, 2616, 2016, 2024, 704, 848)

    # The shutter and its deep reveal lead to a pitched hall. The shallow
    # octagonal bay opposite the final exit stops below the roof beams.
    flank = (box(2624, 2688, 2336, 2528, 576, 720)
             | box(2688, 3456, 2304, 2576, 576, 832)
             | box(2912, 3224, 2576, 2728, 576, 744)
             | box(2640, 3456, 2320, 2368, 749, 819))

    result = {}
    for route, inside in (('lobby', lobby), ('upper', upper), ('flank', flank)):
        result.update(dict.fromkeys(map(int, np.flatnonzero(inside & available)), route))
    return dict(sorted(result.items()))
