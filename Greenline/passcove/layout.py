"""Continuous upper glazing for Process F12, surveyed in RED world coordinates.

Follow the visible side of the wall clockwise. Each station is the intersection
of two wall planes at the ceiling. At a mitre the two profiles share exactly
the same edge, including the curled metal lip and the opal tube.
"""
from typing import NamedTuple
import numpy as np


def elevation(name, sign):
    """The BLU IT window and both ends of its painted band are 4 units lower."""
    return -4. if name=='gallery' and sign<0 else 0.


class Leg(NamedTuple):
    a: np.ndarray
    b: np.ndarray
    tangent: np.ndarray
    normal: np.ndarray
    length: float
    left: float
    right: float

    def mounted(self,name,sign):
        dz=elevation(name,sign)
        if not dz:return self
        shift=np.array([0.,0.,dz,dz])
        return self._replace(a=self.a+shift,b=self.b+shift)

    def diffuser_scale(self,end):
        # The ventilation trunk is let into the forward room's back wall.
        # Bring the tube 0.5 units closer to the soffit across that return.
        p=self.b if end else self.a
        return .79 if p[1]==3136 and p[0] in (2080,2400) else 1.

    def edge(self, end, depth, drop=0.):
        """Depth is measured from the masonry into the room."""
        p = self.b if end else self.a
        k = self.right if end else self.left
        return p[:3] + depth*(self.normal+k*self.tangent) - [0.,0.,drop]


class Run(NamedTuple):
    name: str
    legs: tuple
    eye: tuple

    def corners(self):
        count=sum(abs(leg.right)>.001 for leg in self.legs[:-1])
        if np.array_equal(self.legs[0].a,self.legs[-1].b):
            count+=int(abs(self.legs[-1].right)>.001)
        return count

    def pivot(self):
        # The bounding box of a U-shaped run can have its centre in solid.
        leg = max(self.legs, key=lambda a:a.length)
        a,b = leg.a,leg.b
        p = .5*(a+b)
        return np.array([p[0],p[1],(p[2]+p[3])*.5])+leg.normal*2.


def course(name, eye, bottom, top, path, *, end_cut=0.):
    """Optional third and fourth values trace a roof rake and a rising sill."""
    knots=np.array([[*v[:2],v[2] if len(v)>2 else top,
                     v[3] if len(v)>3 else bottom] for v in path],float)
    assert np.all(knots[:,2]-knots[:,3]>=15.),name
    # Tuck the top and the bottom fractionally inside each architectural bay.
    knots[:,2]-=.08
    knots[:,3]+=.08
    closed=np.array_equal(knots[0],knots[-1])
    spans=np.diff(knots[:,:2],axis=0)
    lengths=np.linalg.norm(spans,axis=1)
    assert np.all(lengths>7.)
    axes=np.column_stack([spans/lengths[:,None],np.zeros(len(lengths))])
    normals=np.cross(axes,[0.,0.,1.])
    def mitre(i,j):
        if not closed and j==len(axes):return end_cut
        if not closed and j<0:return 0.
        j%=len(axes)
        return float(axes[i]@normals[j])/(1.+float(normals[i]@normals[j]))
    return Run(name,tuple(Leg(a,b,t,n,w,mitre(i,i-1),mitre(i,i+1))
              for i,(a,b,t,n,w) in enumerate(zip(knots,knots[1:],axes,normals,lengths))),eye)


RUNS=[
    # The planter turns diagonally up to the duct. The taller light court
    # returns along the diagonal up to the duct at X=2216. The square end
    # cut in world X keeps the entire metal return in contact with the duct.
    course('beds',(2430,436,652),708,768,[
        (2288,384),(2112,384),(2112,928),
        (2096,944,784,712),(2080,960,784,712)]),
    # Begin at the jamb on the upper landing, mitre into the stair rail,
    # follow the full depth of the boiler recess, over both doors and
    # onto the court wall. The soffit rises four units past the beam.
    # Split the runs on a straight joint at the old ceiling boundary.
    course('boiler',(2674,1260,644),772,828,[
        (2304,1584),(2624,1584),(2624,1452),(2928,1452),(2928,1388),
        (2992,1388),(2992,1172),(2928,1172),(2928,1108),
        (2624,1108),(2624,1088,832)]),
    course('court',(2431,515,670),772,832,[
        (2624,1088),(2624,320),(2288,320),(2288,752),(2216,824)],end_cut=1.),
    # The end of the duct at Y=1152 is a real 48-unit change in headroom.
    # Both sections meet on the same sill and pass behind the pipe mounts.
    course('lobby',(2335,1128,644),712,784,[(2080,960),(2048,992),(2048,1152)]),
    course('landing',(2315,1140,682),712,832,[
        (2048,1152),(2048,1392),(2288,1392),(2304,1424)]),
    course('upper',(2465,2147,772),849,896,[
        (2872,2112),(2616,2112),(2616,2024),(2464,2024),
        (2408,2080),(2408,2240),(2472,2296),(2872,2296),(2872,2112)]),
    # Turn at the eaves above the shutter and follow the flank recess.
    # Split the model at the middle of the back wall.
    course('flank_in',(2842,2432,644),700,744,[
        (2688,2320,754,724),(2688,2368,802,724),(2688,2376,807,724),
        (2688,2528,762,724),(2688,2576),(2912,2576),(2912,2648),(2992,2728),(3068,2728)]),
    course('flank_out',(3338,2450,644),700,744,[
        (3068,2728),(3144,2728),(3224,2648),(3224,2576),(3456,2576)]),
    course('steps',(112,1158,580),776,848,[
        (352,1088),(-96,1088),(-96,1512),(-256,1512),(-256,1752),
        (-288,1784,848,793),(-320,1784,848,793),
        (-320,2176,848,793),(-96,2176,848,793)]),
    course('pump',(212,1856,692),769,816,[
        (352,2048),(432,2048),(432,1680),(352,1680)]),
    # Above IT the existing painted band already runs from the bamboo
    # transom to the doorway. Replace that course in place under the vents.
    course('gallery',(1444,1061,622),776,840,[
        (1341,688),(1280,688),(1280,1280),(1432,1280)]),
    course('it',(1327,180,624),693,736,[
        (1088,492,736,719),(1114,492),(1536,492),(1536,-20),(1476,-20)]),
    # Trace the skylight roof in main spawn. Its gradient is 1:4. The
    # two cheeks meet the jambs beside the rear equipment room.
    course('brief_l',(4640,1280,644),704,780,[
        (4800,1040,728),(4785.455,1040,771.636),(4768,1040,776),
        (4752,1024,780),(4544,1024,832)]),
    course('brief_r',(4696,1368,644),704,780,[
        (4544,1536,832),(4752,1536,780),(4768,1520,776),
        (4785.455,1520,771.636),(4800,1520,728)]),
    course('lockers',(4788,1280,644),688,736,[
        (4816,1472),(5056,1472),(5056,1088),(4816,1088)]),
    # These are closed perimeters. The forward shutter has clipped corners
    # and the supply room light follows the rake over the doorway.
    course('forward',(2268,2786,748),817,860,[
        (2080,2784),(2080,3136),(2400,3136),(2400,2784),
        (2336,2704),(2144,2704),(2080,2784)]),
    course('supply',(1108,-447,663),727,764,[
        (880,-672,724,698),(880,-320,724,698),(960,-320),
        (1216,-320),(1216,-672),(960,-672),(880,-672,724,698)]),
]
