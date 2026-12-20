"""Fit the visible end of each Process utility run to its receiving surface."""
import numpy as np
from scipy.spatial.transform import Rotation
from mesh import Mesh
from fittings import X, facet, cylinder


# RED-only face centers, measured at the gasket's depth. The quarter turns
# penetrating a wall by four units are already ~2 units into the bend here.
# Columns are original prop index, wall intersection, pitch/yaw/roll of plate.
MOUNTS = [
    (7,   (3271.97,2304.,800.),    (0,270,0)),
    (18,  (4218.,1392.,832.),      (0,90,0)),
    (19,  (4218.,1168.,832.),      (0,270,0)),
    (23,  (4224.,519.97,864.),     (0,180,0)),
    (24,  (4056.03,256.,844.),     (0,90,0)),
    (33,  (3160.03,256.,725.93),   (0,90,0)),
    (43,  (2694.,896.,956.),       (90,90,0)),
    (44,  (2688.,792.03,758.),     (0,0,0)),
    (85,  (3520.,1930.,704.),      (-90,0,0)),
    (87,  (3456.,1930.,704.),      (-90,0,0)),
    (89,  (3392.,1930.,704.),      (-90,0,0)),
    (90,  (3040.,1920.,1085.81),   (0,270,90)),
    (102, (3833.81,1920.,1124.),   (0,270,0)),
    (103, (3872.,1920.,1085.81),   (0,270,90)),
    (110, (3520.,629.,704.),       (-90,0,0)),
    (112, (3456.,629.,704.),       (-90,0,0)),
    (114, (3392.,629.,704.),       (-90,0,0)),
    (127, (3872.,640.,1085.55),    (0,90,90)),
    (130, (3078.45,640.,1124.),    (0,90,0)),
    (131, (3040.,640.,1085.55),    (0,90,90)),
]


def socket_plate():
    m = Mesh('sp_line_socket')
    # One softly beveled flange for three pipes. Face points along local +X.
    rings = []
    for x,w,h in [(-.26,6.,19.7),(.37,6.,19.7),(.58,5.92,19.5),
                  (1.18,5.92,19.5),(1.41,5.65,19.18)]:
        r = 1.64
        rings.append([(x,w,h-r),(x,w-r,h),(x,-w+r,h),(x,-w,h-r),
                      (x,-w,-h+r),(x,-w+r,-h),(x,w-r,-h),(x,w,-h+r),(x,w,h-r)])
    facet(m,rings,[[98],[121],[185],[198],[228]],loop=True,tint=.55)
    border = np.asarray(rings[-1])
    center = border.copy()
    center[:,1:] *= .001
    facet(m,[border,center],[[217],[205]],loop=True,tint=.59)
    for z in (-12.,0.,12.):
        cylinder(m,(0,0,z),X,[(1.36,5.55,.62),(1.76,5.53,.81),(2.07,5.22,1.08),
                               (2.12,4.59,.78),(1.61,4.15,.59)],
                 n=14,paint=False,strength=1.07)
    for z in (-17.35,17.35):
        for y in (-3.82,3.82):
            cylinder(m,(1.39,y,z),X,[(0.,.51,.59),(.19,.51,.69),(.21,.02,.78)],
                     n=6,paint=False)
    return m


def placements(coords,props):
    rows = []
    for i,xyz,angles in MOUNTS:
        pitch,yaw,roll = angles
        r = Rotation.from_euler('ZYX',[yaw,pitch,roll],degrees=True)
        p = props[i]
        original = Rotation.from_euler('ZYX',[p[4],p[3],p[5]],degrees=True)
        # A horizontal bundle stacks left/right, a wall run stacks vertically.
        assert abs(r.apply([0,0,1])@original.apply([0,0,1])) > .999
        assert p[9] == 0 and np.linalg.norm(np.asarray(xyz)-p[:3]) < 65.
        q = r.apply(coords)
        rows.append(['sp_line_socket',xyz,angles,q.min(0).tolist(),q.max(0).tolist()])
    return rows
