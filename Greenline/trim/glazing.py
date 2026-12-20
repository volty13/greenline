"""VTF synthesis for the frosted glass galleries.

All artwork is procedural. Distances are in Source units, u right and v down.
"""
import os
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as ndi
from textiles import uv,sm,sat,gauss,mix,fbm,color,write_model_texture

def silhouette(w,h,stem,branch,seed,sigma):
    """Analytic tapered stems and curled lanceolate leaves on the sunshade."""
    rng=np.random.default_rng(seed)
    m=Image.new('L',(w*3,h*3))
    draw=ImageDraw.Draw(m)
    def line(x,y,x1,y1,width,value):
        draw.line((x*3,y*3,x1*3,y1*3),fill=value,width=max(1,int(width*3)))
    def leaf(x,y,theta,l,r,slump,value):
        t=np.linspace(0,1,16)
        p=x+l*np.cos(theta)*t
        q=y+l*np.sin(theta)*t+slump*t*t
        b=r*np.sin(np.pi*t**.85)**1.15
        dx=-b*np.sin(theta); dy=b*np.cos(theta)
        pts=np.column_stack([np.r_[p+dx,(p-dx)[::-1]],np.r_[q+dy,(q-dy)[::-1]]])*3
        draw.polygon([tuple(pt) for pt in pts],fill=value)
    for x,y,slope,r in stem:
        for i in range(-2,5):
            y0=y+i*43
            x0=x+(y0-y)*slope
            dx=43*slope+rng.uniform(-1.1,1.1)
            line(x0,y0,x0+dx,y0+43,r,242)
            line(x0-slope*1.35,y0-1.35,x0+slope*1.35,y0+1.35,r*1.38,251)
    for x,y,theta,L,n,scale in branch:
        dx,dy=L*np.cos(theta),L*np.sin(theta)
        curve=rng.uniform(-8.,8.)
        for j in range(10):
            t=j*.1; k=(j+1)*.1
            line(x+t*dx,y+t*dy+curve*t*t,x+k*dx,y+k*dy+curve*k*k,(2.5-t*2)*scale,226)
        for k in range(n):
            t=(k+rng.uniform(.25,.95))/n
            ox,oy=x+dx*t,y+dy*t+curve*t*t
            th=theta+rng.uniform(.7,1.35)*(-1 if k%2 else 1)
            d=rng.uniform(3.,7.)*scale
            ex,ey=ox+np.cos(th)*d,oy+np.sin(th)*d
            line(ox,oy,ex,ey,scale,194)
            for a in range(rng.integers(2,5)):
                phi=th+rng.uniform(-1.,1.)
                size=rng.uniform(12.,28.)*scale
                leaf(ex,ey,phi,size,size*rng.uniform(.064,.112),size*rng.uniform(.2,.48),int(rng.integers(166,252)))
    field=ndi.gaussian_filter(np.asarray(m,dtype='f')/255,sigma*3.)
    return field

def sample(mask,u,v):
    return ndi.map_coordinates(mask,[v*3,u*3],order=1,mode='nearest')

def slat(q,lo,hi,soft):
    return sm(lo-soft,lo+soft,q)*sm(hi+soft,hi-soft,q)

def endshade(x,y,w,h):
    edge=np.minimum(x,w-x)
    return -.088*gauss(edge/18.)-.069*gauss(y/12.)-.070*gauss(edge/4.2)-.024*gauss((y-h)/2.8)

def glass(name,w,h,width,height,pitch=128,offset=0):
    nx,ny=uv(width,height)
    x,y=nx*w,ny*h
    c=0.
    # Shallow cavity fall-off under the upper truss.
    if name=='tr_orchard':
        c=.294+.104*ny+.105*gauss((x-78)/132.)-.018*nx+.028*gauss((x-122)/40)
        c+=.072*gauss((x-96)/92)*gauss((y-81)/68)
        # A patch of sunlight crossing two bamboo stems, with a second branch
        # casting a much softer silhouette from the rear of the lightbox.
        leaves=silhouette(w,h,[(91,68,.55,10.5),(205,94,-.22,3.)],[
            (88,60,3.55,38,5,.64),(92,62,-.52,45,5,.55),
            (231,101,3.72,74,8,.95),(233,113,3.08,76,6,.86),
            (183,108,4.05,47,5,.76),(204,101,-.46,56,4,.72)
        ],146,1.8)
        shade=sample(leaves,x,y)
        sun=slat(x-y*.48,22,121+.34*y,7)*slat(y-.021*x,50.,140.,7.)
        sun*=.70+.30*gauss((x-128)/63.)
        c+=.12*gauss((x-134)/82.)*gauss((y-93.)/37.)
        c+=sun*(.406-.415*shade)
        c+=.044*sun*gauss((x-143)/28)
        c-=.051*shade
    elif name=='tr_orchard_b':
        # A separate sun patch over the opposite resupply door. Match the
        # shared roof pitch while avoiding duplicate tree silhouettes.
        c=.29+.13*ny+.124*gauss((x-102.)/161.)+.056*gauss((x-170.)/62.)
        leaves=silhouette(w,h,[(142,75,.39,6.5),(127,105,-.2,3.8),(71,80,.54,3.4)],[
            (146,75,3.85,66,8,.95),(148,92,-.31,50,5,.67),
            (125,113,3.60,72,6,.83),(120,86,4.52,57,6,1.08),
            (77,95,3.57,62,7,.71),(214,106,4.44,53,4,.83)
        ],226,1.85)
        shade=sample(leaves,x,y)
        sun=slat(x-y*.48,38.,178.,7.)*slat(y+.055*x,65.,154.,9.)
        c+=.093*gauss((x-145.)/86.)*gauss((y-112.)/41.)
        c+=sun*(.39-.35*shade)-.044*shade
    elif name in ('tr_west_a','tr_west_b'):
        # Reflected sun over the two rear openings, with different stems,
        # softer penumbrae, and mullions registered to each wall's module.
        if name=='tr_west_a':
            stems=[(97,61,.38,5.6),(213,75,-.16,4.1),(239,85,-.06,2.1)]
            leaves=[(104,75,3.54,64,5,.79),(107,98,-.84,75,6,.83),
                    (215,69,3.72,54,4,.79),(217,90,3.33,77,6,.93),
                    (231,101,-.48,74,7,.8),(245,111,3.78,44,4,.84)]
            bank,seed=148.,613
            beam=slat(x-y*.41,34.,196.,10.)*slat(y+.04*x,53.,149.,10.)
            beam+=.52*slat(x-y*.41,213.,256.,9.)*sm(64.,81.,y)
        else:
            stems=[(169,91,.44,5.8),(186,50,.51,3.7),(276,62,.32,4.4)]
            leaves=[(147,41,3.35,57,6,1.),(167,82,3.96,63,5,.82),
                    (203,71,-.32,61,6,.9),(276,67,3.44,74,6,.75),
                    (292,100,3.23,74,7,1.04),(283,91,-.48,39,4,.62)]
            bank,seed=221.,854
            beam=slat(x-y*.46,112.,270.,9.)*slat(y-.038*x,40.,152.,10.)
            beam+=.43*slat(x-y*.46,35.,86.,8.)*sm(76.,107.,y)
        shadow=sample(silhouette(w,h,stems,leaves,seed,2.1),x,y)
        c=.291+.13*ny+.132*gauss((x-bank)/159.)
        c+=.124*gauss((x-bank)/108.)*gauss((y-95.)/56.)
        c+=beam*(.325-.258*shadow)-.048*shadow
    elif name=='tr_canopy':
        c=.34+.102*ny+.065*gauss((x-512)/400.)+.05*gauss((x-340)/290.)
        # A wider, lower contrast wash on the return sealed behind the pipes.
        leaf=silhouette(w,h,[(372,70,.39,5),(436,76,-.38,3),(614,34,.48,5),(756,56,.19,4),(905,76,-.2,4)],[
            (604,54,-.48,84,8,.83),(392,96,4.65,60,5,.65),(418,86,3.76,58,5,.75),
            (900,84,3.66,84,8,.95),(911,74,-.45,64,5,.57),
            (717,68,3.67,78,6,.9),(767,93,4.45,47,5,.72)
        ],411,2.1)
        shade=sample(leaf,x,y)
        slot=x-y*.48
        beam=slat(slot,224.,890.,14.)*slat(y,48,128,10.)
        beam*=1-.83*slat(slot,440.,512.,8.)-.61*slat(slot,696.,721.,7.)
        c+=beam*(.265-.23*shade)-.031*shade
        c+=.115*gauss((x-717)/321.)*gauss((y-88)/48.)
        c+=.095*gauss((x-148)/96.)*gauss((y-91)/54.)
    elif name=='tr_transom':
        c=.216+.267*ny**1.25+.041*gauss((x-180)/164)
        shade=sample(silhouette(w,h,[(170,89,.30,6),(214,85,.06,2.6),(479,48,-.38,4)],[
            (167,83,4.45,35,3,.6),(213,95,3.81,54,5,.59),(210,73,4.95,41,4,.73),
            (242,116,3.25,69,6,.78),(479,60,3.55,94,8,1.1),(502,98,4.57,58,5,.9)
        ],584,1.77),x,y)
        beam=slat(x-.35*y,116,225,12.)*slat(y,54,150,9.)
        beam+=slat(x-.4*y,449,510,9.)*slat(y,63,149,14.)*.53
        spot=gauss((x-191.)/(52.+.29*y))
        c+=spot*(.248-.10*ny)+beam*(.237-.315*shade)-.037*shade
        c+=.155*gauss((x-183.)/75.)*gauss((y-115)/24.)
        c+=.118*gauss((x-522)/123.)*gauss((y-87)/70.)
    elif name=='tr_prom':
        c=.24+.129*ny+.052*gauss((y-100)/44.)
        for k in [216,584,952,1320]:
            c+=gauss((x-k)/149.)*(.173+.052*gauss((y-64)/54.))
        shade=sample(silhouette(w,h,[(238,80,.53,5.),(596,101,-.44,6.),(880,67,-.42,3.),(1295,88,.23,5.)],[
            (240,84,4.73,54,7,1.),(243,76,-.4,81,8,.75),(600,90,3.13,94,8,.84),
            (883,73,3.74,84,8,.84),(1301,82,3.22,118,9,1.)
        ],761,2.65),x,y)
        c+=.087*slat(x-y*.47,1130,1360,24)*gauss((y-77)/47.)
        c-=.082*shade
    else:
        raise ValueError(name)
    c+=endshade(x,y,w,h)
    # A very low-opacity reflected light pass along each unit, random subtle
    # variations in the glass wash and clean narrow sealing gaskets.
    u=(x-offset)%pitch
    v=(y-64.)%64.
    c+=fbm(nx,ny,max(3,w//64),3,3,.53,284)*.012
    c+=.008*np.sin(1.7*np.floor((x-offset)/pitch))
    c+=.014*sm(42,0,u)
    c-=.18*gauss((np.minimum(u,pitch-u))/.49)
    c+=.087*gauss((u-.92)/.41)
    c-=.16*gauss((np.minimum(v,64.-v))/.55)
    c+=.079*gauss((v-1.)/.37)
    a=color(c,[(0,(62,82,1)),(.25,(99,136,2)),(.50,(135,175,3)),(.75,(181,214,4)),(1.,(228,246,7)),(1.20,(254,255,41))])
    if name=='tr_canopy':
        a+=gauss((x-395)/152.)[...,None]*gauss(y/55.)[...,None]*[2,1,29]
    if name=='tr_transom':
        a+=gauss((x-197)/77.)[...,None]*[4,0,9]
    # Concealed cove lighting fades behind the side bulkhead where the
    # secondary roof changes from sloped to horizontal.
    if name in ('tr_transom','tr_prom'):
        mask=sm(384,447,x) if name=='tr_transom' else 1.
        spill=gauss((y-1.7)/13.)*.38+gauss((y-1.7)/4.3)*.65
        a=mix(a,[241,255,36],mask*spill)
    a+=np.random.default_rng(763).normal(0,.72,ny.shape)[...,None]
    rgb=np.array([float(v) for v in os.environ.get('TR_RGB','1.09 1.08 0.94').split()])
    # The in-engine HDR pass attenuates unlit materials, particularly yellow.
    # Retain headroom in the VTF and lift the highlights via material color.
    a*=rgb
    a[...,1]+=3.
    if name in ('tr_canopy','tr_orchard','tr_orchard_b','tr_west_a','tr_west_b'):
        # Shadow-only lift measured in the shaded corner of the upper bay.
        # Preserve the highlights and the secondary gallery's cove brightness.
        shade=sm(.87,.41,c)
        a[...,0]*=1.+.167*shade
        a[...,1]*=1.+.150*shade
    write_model_texture(name,a,clamp=True,plus={'$color2':'[1.20 1.22 1.0]'})

def panes():
    glass('tr_orchard',296,128,1024,512,128,80)
    glass('tr_orchard_b',296,128,512,256,128,88)
    glass('tr_west_a',368,128,1024,256,128,87.75)
    glass('tr_west_b',368,128,1024,256,128,23.75)
    glass('tr_canopy',1056,128,2048,256,128,0)
    glass('tr_transom',760,132,2048,256,128,120)
    glass('tr_prom',1536,128,2048,256,128,0)
