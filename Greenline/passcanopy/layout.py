"""Process F12 ceiling footprints in world space. Coordinates refer to RED."""
from dataclasses import dataclass
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
STOCK = HERE.parent/'build/passages/stock.bsp'
TOP = 30.


@dataclass(frozen=True)
class Well:
    name: str
    xy: tuple
    bays: int
    skew: float

    def ribs(self):
        x0,y0,x1,y1 = self.xy
        # The parallel short ties have a small sweep along the run.
        for j in range(1,self.bays):
            t = j/self.bays
            if x1-x0>y1-y0:
                x = x0+t*(x1-x0)
                reach = self.skew*(y1-y0)/2
                yield ((x-reach,y0),(x+reach,y1))
            else:
                y = y0+t*(y1-y0)
                reach = self.skew*(x1-x0)/2
                yield ((x0,y-reach),(x1,y+reach))


@dataclass(frozen=True)
class Roof:
    name: str
    z: int
    origin: tuple
    # Rectangles pair RED and BLU faces with their RED footprint.
    faces: tuple
    wells: tuple
    lamps: tuple


ROOFS = (
    Roof('stairs',912,(136,1672,898),(
        (7905,9052,(0,1232,256,1552)),
        (7904,9051,(0,1552,256,2048)),
        (8072,8808,(-256,1752,0,2048)),
    ),(
        Well('stair',(160,1232,240,2016),6,.22),
        Well('landing',(-184,1856,96,2032),3,.14),
    ),((196,1368),(196,1664),(196,1960),(-126,1912))),
    Roof('loft',960,(1536,932,946),(
        (7488,8781,(1536,512,1792,1024)),
        (7525,8761,(1280,512,1536,1024)),
    ),(Well('loft',(1424,852,1648,1012),2,.16),),((1536,940),)),
    Roof('bridge',880,(1720,1440,866),(
        (7262,9364,(1408,1296,1904,1584)),
        (7263,9365,(1904,1296,2032,1584)),
    ),(Well('bridge',(1464,1332,1976,1548),4,.18),),((1716,1440),)),
    Roof('lobby',856,(2456,704,842),(
        (7435,9541,(2352,528,2560,1024)),
        (7436,9542,(2352,384,2560,528)),
    ),(Well('lobby',(2368,408,2544,1000),5,.18),),((2456,540),(2456,860))),
    # RED 6197 also crosses into the next bay. BLU splits its ceiling at
    # X=-2688. Keep the extra piece on RED separate in the unique manifest.
    Roof('upper',896,(2568,2198,882),(
        (6197,10173,(2408,2112,2872,2296)),
    ),(Well('upper',(2464,2128,2672,2268),2,-.18),),((2540,2156),)),
    # Between the two pitched girders, leaving the bevel and rake lamp
    # on the high side clear. The horizontal glass sits above a tapered shaft.
    Roof('flank',817,(2896,2472,765),(
        (6121,10284,(2688,2320,3072,2576)),
    ),(Well('flank',(2768,2392,3024,2552),3,-.24),),()),
)


def write_layout():
    hide,apertures,omit = [],[],[]
    for roof in ROOFS:
        for i,j,_ in roof.faces:
            hide.extend((i,j))
        for side in (1,-1):
            omit.extend([x*side,y*side,roof.z] for x,y in roof.lamps)
            for well in roof.wells:
                a,b,c,d = well.xy
                apertures.append([a,b,c,d,roof.z] if side==1 else [-c,-d,-a,-b,roof.z])
    for key,rows in [('hide',sorted(hide)),('apertures',apertures),('omit',omit)]:
        (HERE/(key+'.json')).write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    write_layout()
