"""Small, in-plane instrument clusters for the two passage desk orientations."""
import math
import numpy as np
from PIL import Image,ImageDraw
import booth
from textiles import write_model_texture

def scope(style):
    # The illuminated area of the actual lens is 32 x 16 units in its
    # tilted plane. Draw it at that same aspect, with square sample cells.
    paper=(220,237,226)
    grid=(172,204,194)
    wave=(34,108,97)
    needle=(133,170,23)
    amber=(236,159,61)
    im=Image.new('RGB',(1024,512),paper)
    pen=ImageDraw.Draw(im)
    for i in range(32,1024,64):pen.line((i,44,i,468),grid,2)
    for j in range(64,490,64):pen.line((32,j,992,j),grid,2)
    for u in range(32,993,32):
        h=23 if u%128==32 else 12
        pen.line((u,10,u,10+h),wave,4)
        pen.line((u,502-h,u,502),wave,4)
    if style==0:
        t=np.linspace(0,1,900)
        for k,col in enumerate((needle,wave)):
            signal=274+68*np.sin(10*t+.83*k)+36*np.cos(28*t+k*2.35)
            signal+=np.exp(-(((t-.58)*7)**2))*128*np.sin(65*t+.41*k)
            pts=list(zip(34+955*t,signal-63*k))
            pen.line(pts,fill=col,width=13,joint='curve')
        pen.line((606,44,606,464),amber,width=6)
        pen.ellipse((591,116,621,146),fill=amber)
    else:
        for i in range(23):
            x=56+40*i
            h=40+259*math.exp(-((i-6.7)/3.3)**2)+141*math.exp(-((i-16.5)/4.2)**2)
            h*=1.+.21*math.cos(2.4*i)
            pen.rectangle((x,432-h,x+24,432),fill=wave if i<9 else needle)
            pen.rectangle((x,412-h,x+24,421-h),fill=amber)
        pen.line((32,441,992,441),wave,5)
    y,x=np.mgrid[:512,:1024]
    gain=1.-.095*np.exp(-np.minimum.reduce([x,1023-x,y,511-y])/21.)
    gain+=.044*np.exp(-((x+.53*y-390.)/88.)**2)
    return np.clip(np.asarray(im)*gain[...,None],0,255)

def materials():
    for style in (0,2):
        write_model_texture('pc_scope_'+str(style),scope(style),clamp=True,
                            plus={'$color2':'[1.46 1.48 1.43]'})

def console(style):
    m=booth.console(style,False)
    m.name='pc_instrument_'+str(style)
    old=len(m.tri)
    m.tri=[tri for tri in m.tri if not tri.startswith(booth.GLASS+'\n')]
    assert old-len(m.tri)==2
    # Work in real distances along the sloped face. The positive u axis
    # points right for a player standing at the keyboard in either room.
    tilt=.298
    length=math.hypot(1.,tilt)
    def position(u,v,d):
        return [-u,11.98-tilt*(55.3-42.)+(d-tilt*v)/length,55.3+(v+tilt*d)/length]
    def plate(x,y,w,h,r,profile,col):
        rings=[]
        for inset,depth,_ in profile:
            pts,_=booth.rounded(x-w*.5+inset,x+w*.5-inset,y-h*.5+inset,y+h*.5-inset,max(.05,r-inset))
            rings.append(np.array([position(u,v,depth) for u,v in pts]))
        booth.skin(m,rings,[[g] for _,_,g in profile],col,loop=True)
        ring=rings[-1]
        c=ring[:-1].mean(0)
        booth.skin(m,[ring,c+(ring-c)*.0001],profile[-1][2],col,loop=True)
    # Ceramic insert, one inset LCD and a thin folded bezel.
    plate(0,0,73.6,22.72,1.3,[(0,.08,.51),(.24,.30,.86),(.55,.35,.98)],booth.SILVER)
    plate(-18.05,0,34.4,18.05,1.03,[(0,.36,.46),(.25,.68,.94),(.58,.93,.87)],booth.SLATE)
    p=[[position(u,v,.978) for u in (-34.05,-2.05)] for v in (8.,-8.)]
    m.grid('pc_scope_'+str(style),booth.smd(p),[[(0.,0.),(1.,0.)],[(0.,1.),(1.,1.)]])
    # Actual raised switches, grey wells, translucent status keys and
    # two short faders with caps at different heights on the two desks.
    for j in range(3):
        for i in range(4):
            x=3.0+4.37*i
            y=5.1-5.0*j
            plate(x,y,3.8,4.0,.6,[(0,.37,.45),(.16,.55,.81)],booth.SLATE)
            col=booth.WHITE
            if (i,j) in ((0,0),(1,0),(0,1+style//2)):col=booth.CITRUS
            if (i,j)==(3,2):col=booth.HONEY
            plate(x,y,2.95,3.23,.46,[(0,.54,.56),(.17,1.35,.8),(.35,1.5,.99)],col)
    for i,x in enumerate((21.,25.7)):
        plate(x,0,1.2,15.2,.43,[(0,.37,.58),(.12,.49,.79)],booth.SLATE)
        y=(3.9 if i else -2.0)*(-1 if style==2 else 1)
        plate(x,y,3.67,2.65,.42,[(0,.47,.54),(.14,1.61,.71),(.31,1.79,.96)],booth.WHITE)
    for y in (-4.2,4.2):
        plate(32.,y,5.6,5.6,2.72,[(0,.36,.32),(.19,.62,.48),(.47,1.0,.87)],booth.SLATE)
        plate(32.,y,4.2,4.2,2.08,[(0,.96,.53),(.12,2.6,.81),(.35,2.82,.98)],booth.WHITE)
        plate(32.,y+.84,.42,1.09,.1,[(0,2.84,.96),(.04,2.875,.96)],booth.SLATE)
    return m
