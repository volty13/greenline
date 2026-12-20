"""Two Process F12 respawn ceilings, expressed in unrotated RED world units."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
STOCK = HERE.parent/'build/passages/stock.bsp'
sys.path.insert(0,str(HERE.parent))
from passcanopy.geometry import rib,shaft
from passcanopy.layout import Well

FRAME = 'pq_porcelain'
SKY = 'pq_azure'


@dataclass(frozen=True)
class Room:
    name: str
    well: Well
    z: int
    depth: int
    origin: tuple
    low: tuple
    high: tuple
    red: tuple
    blu: tuple

    def ceiling(self,x):
        if self.name=='home':
            # 1 in 4 slope above the central console. The glass is level.
            return 832.-(x-4544.)*.25
        return np.full_like(x,868.,dtype=float)

    def cut(self,side):
        a,b,c,d = self.well.xy
        return [a,b,c,d,self.z] if side==1 else [-c,-d,-a,-b,self.z]


HOME = Room('home',Well('home',(4568,1088,4760,1472),3,.13),
            820,30,(4664,1280,758),(4544,1024),(4785.455,1536),
            (5871,5884,5891,5893,5895,5897),(10822,10840,10838,10837,10834,10828))
FORWARD = Room('forward',Well('forward',(2112,2784,2368,2912),3,-.13),
               868,12,(2240,2848,850),(2080,2704),(2400,3136),
               (6131,5783),(10304,10953))
ROOMS = (HOME,FORWARD)


def deck(room):
    # The trapezoid at either end of the raked deck and the two clipped
    # corners beside the forward shutter are original brush intersections.
    a,b,c,d = room.well.xy
    x0,y0 = room.low
    x1,y1 = room.high
    def band(y,z,lower,upper):
        xy = np.array([[(x,z) for x in upper],[(x,y) for x in lower]])
        uv = (xy-room.low)/np.subtract(room.high,room.low)
        return 'pq_deck_'+room.name,np.dstack((xy,room.ceiling(xy[...,0]))),uv

    xs = [x0,a,c,x1]
    if room==HOME:
        yield band(y0,1040,[x0,a,4672,4752],[x0,a,4672,4768])
        yield band(1040,b,[x0,a,4672,4768,x1],[x0,a,4672,c,x1])
        yield band(d,1520,[x0,a,4672,c,x1],[x0,a,4672,4768,x1])
        yield band(1520,y1,[x0,a,4672,4768],[x0,a,4672,4752])
    else:
        yield band(y0,b,[2144,2168,2312,2336],xs)
        yield band(d,y1,xs,xs)
    yield band(b,d,[x0,a],[x0,a])
    yield band(b,d,[c,x1],[c,x1])


def section(room,part):
    # Use the rolled lip and extruded glazing bar sections from the other
    # Greenline roof lights. Only the bottom flange follows the ceiling.
    _,raw,uv = part
    # Each face in the shared perimeter references the same corner arrays.
    # Transform the local copy so the next face starts with the flat profile.
    xyz = raw.copy()
    z = xyz[...,2]
    h = z-room.z
    if room==HOME:
        bottom = h<1.31
        z[bottom] = room.ceiling(xyz[...,0][bottom])+h[bottom]
    else:
        # Keep the new assembly below the existing z=884 walking surface.
        # The lower flange returns below the soffit to give the well depth.
        z[:] = room.z+np.interp(h,[-2.14,-1.47,-.88,0,1.3,15.10,18.64,24.09,30],
                                [-4.6,-3.3,-1.1,0,.74,4.2,5.2,8.5,12])
    return FRAME,xyz,np.clip(uv,.001,.999)


def panels(room):
    yield from deck(room)
    for profile in shaft(room.well,room.z):
        yield section(room,profile)
    for start,end in room.well.ribs():
        for profile in rib(start,end,room.z):
            yield section(room,profile)
    # One uninterrupted cloud field behind all three lights of a triptych.
    a,b,c,d = room.well.xy
    xy = np.array([[[a,d],[c,d]],[[a,b],[c,b]]],float)
    xyz = np.dstack((xy,np.full((2,2),room.z+room.depth-.07)))
    center = [.28,.5] if room==HOME else [.712,.50]
    uv = center+(xy-[(a+c)/2,(b+d)/2])/512.
    yield SKY,xyz,uv


def triangles(grid):
    a,b,c,d = grid[:-1,:-1],grid[:-1,1:],grid[1:,1:],grid[1:,:-1]
    return np.concatenate([np.stack(v,axis=-2).reshape(-1,3,3) for v in ((a,b,c),(c,d,a))])


def casters():
    red = np.concatenate([triangles(p) for room in ROOMS
                          for mat,p,_ in panels(room) if mat!=SKY]).astype('f')
    return np.concatenate([red,red*np.array([-1,-1,1],'f')])


def write(key,rows):
    (HERE/(key+'.json')).write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')


def layout():
    write('hide',sorted(i for room in ROOMS for i in room.red+room.blu))
    write('apertures',[room.cut(k) for room in ROOMS for k in (1,-1)])
    np.save(HERE/'casters.npy',casters(),allow_pickle=False)


if __name__=='__main__':
    layout()
