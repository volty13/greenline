"""Fitted service panels and the embossed pair of blades on the IT pier."""
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import gaussian_filter,distance_transform_edt

def hatch():
    # Physical dimensions match the existing 56x112 service cover. The
    # louvers and captive screws make it distinct from a moving shutter.
    w,h=512,1024
    x=(np.arange(w,dtype='f')+.5)[None,:]*56/w
    y=(np.arange(h,dtype='f')+.5)[:,None]*112/h
    def box(a,b,c,d,r=0.):
        dx=abs(x-(a+c)*.5)-((c-a)*.5-r)
        dy=abs(y-(b+d)*.5)-((d-b)*.5-r)
        return np.hypot(np.maximum(0,dx),np.maximum(0,dy))+np.minimum(0,np.maximum(dx,dy))-r
    img=np.full((h,w,3),[187.,194.,198.],'f')
    def cover(mask,rgb):
        t=np.clip(.5-mask*7.,0.,1.)[...,None]
        img[:]=img*(1.-t)+t*np.array(rgb,'f')
    cover(box(.82,.82,55.18,111.18,.54),[236,239,236])
    cover(box(1.43,1.43,54.57,110.57,.35),[76,91,97])
    cover(box(2.07,2.07,53.93,109.93,.36),[173,184,185])
    cover(box(2.23,2.23,53.77,109.77,.67),[221,227,225])
    # A shallow cover bevel and a soft, directional seal shadow.
    r=box(2.2,2.2,53.8,109.8,.5)
    relief=np.clip(-r*1.35,0,1)
    dy,dx=np.gradient(gaussian_filter(relief,1.25))
    img+=((dx+dy)*110.-16*np.exp(-np.abs(r)/1.2))[...,None]
    for a in (5.,51.):
        for b in (5.,107.):
            dist=np.hypot(x-a,y-b)
            cover(dist-.65,[250,251,248])
            cover(dist-.56,[97,106,108])
            cover(dist-.4,[174,185,183])
            cover(np.maximum(dist-.29,abs(x-a+y-b)-.115),[74,85,91])
    # Backset air intake. Each blade has a dark interior and a lit lip.
    cover(box(6.7,85.6,49.3,102.2,.92),[249,249,245])
    cover(box(6.75,85.4,49.25,101.95,.86),[135,148,150])
    cover(box(7.7,86.2,48.3,101.1,.48),[56,73,80])
    for yy in np.arange(86.7,101.,2.05):
        cover(box(8.15,yy,47.85,yy+.98,.3),[129,144,146])
        cover(box(8.15,yy,47.85,yy+.42,.21),[206,217,216])
    # A recessed pull and the green status pip set into the pull housing.
    cover(box(40.35,45.55,48.45,64.7,1.42),[247,250,247])
    cover(box(40.42,45.32,48.4,64.49,1.35),[120,132,136])
    cover(box(41.,45.82,47.82,63.97,1.04),[65,82,86])
    cover(box(41.8,46.84,46.98,49.2,.37),[42,53,56])
    cover(box(42.42,47.61,46.48,48.58,.27),[189,233,34])
    cover(box(41.9,51.25,45.95,62.88,.8),[31,44,49])
    cover(box(44.43,50.89,46.7,63.16,.65),[139,150,152])
    cover(box(45.22,50.89,46.7,62.72,.47),[210,219,218])
    img+=np.random.default_rng(99).normal(0,.84,(h,w,1))
    return img

def emblem():
    # Same proportions as the two blades on the cargo. Draw in world
    # units so the raised pieces remain undistorted on a 224 x 184 wall.
    size=1024
    labels=Image.new('L',(2*size,2*size))
    draw=ImageDraw.Draw(labels)
    t=np.linspace(0,1,128)[:,None]
    def curve(a,b,c,d):
        return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
    for ink,a,b,c,d,e,f in [
        (1,(.37,.05),(-.02,.08),(-.02,.43),(.015,.68),(.29,.64),(.49,.43)),
        (2,(.425,.04),(.43,.58),(.6,.9),(.994,.99),(.993,.59),(.91,.17))]:
        path=np.vstack((curve(a,b,c,d),curve(d,e,f,a)))
        uv=((path-.5)*[78.,-78.]+[112.,89.])*[2*size/224,2*size/184]
        draw.polygon([tuple(pt) for pt in uv],fill=ink)
    labels=np.asarray(labels)
    cov=np.stack([(labels==i).reshape(size,2,size,2).mean((1,3),dtype='f') for i in (0,1,2)],axis=2)
    a=1.-cov[...,0]
    # The upper wings are clear of the masonry. Use a short contact
    # shadow at the fasteners and a larger soft one from the lightwell.
    blurred=gaussian_filter(np.roll(a,(13,-6),axis=(0,1)),7.)
    contact=gaussian_filter(a,4.2)
    y=(np.arange(size,dtype='f')+.5)[:,None]*184/size
    x=(np.arange(size,dtype='f')+.5)[None,:]*224/size
    edge=np.minimum(np.minimum(x,224-x),np.minimum(y,184-y))
    wall=1.-.30*blurred-.18*contact-.065*np.exp(-edge/5.)-.38*np.exp(-edge/.42)
    rgb=cov[...,0,None]*wall[...,None]*[226,230,229]
    height=np.clip(distance_transform_edt(a>.5)/5.,0.,1.)
    dy,dx=np.gradient(gaussian_filter(height,1.6))
    blade=1.+1.8*dy-1.28*dx+.15*(.5-y/184.)
    rgb+=blade[...,None]*(cov[...,1,None]*[155,208,19]+cov[...,2,None]*[51,125,68])
    return rgb+np.random.default_rng(893).normal(0,.73,(size,size,1))
