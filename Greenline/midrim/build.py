"""Close the flat parapets at Process Mid using the folded profile from Second.

Run kit/python-portable/python.exe -B midrim/build.py before middle.py.
Coordinates are wall tops on the RED half with the open side on the left.
"""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path[:0]=[str(BASE),str(BASE/'kit')]
from secondtrim.build import Trim,packet

WORK=BASE/'build/mid/rim'
PREFIX='gm_rim_'

# Follow real changes in roof height. The 1024 terrace meets the 1280
# tower at a solid return on the choke side. The two high crowns include
# the runs facing Second so a joint never ends in space over the truss.
COURSES={
    'station':(1280,15,[
        (-400,2048),(80,2048),(288,1840),(288,1568),(376,1568),
        (448,1496),(448,1472),(512,1472),(608,1376),(608,1248),
        (512,1152),(448,1152),(448,1104),(368,1024),(128,1024),
        (48,1104),(48,1152),(-192,1152),(-400,1360),(-400,2048)]),
    'terrace':(1024,14,[
        (448,1152),(448,1024),(368,1024),(296,952),(200,952),
        (128,1024),(-256,1024),(-464,1232),(-464,2048)]),
    'clinic':(1280,24,[
        (1408,1024),(1024,1024),(1024,1152),(960,1152),(864,1248),
        (864,1376),(960,1472),(1024,1472),(1024,1600),(1408,1600),
        (1408,1312)]),
    'high_n':(1104,13,[(1024,256),(1216,256),(1216,1024)]),
    'high_s':(1104,13,[(-1408,1024),(-1216,1024),(-1216,256),(-1024,256)]),
    'low_n':(912,11,[(1024,256),(1024,1024)]),
    'low_s':(912,11,[(-1280,1024),(-1148,1024),(-1024,900),(-1024,256)]),
}


def sections(s):
    out=[]
    for side in (+1,-1):
        for name,(z,w,path) in COURSES.items():
            body=Trim(name,side,s,PREFIX)
            # The right end meets the taller observatory wall on a 45.
            body.eave(z,w,path,end_cut=-1. if name=='clinic' else 0.)
            out.append(body)
    return out


def shell(s):
    # The physical truss is open. Do not mask the top bevel with a
    # rectangle at the crossover, or use these models' own previous bake.
    keep=((abs(s.c[:,1])<3300)&(s.hi[:,2]>800)&(abs(s.c[:,0])<3300)&
          np.isin(s.typ,['world','func_brush'])&(s.v.faces['disp']==-1))
    for prefix in ('tools','glass','metaltruss'):
        keep&=~np.char.startswith(s.skins,prefix)
    tri=[]
    for i in np.flatnonzero(keep):
        p=s.xyz[i]
        tri.extend(p[[0,k,k+1]] for k in range(1,len(p)-1))
    rows=[np.array(tri,'f')]
    for folder in ('midprops','midforest','midatrium','midwindows','midtrim'):
        for name in ('casters','extras'):
            path=BASE/folder/(name+'.npy')
            if path.exists():rows.append(np.load(path,allow_pickle=False))
    return np.concatenate(rows)


if __name__=='__main__':
    packet(HERE,WORK,PREFIX,sections,shell)
