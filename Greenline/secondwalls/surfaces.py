"""Ceramic cladding, steel trim and roof surfaces for both second yards."""
from pathlib import Path
import struct

import numpy as np

from secondpoint import point

PREVIOUS = Path(__file__).resolve().parents[1]/'build/passages/cp_process_f12.bsp'


def specs():
    """All finishes are already in the Greenline passages BSP."""
    return {
        'wall': ('greenline/gl_wall', 1024, 1024, 4., 4.),
        'band': ('greenline/gm_spandrel', 1024, 2048, 4., 4.),
        'white': ('greenline/gl_white', 256, 256, 4., 4.),
        'trim': ('greenline/gl_trim', 256, 256, 4., 4.),
        'ceiling': ('greenline/gl_ceiling', 1024, 1024, 4., 4.),
        'floor': ('greenline/gl_floor', 1024, 1024, 4., 4.),
        'canopy': ('greenline/gm_canopy', 512, 512, 4., 4.),
        'stairface': ('greenline/mg_stone', 1024, 1024, 4., 4.),
        'shutter': ('greenline/gl_shutter', 512, 512, 4., 4.),
        'hatch': ('greenline/gp_hatch', 512, 1024, 1., 1.),
    }


def _untouched(s):
    # Existing builds append texture records and lightmaps. Read the original
    # face slots directly, avoiding a second copy of the large embedded ZIP.
    from source_map import decomp
    with PREVIOUS.open('rb') as f:
        for index in (7, 58):
            f.seek(8+16*index)
            offset, length = struct.unpack('<II', f.read(8))
            if length:
                break
        f.seek(offset)
        faces = np.frombuffer(decomp(f.read(length)), s.v.faces.dtype)
    assert len(faces) == len(s.v.faces)
    return (faces['tx'] == s.v.faces['tx']) & (faces['lofs'] == s.v.faces['lofs'])


# Previous cuts through a continuous ledge split the sun exposure between
# Mid and Second. Re-light only the four white corners at the truss and
# the split BLU tower, together with the other half of the same plane.
RETURNS={7810:(7812,'white'),7868:(7869,'white'),9164:(9162,'white'),
         9240:(9239,'white'),8798:(9015,'trim'),8799:(9016,'wall')}


# Both complete choke cheeks from the Mid entrance to the first outside
# corner. The old steel-door fragments are cladding here. A full-height
# strip crosses their heads, with the same white tile phase down to grade.
CHOKE_BAND=frozenset((
    7759,7764,7765,7775,7778,7779,7780,7781,7784,7789,7799,7804,7805,7806,
    7807,7808,7841,7893,9136,9143,9144,9154,9155,9156,9157,9158,9189,9196,
    9202,9212,9213,9214,9215,9216,9217,9270))
CHOKE_BASE=frozenset((7777,7798,7840,9137,9197,9271))
REPROJECT=RETURNS.keys() | CHOKE_BASE | CHOKE_BAND


def _walls(s):
    # RED's sewer return and the antenna compound cross x=0. Fold on Y.
    x, y, z = s.c.T
    x = x*np.sign(y)
    yard = ((x >= -512) & (x <= 3584) & (abs(y) >= 1024) & (abs(y) <= 3536)
            & (z > 192) & (z <= 1728) & (s.v.faces['disp'] == -1)
            & (s.v.faces['lofs'] >= 0) & _untouched(s))
    yard &= ~np.char.startswith(s.skins, 'tools') & (s.skins != 'no_entry')
    yard &= ~np.char.startswith(s.skins, 'glass') & ~np.char.startswith(s.skins, 'metalchrome')
    yard &= s.typ != 'func_respawnroomvisualizer'
    # The pavement package includes treads and sloping tops. Keep the six
    # narrow shelf braces at the IT door with the rest of each metalwork run.
    tops = (s.v.norm[:, 2] > 0) & (z <= 720) & ~np.isin(s.model, (63, 66))
    yard &= ~tops
    yard[[3760,3761,3762,3889,3890,3891]] = False  # CP ramp and its two rails
    yard[list(point.select(s))] = False
    return yard


def _course(s, i):
    """Choose one continuous accent across cuts in the same facade."""
    x, y, _ = s.c[i]
    x, y = x*np.sign(y), abs(y)
    lo, hi = s.lo[i, 2], s.hi[i, 2]
    # The freestanding pier between numbered doors carries the vertical
    # stripe from its sill to its crown. The rear wall stays clear for signs.
    if x == 2400 and 2080 <= y <= 2240 and lo >= 704 and hi <= 1008:
        return 'pier'
    if lo < 864 and hi > 796:
        if (x < 2288 and y <= 2304) or (x <= 448 and y < 2592):
            return 'entry'
    # Continue the high gate ribbon around the corner returns. A second,
    # separated set of upper panels picks out the towers beyond the fence.
    if lo < 1120 and hi > 1052:
        if ((x >= 2048 and x < 2800 and y <= 2768)
                or (1616 <= x <= 1920 and y >= 2816)
                or (x <= 0 and y >= 2688)):
            return 'tower'
    return None


def _finish(s, i):
    m = str(s.skins[i])
    nz = s.v.norm[i, 2]
    if m == 'steeldoor001':
        return 'hatch'
    if m.startswith('metaltrack'):
        return 'stairface'
    if m.startswith(('metaltrim','computerwall','floorplate')):
        return 'trim'
    if m.startswith(('ibeam','floor_tile')) or i in (1799,1840):
        return 'white'
    if m == 'metaldoor001' and abs(nz) < .1:
        return 'shutter'
    if m in ('wall011h','wall011d') and nz > .8:
        return 'canopy'
    if abs(nz) > .5:
        if m.startswith('concrete'):
            return 'white'
        if nz < 0:
            return 'ceiling'
        # These low ledges meet the painted chamfers of the choke.
        if abs(s.c[i, 2]-896.) < .1 and abs(s.c[i, 1]) < 1690:
            return 'white'
        return 'floor'
    return 'band' if _course(s, i) else 'wall'


def select(s):
    return {i:_finish(s, i) for i in np.flatnonzero(_walls(s)).tolist()}


def axes(s, i, k, sw, sh):
    """Return local texture axes in texels, including the brush pivot."""
    a = np.zeros((2,4), 'f')
    nx, ny, nz = s.v.norm[i]
    if k == 'hatch':
        # The pull belongs on the same side as seen from outside both teams'
        # yards. Fit the full artwork even on the two 45 degree door returns.
        u = np.array([-ny,nx,0.])
        a[0,:3] = u*(512./np.ptp(s.xyz[i]@u))
        a[1,2] = -1024./np.ptp(s.xyz[i][:,2])
        a[:,3] = [256.,512.] - a[:,:3]@(s.c[i]-s.pivot[i])
        return a
    if abs(nz) > .5:
        a[0,0], a[1,1] = sw, sh
    elif (k in ('wall', 'band') and s.ct[i,0] == 2400
          and 1600 <= s.ct[i,1] <= 2240 and s.nrm[i,0] < -.999):
        # Turn both the pier and all its plain plinth panels. This carries
        # the same ceramic joints through the foot of the vertical accent.
        a[0,2] = -sw
        a[0,3] = 1216.*sw
        a[1,1] = np.sign(s.c[i,1])*sh
        a[1,3] = (386.-2160.)*sh
    else:
        u = np.array([-ny,nx])
        u /= np.linalg.norm(u)
        if u[np.argmax(abs(u))] < 0:
            u *= -1.
        a[0,:2] = sw*u
        a[1,2] = -sh
        datum = 1216. if k in ('wall','band') else 1024.
        if k == 'band' and _course(s, i) == 'tower':
            datum += 256.
        if k == 'stairface':
            datum = 624.
        a[1,3] = datum*sh
    a[:,3] += a[:,:3] @ s.pivot[i]
    return a
