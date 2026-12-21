"""Photo checks for the two ramp approaches, IT infill, number boards and barrel."""
from pathlib import Path
import argparse
import re
import sys
import numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter1d

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid.registration import poses
from second.gallery import SESSIONS
from secondcam.check import photos,route


def inspect_run(run):
    assert re.fullmatch('[a-z0-9_]+',run)
    def frame(suffix,key,width):
        file=ROOT/'qa'/(run+suffix)/(key+'.png')
        with Image.open(file) as im:
            assert im.size==(2560,1440)
            if width!=2560:im=im.resize((width,round(width*9/16)))
            return np.asarray(im.convert('RGB'),dtype='f')
    total=0
    for suffix,(path,count,stock,prior) in SESSIONS.items():
        shots=route(path)
        assert count==len(shots)
        current=run+suffix
        photos(current,shots)
        actual=poses(current,path)
        for previous in (stock,prior):
            before=poses(previous,path)
            assert before.keys()==actual.keys()
            assert max(abs(before[k]-actual[k]).max() for k in before)<.002
        total+=count
    print(total,'camera triplets align')

    for team in ('red','blu'):
        front=frame('h','axis'+team,840)
        # Include the old side rails in the sample. Checking just the white
        # centre would also pass when a blank billboard is still in place.
        top=front[73:146,430:528]
        assert top.std((0,1)).max()<5.,('billboard shadow',team)
        assert abs(np.diff(top.mean(0),axis=0)).max()<14.,('billboard frame',team)
        panel=front[220:294,363:440]
        brightness=panel.mean(2)
        ink=(panel[:,:,1]-panel[:,:,2]>15)&(brightness<np.median(brightness)*.90)
        y,x=np.nonzero(ink)
        assert .135<ink.mean()<.212,('olive 02 coverage',team)
        assert 40<=np.ptp(y)<=51 and 40<=np.ptp(x)<=51,('02 bounds',team)
        # A short team-colour rule sits below the figures on both faces.
        rule=panel[60:70]
        mask=rule.mean(2)<np.median(brightness)*.84
        assert 25<=mask.sum()<=72 and 22<=np.ptp(np.nonzero(mask)[1])<=35,('rule',team)
        r,g,b=rule[mask].mean(0)
        assert (r-g>20 if team=='red' else b-g>15 and g-r>15),('team colour',team)
        pier=frame('j',team+'pier',960)[64:130,438:499]
        assert pier.std((0,1)).max()<8. and (pier[:,:,1]-pier[:,:,2]).max()<4.,('IT wall',team)
        print(team,'marker',np.ptp(x)+1,'by',np.ptp(y)+1,'at 840 px, facade and IT clear')

    # Measure unshadowed BLU asphalt at both joins. On RED a real cast from
    # the railing and the building crosses the same area, so the brightness
    # difference there is intentional.
    for key in ('bluwestfoot','blueastfoot'):
        asphalt=frame('j',key,2560)[620:1380,1120:1440]
        rows=uniform_filter1d(asphalt.mean(1),15,axis=0)
        jump=abs(rows[8:]-rows[:-8]).max()
        assert jump<3 and np.ptp(rows,axis=0).max()<9,(key,jump)
        print(key,'largest 8-pixel change in average channel',round(float(jump),2))
    lid=frame('s','drumflat',480)
    center=lid[120:154,224:256].mean(2)
    plug=lid[102:111,220:228].mean(2)
    assert center.std()<3. and center.min()>center.mean()-6 and plug.mean()<center.mean()*.75
    print('Lid centre even, offset filler retained')


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('run')
    inspect_run(args.parse_args().run)
