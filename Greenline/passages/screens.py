"""Calm, shape-only readouts for Greenline's console glass and wide terminals."""
import numpy as np
from PIL import Image,ImageDraw

ATLAS='materials/models/greenline/sp_telemetry.vtf'
GAIN={'$color2':'[1.23 1.26 1.25]'}
INK=(35,104,101)
TRACK=(96,121,128)
MINT=(182,225,210)
LIME=(187,225,65)


def pane(width,height,light=False):
    """Smoked glass and frosted LCDs share a narrow edge and a skylight reflection."""
    y,x=np.mgrid[:height,:width].astype('f')
    u,v=(x+.5)/width,(y+.5)/height
    edge=np.minimum.reduce([x,width-1-x,y,height-1-y])/height
    t=(u-.29)*(width/height)+.47*v
    sheen=(.27*np.exp(-(t/.60)**2)+.55*np.exp(-((t-.05)/.21)**2))*(1.-.63*v)
    base=np.array([217.,234.,226.] if light else [43.,62.,71.])
    colour=base*(1.-.115*np.exp(-edge*24.)-.074*v)[...,None]
    colour+=sheen[...,None]*[18.,19.,18.]
    return Image.fromarray(np.rint(colour).astype('u1'))


def signal(width=1024,height=512,*,light=True,phase=0.):
    """One smooth trace, a fine zero axis and a single sample marker."""
    im=pane(width,height,light)
    d=ImageDraw.Draw(im)
    h=height
    y=.52*h
    d.line((.10*width,y,.90*width,y),(162,192,185) if light else TRACK,max(1,h//120))
    t=np.linspace(0.,1.,width)
    wave=.23*np.sin(10.3*t-.6+phase)*np.sin(np.pi*t)**1.5
    wave+=.056*np.sin(17.*t+phase)*np.sin(np.pi*t)
    pts=list(zip(width*(.10+.78*t),y-h*wave))
    d.line(pts,fill=INK if light else MINT,width=round(.038*h),joint='curve')
    x,y=pts[-1]
    r=.045*h
    d.ellipse((x-r,y-r,x+r,y+r),(129,166,28) if light else LIME)
    return np.asarray(im)


def status(width=1024,height=512,*,value=.68):
    """A circular level and two bars. The narrow locker uses just the level track."""
    im=pane(width,height)
    d=ImageDraw.Draw(im)
    h=height
    def track(left,right,y,level,col):
        a,b=left*width,right*width
        r=h*.031
        for end,tone in ((b,TRACK),(a+(b-a)*level,col)):
            d.rounded_rectangle((a,y-r,end,y+r),radius=r,fill=tone)
    if width>3*height:
        track(.12,.88,h*.50,value,MINT)
        x=width*(.12+.76*value)
        d.ellipse((x-.093*h,.407*h,x+.093*h,.593*h),LIME)
    else:
        x=.282*width
        radius=.284*h
        bounds=(x-radius,.5*h-radius,x+radius,.5*h+radius)
        for end,tone in ((405,TRACK),(135+270*value,LIME)):
            d.arc(bounds,135,end,fill=tone,width=round(.055*h))
        track(.50,.88,h*.415,value,MINT)
        track(.50,.88,h*.585,.43,(131,173,170))
    return np.asarray(im)


def meter():
    """Two independent needles on the central spawn instrument."""
    im=pane(1024,512,True)
    d=ImageDraw.Draw(im)
    for x,angle in ((282,311),(742,237)):
        for end,col in ((400,(156,189,181)),(angle,INK)):
            d.arc((x-168,99,x+168,435),140,end,col,24)
        a=np.radians(angle)
        d.line([(x,267),(x+136*np.cos(a),267+136*np.sin(a))],INK,14)
        d.ellipse((x-21,246,x+21,288),(133,170,28))
    return np.asarray(im)


def workstations():
    # The twelve observation-room desks all share one four-row atlas. Keep
    # every mark clear of the borders so the mip chain never mixes channels.
    rows=[signal(1024,256,light=False,phase=.85*i) if i%2==0 else
          status(1024,256,value=.82-.13*i) for i in range(4)]
    return np.concatenate(rows)
