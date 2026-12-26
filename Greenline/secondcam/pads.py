"""Inspect the control point skins, bare decks and lighting in a TF2 photo run."""
from pathlib import Path
import argparse
import sys
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid.registration import poses
from passages.check_play import capture,images


def inspect(run):
    root,log=capture(run)
    shots=poses(run,'controlpoints')
    images(root,shots)
    for line in log.lower().splitlines():
        if 'proxy' in line and ('cap_point_base' in line or 'sq_capture' in line):
            assert 'error' not in line and 'failed' not in line,line

    def photo(key):
        with Image.open(root/(key+'.png')) as im:
            assert im.size==(2560,1440), 'Use the 2560px control point route'
            return np.asarray(im.convert('RGB'),dtype=np.int16)

    # All overhead cameras share a common offset and distance from the lens.
    t=np.linspace(0,2*np.pi,720,endpoint=False)
    def ring(a,d):
        return a[np.rint(720+d*np.sin(t)).astype(int),np.rint(1280+d*np.cos(t)).astype(int)]

    def check(a,key,team):
        r,g,b=ring(a,452).T
        assert min(g-r)>15 and min(g-b)>65,(key,'green band')
        r,g,b=ring(a,36).mean(0)
        if team=='red':
            assert r>b+70,key
        elif team=='blu':
            assert b>r+65,key
        else:
            assert abs(r-b)<40,key
        body=np.concatenate([ring(a,d) for d in (192,255,301,509,532)])
        assert np.percentile(body,1)>75 and np.percentile(body,99)<252,key
        assert np.percentile(body,95)>192,key
        return float(np.mean(body))

    # Compare light and shade on white enamel to the deck directly beneath
    # it. Exclude the coloured lamp, the bright rim and the outer bevels.
    y,x=np.mgrid[340:1100:3,899:1660:3]
    radius=np.hypot(x-1280,y-720)
    shell=(radius>180)&(radius<328)
    levels={}
    for key in ('redsecond','blusecond','redlast','blulast','middle'):
        a=photo(key+'above')
        levels[key]=check(a,key,key[:3])
        deck=photo(key+'deck')
        if key.endswith('second'):
            # Both second deck cameras look towards the day room.
            floor=deck[720:823,1120:1440]
            assert np.ptp(floor,axis=2).max()<25 and floor.mean()>175,key
        else:
            shade=np.corrcoef(deck[y,x,0][shell],a[y,x,0][shell])[0,1]
            assert shade>.68,(key,'detached shadow',shade)
        print(key,round(levels[key],1))
    for k in ('second','last'):
        assert abs(levels['red'+k]-levels['blu'+k])<14,k
    # Force all three skin slots on the same centre prop. The lighting
    # must stay anchored to the room when the ownership state switches.
    initial=photo('lampclear')
    for team in ('red','blu','clear'):
        key='lamp'+team
        a=photo(key)
        check(a,key,team)
        assert np.percentile(abs(a[y,x][shell]-initial[y,x][shell]),99)<8,key
    print(len(shots),'registered views. Band, lenses, blank floors and shadows passed.')


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('run')
    inspect(args.parse_args().run)
