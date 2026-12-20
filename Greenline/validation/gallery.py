"""Detect regressions in the six before/after cameras, rendered at 1600x900.
These are screen-space measurements in TF2. The BSP-only edge test cannot
see prop masks, reflections, glazing or background objects poking through.
"""
from pathlib import Path
import argparse
import numpy as np
from PIL import Image

def frame(path):
    with Image.open(path) as src:
        if src.size!=(1600,900):
            raise ValueError(f'Use the 1600x900 detail cameras for {path.name}')
        return np.asarray(src.convert('RGB'),np.float32)

def rgb(a):
    return np.median(a,axis=(0,1))

def step(im,x,y0,y1,w=5):
    a=rgb(im[y0:y1,x-w-1:x-1])
    b=rgb(im[y0:y1,x+1:x+w+1])
    return np.abs(a-b).max()

def measures(get):
    wall=get('topwall')
    yield 'Ramp insert, left edge /255',step(wall,862,399,429),4
    yield 'Ramp insert, right edge /255',step(wall,989,420,436),4
    window=get('framed')
    yield 'Window header, column /255',step(window,412,287,360),3
    yield 'Window header, side /255',step(window,517,291,370,15),4
    top=rgb(window[253:263,710:760])
    base=rgb(window[268:277,710:760])
    yield 'Window header, upper join /255',np.abs(top-base).max(),5
    exit_frame=get('turnexit')[370:569,703:728].mean(2)
    yield 'Exposed black window edge, pixels',(exit_frame<72).sum(),20
    lime=get('lime')[300:371,717:871,2]
    yield 'Broken line across post, pixels',(lime>105).sum(),10
    for name,title,area in [('upperroom','Upper floor',(465,801,365,1132)),
                            ('garage','Battlements ramp',(560,775,544,1030))]:
        a,b,c,d=area
        patch=get(name)[a:b,c:d]
        yield title+' RGB spread /255',np.ptp(rgb(patch)),8

def verify(folder):
    def before(k):
        old=folder/(k+'_before.png')
        if not old.exists():
            old=Path(__file__).resolve().parents[1]/'qa'/('prior' if k=='upperroom' else 'former')/(k+'.png')
        return frame(old)
    baseline=list(measures(before))
    updated=list(measures(lambda k:frame(folder/(k+'.png'))))
    failures=[]
    print(f'{"In-engine measurement":36s}  Earlier  Updated  Limit')
    for (name,old,_),(key,new,limit) in zip(baseline,updated,strict=True):
        if key!=name or new>limit:failures.append(name)
        print(f'{name:36s} {old:8.1f} {new:8.1f} {limit:6d}')
    pane=folder/'farabove.png'
    if pane.exists():
        a=frame(pane)[:,:,1]
        trough=np.minimum(a[:,2:]-a[:,1:-1],a[:,:-2]-a[:,1:-1])
        count=sum((p>5).sum() for p in (trough[440:617,307:393],trough[458:634,1256:1325]))
        print('Isolated dark pixels in both upper windows:',count)
        if count>10:failures.append('Upper window backing')
    if failures:raise ValueError('Check '+', '.join(failures))

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('folder',type=Path,help='Capture directory, or the installed views folder')
    verify(args.parse_args().folder)

