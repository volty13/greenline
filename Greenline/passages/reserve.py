"""Remaining playable spawn interiors in cp_process_f12 revision 106.

Atlas.low and Atlas.high rotate BLU into RED's coordinate frame. The paired
shutters at mid already belong to the courtyard. The rooms behind the
display glass at last are sealed scenery outside the playable spawn rooms.
"""
import numpy as np


def supply(s):
    """Re-light just the inside of the two supply rooms on the mid build."""
    room=((s.low>=[879.95,-672.05,551.95]).all(1)&
          (s.high<=[1216.05,-319.95,796.05]).all(1)&
          (s.typ=='world')&~np.char.startswith(s.skins,'tools'))
    faces=set(map(int,np.flatnonzero(room)))
    assert len(faces)==204 and {8506,8341,8446,8594}<=faces
    return faces


def select(s):
    """Return unpainted room faces and threshold liners on both teams."""
    allowed=(np.isin(s.typ,('world','func_brush','func_illusionary','func_door'))
             & ~np.char.startswith(s.skins,'tools')
             & (s.skins!='no_entry')
             & ~np.char.startswith(s.v.mats,'greenline/')
             & ~s.zone)

    def inside(low,high):
        return (allowed & (s.low>=np.asarray(low)-.125).all(axis=1)
                & (s.high<=np.asarray(high)+.125).all(axis=1))

    # The last-room pass ends at the shutter leaves on x4238. The interior
    # trim overlaps those leaves slightly and starts at x4236. Include the
    # recessed central floor and high light well above the equipment bays.
    home=inside((4236,640,568),(5056,1920,928))

    # The spawn by second is entered from the open yard at y2688. Include
    # its short reveal and both moving door surfaces. The outer facade's
    # concretewall012b diagonal intrudes into the room's bounding box.
    forward=(inside((2080,2704,680),(2400,3136,868))
             | inside((2144,2688,680),(2336,2704,808)))
    forward&=s.skins!='concretewall012b'

    result=dict.fromkeys(map(int,np.flatnonzero(home)),'home')
    result.update(dict.fromkeys(map(int,np.flatnonzero(forward)),'forward'))
    return dict(sorted(result.items()))
