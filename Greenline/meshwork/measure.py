"""Read color and projected pitch from the large grille in two landscape captures."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates, gaussian_filter
import sys

def measure(filename,eye,angles):
    data=np.asarray(Image.open(filename).convert('RGB')).astype('f')
    h,w=data.shape[:2]
    x,y=np.meshgrid(np.arange(3230.,3510.,.333),np.arange(773.,894.,.25))
    p,a=np.deg2rad(angles)
    dx,dy,z=x-eye[0],y-eye[1],480.115-eye[2]
    co,si=np.cos(a),np.sin(a)
    right=si*dx-co*dy
    up=(co*dx+si*dy)*np.sin(p)+z*np.cos(p)
    d=(co*dx+si*dy)*np.cos(p)-z*np.sin(p)
    imx=w/2+w*.375*right/d;imy=h/2-w*.375*up/d
    valid=(imx>=0)&(imx<w-1)&(imy>=0)&(imy<h-1)
    color=np.stack([map_coordinates(c,np.stack([imy,imx]),order=1,mode='nearest') for c in np.moveaxis(data,2,0)],axis=-1)
    luma=color@np.array([.2126,.7152,.0722])
    hp=luma-gaussian_filter(luma,5)
    valid_cols=valid.all(0)
    n=4096
    f=np.fft.rfftfreq(n,d=.25)
    spec=np.abs(np.fft.rfft(hp[:,valid_cols]*np.hanning(hp.shape[0])[:,None],axis=0,n=n)).mean(1)
    permitted=(f>=1/6.)&(f<1/3.)
    peak=np.argmax(spec*permitted)
    print(Path(filename).name,'median RGB',np.median(color[valid],axis=0).round().astype(int),
          'luma p10/50/90',np.percentile(luma[valid],[10,50,90]).round().astype(int),
          'pitch',round(1./f[peak],3),'HU','peak SNR',round(float(spec[peak]/np.median(spec[permitted])),2))

if __name__=='__main__':
    measure(Path(__file__).resolve().parents[2]/'outputs/Greenline/views/wideview.png',[2920.,848.,644.03],[.956,35.997])
    for filename in sys.argv[1:]:
        measure(filename,[2920.,848.,644.03],[.956,35.997])
