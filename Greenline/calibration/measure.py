"""Measure in-game color and luma at the entrance to Last.

Run with no arguments to compare stock Process and Greenline, or pass
one or more uncropped 16:9 screenshots taken from the calibrated eye.
Only image pixel data is read. No game files or captures are modified.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).parent))
from camera import rgb

LUMA = np.array([.2126,.7152,.0722],dtype='float32')
PATCHES = {
    'near lime': (28,118,127,269),
    'near lime sun': (171,100,188,410),
    'rear lime': (1370,102,1445,154),
    'rear lime sun': (1270,162,1324,191),
    'upper wall': (893,178,933,231),
    'wall sun': (1002,155,1022,218),
    'atrium glass': (892,293,1045,424),
    'bamboo': (947,330,1030,423),
    'atrium skirt': (1071,478,1147,502),
    'ramp shade': (630,588,669,608),
    'ramp sun': (727,568,750,588),
    'floor shade': (857,832,951,884),
    'floor bar': (876,754,892,762),
    'floor sun': (825,704,865,731),
    'right grate': (1150,695,1411,814),
    'grate sun': (1446,786,1508,888),
    'resupply': (1248,428,1394,494),
    'pipes': (391,535,578,576),
    'rail': (902,506,989,524),
    'sky': (699,8,796,67),
}

def report(image,title):
    a=image.reshape(-1,3)
    luma=a@LUMA
    print('\n'+title)
    print('Y p10,25,50,75,90,95,99', np.percentile(luma,[10,25,50,75,90,95,99]).round().astype(int))
    print('Highlights >245 = %.2f%%, neutral spread <35 = %.2f%%, lime = %.2f%%' % (
        100*np.mean(luma>245), 100*np.mean(np.ptp(a,axis=1)<35),
        100*np.mean((a[:,1]-a[:,2]>43)&(a[:,1]>.98*a[:,0]))))
    print('Zone           RGB median    Y p10/50/90')
    for zone,(x,y,u,v) in PATCHES.items():
        factor=image.shape[1]/1672
        x,y,u,v=[round(k*factor) for k in (x,y,u,v)]
        p=image[y:v,x:u].reshape(-1,3)
        if zone=='rail':p=p[(p[:,0]>122)&(p[:,1]<130)]
        if zone=='grate sun':p=p[p[:,1]>175]
        if not len(p):
            print('%-14s n/a' % zone)
            continue
        print('%-14s %3d %3d %3d   %3d %3d %3d' % (zone,*np.median(p,axis=0).round(),*np.percentile(p@LUMA,[10,50,90]).round()))

if __name__=='__main__':
    report(rgb(True),'Greenline in TF2')
    if len(sys.argv)>1:
        for path in sys.argv[1:]:
            with Image.open(path) as image:report(np.array(image.convert('RGB')).astype('float32'),path)
    else:
        report(rgb(),'Original Process')
