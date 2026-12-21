"""Use the unmodified Process F12 window slots and non-solid window props.

The only world change required is a gl_void material on hide.json. Keep
the concrete dividers and beam returns. The new frames and glazing occupy
the original cutouts. Retain the original collision and BSP vis data.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TEMP=ROOT/'build/second/glass'
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from room import Atlas,VMap
from props import PROP

@dataclass(frozen=True)
class Room:
    name: str
    front: tuple  # Exterior center on the brush face
    yaw: int      # StudioMDL adds 90 degrees to the working SMD axes
    w: int
    h: int
    depth: int
    slots: tuple  # (left, right, number of panes)
    wells: tuple  # ceiling aperture limits, measured from the left

    @property
    def axes(self):
        x,y=np.rint([np.cos(np.radians(self.yaw)),np.sin(np.radians(self.yaw))])
        return np.array([[-y,x,0.],[-x,-y,0.],[0.,0.,1.]])

    @property
    def origin(self):
        # Assign to the exterior leaves, even when the recess backs into a solid.
        return np.array(self.front)-self.axes[1]*4.

    def project(self,points):
        return (np.asarray(points)-[self.w/2.,0.,self.h/2.])@self.axes+self.front

ROOMS=(
    Room('trio',(1664,2736,784),270,352,128,124,
         ((0,96,1),(128,224,1),(256,352,1)),((7,71),(138,214),(281,345))),
    Room('bench',(864,2768,808),270,224,64,76,((0,224,2),),((70,154),)),
    Room('west',(448,1888,944),0,320,64,80,((0,320,3),),((34,116),(204,286))),
    # The high window is a single bay of the adjacent gallery. Match
    # both the rear reveal and the position of its recessed ceiling light.
    Room('upper',(1216,1600,1184),90,256,64,80,((0,256,3),),((64,192),)),
    Room('gallery',(1728,1600,992),90,576,64,80,((0,256,3),(320,576,3)),((64,192),(384,512))),
)

def cuts():
    v=VMap(ROOT/'build/passages/stock.bsp')
    s=Atlas(v)
    hidden=set()
    for r in ROOMS:
        for a,b,n in r.slots:
            low,high=np.sort(r.project([[a,0,0],[b,r.depth,r.h]]),axis=0)
            overlap=np.flatnonzero(((s.low<high-.02)&(s.high>low+.02)).all(axis=1))
            for i in overlap:
                # All depths are empty except the chrome back and pane.
                assert s.skins[i].startswith(('glass','metalchrome')) and s.model[i]==0,(r.name,i)
            for i in np.flatnonzero(((s.low<=high+.01)&(s.high>=low-.01)).all(axis=1)):
                if s.skins[i].startswith(('glass','metalchrome')):
                    assert not s.model[i]
                    hidden.add(int(i))
    assert len(hidden)==52 and sum(s.side[i] for i in hidden)==0
    _,names,_,_,raw=v.parse_props()
    repl={}
    for idx in (609,610,611,644,645,646):
        p=PROP.unpack_from(raw,idx*PROP.size)
        assert p[9]==0 and names[p[6]]=='models/props_2fort/window004.mdl'
        assert abs(p[0]) in (1536.,1664.,1792.) and abs(p[1])==2742. and p[2]==784.
        repl[idx]='hide'
    (HERE/'hide.json').write_text(json.dumps(sorted(hidden),indent=2)+'\n')
    (HERE/'replacements.json').write_text(json.dumps(repl,indent=2)+'\n')
    return v

if __name__=='__main__':
    cuts()
