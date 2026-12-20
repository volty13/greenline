"""Original station diagram based on Process F12's control points and floors."""
from pathlib import Path
import os
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy import ndimage

W,H=1600,992
S=2
SCALE=.145
INK='#173e42'
TEAL='#13726d'
LIME='#95bd18'
GOLD='#eaa22f'
FONTS=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'


def pos(x,y):
    return W/2-x*SCALE,H/2+y*SCALE


def floors(s):
    # Collapse the traversable levels into three shades. Remove the small
    # exterior roofs, trim and ledge details obscuring the routes below.
    base=Image.new('L',(W,H))
    d=ImageDraw.Draw(base)
    for i in np.argsort(s.c[:,2]):
        if s.typ[i]!='world' or s.v.norm[i,2]<.68:continue
        x,y,z=s.ct[i]
        if not (420<=z<=774 and abs(y)<2630 and x<4800):continue
        if s.skins[i].startswith(('tools','glass','metaltrim','computerwall')):continue
        if x>2650 and y<555:continue
        if x<470 and y<-1050:continue
        if x>2150 and x<2700 and y<245:continue
        if x<1200 and y>2520:continue
        points=[pos(a,b) for a,b,_ in s.xyz[i]]
        d.polygon(points,106 if z<550 else 175 if z<672 else 235)
    gray=np.array(base)
    gray=np.maximum(gray,gray[::-1,::-1])
    mask=ndimage.maximum_filter(gray,7)
    mask=ndimage.minimum_filter(mask,7)
    mask=ndimage.minimum_filter(mask,12)
    mask=ndimage.maximum_filter(mask,12)
    cc,_=ndimage.label(mask>0)
    valid=np.bincount(cc.ravel())>2200
    mask[~valid[cc]]=0
    dist=ndimage.distance_transform_edt(mask>0)
    return mask,dist


def diagram(s):
    # Artwork is drawn in physical aspect. A power-of-two VTF is encoded
    # only at export, so letters and circular station marks retain their shape.
    mask,dist=floors(s)
    x,y=np.meshgrid(np.arange(W),np.arange(H))
    base=np.array([232.,245.,237.])+(y/H-.5)[...,None]*[-12,-10,-4]
    base[mask==106]=[194,222,210]
    base[mask==175]=[205,229,218]
    base[mask==235]=[213,235,222]
    base[(dist>0)&(dist<2.1)]=[149,191,180]
    near=ndimage.distance_transform_edt(mask==0)
    base[(near>0)&(near<4)]=[249,255,248]
    base[(near>=4)&(near<=5.2)]=[185,211,198]
    im=Image.fromarray(base.astype('u1')).resize((W*S,H*S),Image.Resampling.BICUBIC)
    draw=ImageDraw.Draw(im,'RGBA')

    def coord(v):return tuple(round(a*S) for a in v)
    def line(points,color,width=1):
        draw.line([coord(p) for p in points],fill=color,width=round(width*S),joint='curve')
    def poly(points,color):draw.polygon([coord(p) for p in points],color)
    def disk(x,y,r,c):
        draw.ellipse(coord([x-r,y-r,x+r,y+r]),fill=c)
    def box(x,y,a,b,c,r=0):
        draw.rounded_rectangle(coord([x,y,a,b]),radius=r*S,fill=c)
    def text(x,y,content,size,color=INK,anchor='lm',font='segoeuib.ttf',tracking=0):
        face=ImageFont.truetype(str(FONTS/font),round(size*S))
        if not tracking:
            draw.text(coord([x,y]),content,color,anchor=anchor,font=face)
        else:
            adv=[face.getlength(k)/S+tracking for k in content]
            if anchor=='mm':x-=(sum(adv)-tracking)*.5
            for c,w in zip(content,adv):
                draw.text(coord([x,y]),c,color,anchor='lm',font=face)
                x+=w
    for xx in range(32,W,64):
        line([(xx,0),(xx,H)],(68,131,117,22))
    for yy in range(48,H,64):
        line([(0,yy),(W,yy)],(68,131,117,22))
    for xx in range(32,W,128):
        for yy in range(48,H,128):
            line([(xx-3,yy),(xx+3,yy)],(68,131,117,69))
            line([(xx,yy-3),(xx,yy+3)],(68,131,117,69))

    points=sorted([tuple(np.fromstring(e['origin'],sep=' ')[:2]) for e in s.v.ents
                   if e['classname']=='team_control_point'],reverse=True)
    assert len(points)==5 and points[2]==(0.,0.)
    home,second,mid=points[:3]
    # Primary via the stairwell and choke. The IT and sewer alternatives
    # converge at mid. West and east paths rotate through the same hinge.
    main=[home,(3104,1280),(2880,1504),(2336,1504),(2080,1760),(2080,2016),
          (1920,2176),second,(944,2176),(736,1968),(736,800),(352,416),(352,192),
          (160,0),mid]
    flank=[home,(3540,2080),(3236,2384),(2776,2384),(2640,2248),(2336,2248),
           (2104,2016),(2080,2016)]
    it=[second,(1664,1088),(1440,864),(1440,320),(1184,64),(592,64),(464,192),(352,192)]
    sewer=[(944,2176),(290,2176),(130,2016),(130,1040),(0,910),mid]
    for sign in (1,-1):
        def coords(seq):return [pos(sign*x,sign*y) for x,y in seq]
        for route in [it,sewer,flank]:
            path=coords(route)
            line(path,'#f8fffa',14)
            line(path,'#5aa49a',7)
            for x0,y0 in path[1:-1]:
                disk(x0,y0,3.3,'#5aa49a')
        path=coords(main)
        line(path,'#fafff7',29)
        line(path,INK,20)
        line(path,'#b9df31',10)
        for node in [(2080,2016),(944,2176),(736,800)]:
            a,b=pos(node[0]*sign,node[1]*sign)
            disk(a,b,13,INK);disk(a,b,6,GOLD)

    # Large wayfinding symbols take visual priority over architectural detail.
    for k,node in enumerate(points):
        x0,y0=pos(*node)
        r=44 if k==2 else 38
        disk(x0,y0,r+10,(80,134,124,69))
        disk(x0,y0,r+6,'#f8fff8')
        disk(x0,y0,r,INK)
        disk(x0,y0,r-4,'#c7e936' if k==2 else '#fbfff7')
        text(x0,y0-3,str(k+1),52 if k==2 else 43,INK,'mm')
    text(714,446,'MID',28,INK,'mm',tracking=2)
    for (a,b),label in [(home,'LAST'),(second,'SECOND')]:
        for sign in (1,-1):
            x0,y0=pos(a*sign,b*sign)
            offset=-66 if label=='LAST' else 114
            text(x0,y0+offset*sign,label,25,INK,'mm',tracking=1.6)

    # Greenline's two-leaf mark with a single raised rail in the heading.
    def leaf(a,b,c):
        t=np.linspace(0.,1.,65)[:,None]
        p=np.array(a)*(1.-t)+np.array(b)*t
        d=np.subtract(b,a)
        f=np.sin(t*np.pi)**.80
        w=np.array([d[1],-d[0]])
        poly(np.concatenate([p+f*w*.263,(p-f*w*.088)[::-1]]),c)
    leaf((105,130),(143,47),LIME)
    leaf((96,129),(49,73),TEAL)
    text(169,94,'GREENLINE',28,TEAL,tracking=4)
    text(49,193,'PROCESS',94,INK,tracking=1.6)
    text(55,274,'CONTROL POINTS',28,TEAL,tracking=3)
    line([(56,317),(252,317)],INK,5)
    line([(255,317),(331,317)],LIME,5)
    box(1140,704,1549,939,(246,253,246,236),16)
    for j,key in enumerate(('Main route','Flank','Junction')):
        y0=758+64*j
        if j<2:
            line([(1182,y0),(1264,y0)],INK if j==0 else '#5aa49a',16 if j==0 else 8)
            if j==0:line([(1182,y0),(1264,y0)],'#b9df31',8)
        else:
            disk(1223,y0,14,INK);disk(1223,y0,7,GOLD)
        text(1293,y0-1,key,32,INK)
    # Mild bezel shadow and diffuse reflection, continuous over the display.
    light=1.-.139*np.exp(-np.minimum.reduce([x,y,W-1-x,H-1-y])/16.)
    light+=.026*np.exp(-((x+.41*y-700.)/83.)**2)
    image=np.asarray(im.resize((W,H),Image.Resampling.LANCZOS))*light[...,None]
    return Image.fromarray(np.uint8(np.clip(image,0,255)))
