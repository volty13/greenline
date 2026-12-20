"""Measure drift along shadow contours in existing 16:9 Greenline QA frames.

From Greenline run kit/python-portable/python.exe -B validation/shadow_profiles.py qa/r07 qa/r09 qa/r10
Input poses are the standard front and turn views used by the QA recording.
No output files are created. Figures are approximate 1080p pixels. A low
residual indicates a straight contour. Grout, nearby geometry, genuine shadow
curvature and exposure changes can also shift a crossing, so compare like poses.
"""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


# face, scan along X, lateral start/end, scan start/end, luma crossing
PROFILES = {
    'front': [
        (6706,False,1595,1586,305,342,204),
        (6368,False,325,334,305,342,204),
        (6371,False,616,630,386,423,211),
        (6709,False,1220,1239,386,423,211),
        (6787,False,1450,1478,744,805,209),
        (3375,True,866,841,1640,1721,201),
        (396,True,763,794,827,878,210),
    ],
    'turn': [(360,False,1825,1863,300,337,195)],
}


def track(luma, x0, x1, y0, y1, threshold, radius=35):
    """Locate both sides of the dark band at subpixel resolution."""
    trace = []
    for y,x in zip(range(y0,y1+1),np.linspace(x0,x1,y1-y0+1)):
        lo,hi = max(0,int(x)-radius),min(luma.shape[1],int(x)+radius+1)
        z = luma[y,lo:hi]-threshold
        ids = np.flatnonzero(np.diff(z>0))
        gradient = np.diff(z)[ids]
        crossing = lo+ids-z[ids]/gradient
        pair = []
        for sign in (-1,1):
            hits = crossing[gradient*sign > 0.]
            pair.append(hits[np.argmin(abs(hits-x))] if hits.size else np.nan)
        trace.append(pair)
    return np.array(trace)


def measure(trace,scale):
    result = []
    for q in trace.T:
        good = np.isfinite(q)
        if good.mean() < .90:
            result.append('not tracked')
            continue
        t = np.flatnonzero(good)
        err = (q[good]-np.polyval(np.polyfit(t,q[good],1),t))/scale
        result.append(f'{err.std():.2f}/{np.ptp(err):.2f}')
    return result


def report(folder):
    for view,profiles in PROFILES.items():
        path = folder / (view+'.png')
        if not path.exists():
            continue
        with Image.open(path) as frame:
            w,h = frame.size
            if abs(h/w-9/16) > .002:
                raise ValueError(f'Unexpected aspect ratio on {path}')
            lum = np.asarray(frame.convert('RGB')) @ np.array([.2126,.7152,.0722],dtype='f')
        scale = w/1920.
        lum = gaussian_filter(lum,scale)
        for face,transpose,x0,x1,y0,y1,target in profiles:
            radius=35
            # The continuous sun frame after r11 crosses the incline in the
            # other direction. Detect it from two fixed, unobstructed pixels.
            if face==3375 and lum[round(778*scale),round(1742*scale)]<199 and lum[round(815*scale),round(1700*scale)]<199:
                transpose,x0,x1,y0,y1,target=False,1762,1681,762,832,207
                radius=45
            trace = track(lum.T if transpose else lum, x0*scale, x1*scale,
                          round(y0*scale), round(y1*scale), target, max(2,round(radius*scale)))
            fall,rise = measure(trace,scale)
            print(f'{folder.name:>6} {view:>5} #{face:<4}  {fall:>12} {rise:>12}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folders',type=Path,nargs='+')
    print('   Run  view  face   darkening  brightening    RMS/peak-to-peak px at 1080p')
    for folder in parser.parse_args().folders:
        report(folder)

