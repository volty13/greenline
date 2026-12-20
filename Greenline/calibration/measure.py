"""Reproduce the target color, luma and floor-shadow measurements.

Run with no arguments to compare the original frame and artwork, or pass
one or more uncropped 16:9 screenshots taken from the calibrated eye.
Only image pixel data is read. No game files or captures are modified.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).parent))
from camera import rgb, invert

ORIGINAL = [2920.11, 847.29, 640.91, .864, 36.016]
CONCEPT = [2917.78, 842.71, 648.43, 1.046, 36.260]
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

def shadow_points():
    print('\nConcept floor at z480, line fit x = offset + slope * (y-1000)')
    for name,pixels in {
        'outer':[(695,739),(825,781),(935,819),(1015,845),(1211,914)],
        'bar1':[(718,716),(825,744),(880,761),(935,776),(980,789),(1015,798)],
        'bar2':[(840,682),(880,691),(935,702),(980,712)],
    }.items():
        points=invert(CONCEPT,pixels)
        slope,offset=np.polyfit(points[:,1]-1000,points[:,0],1)
        print(f'{name} {offset:.2f} {slope:+.4f}',points[:,:2].round().astype(int).tolist())
    print('Ramp z = 480 + (x-3200)/2, line fit y = offset + slope * (x-3200)')
    for name,pixels in {
        'edge': [(754,535),(738,550),(723,564),(705,580),(666,609),(650,621),(633,635),(621,650),(611,661)],
        'bar1': [(818,550),(799,564),(773,580),(699,635),(681,650),(664,661)],
        'crossbar': [(698,595),(727,602),(757,608)],
    }.items():
        rays=invert(CONCEPT,pixels)-CONCEPT[:3]
        drop=(.5*(CONCEPT[0]-3200)+480-CONCEPT[2])/(rays[:,2]-.5*rays[:,0])
        points=np.array(CONCEPT[:3])+drop[:,None]*rays
        slope,offset=np.polyfit(points[:,0]-3200,points[:,1],1)
        if name=='crossbar':print('crossbar x =',points[:,0].round().astype(int))
        else:print(f'{name} {offset:.2f} {slope:+.4f}',points[:,:2].round().astype(int).tolist())
    ray=np.array([.146,-.40,-1])
    ray/=np.linalg.norm(ray)
    print('Approximate travel direction',ray.round(4),'yaw',np.rad2deg(np.arctan2(ray[1],ray[0])).round(1),'elevation',np.rad2deg(-np.arcsin(ray[2])).round(1))

if __name__=='__main__':
    report(rgb(True),'Greenline reference')
    if len(sys.argv)>1:
        for path in sys.argv[1:]:
            with Image.open(path) as image:report(np.array(image.convert('RGB')).astype('float32'),path)
    else:
        report(rgb(),'Original Process')
        shadow_points()
