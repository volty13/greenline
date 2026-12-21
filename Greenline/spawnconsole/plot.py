"""Glass world chart for the inclined display in the two main spawns."""
import math
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from passages.aero import Glass,earth,ramp,fade,glow,glaze,WHITE

# Draw in physical dimensions, then sample the real 247.44 x 155.22 sheet
# into the power-of-two export. Both boards display the same north-up grid.
W=2560
H=round(W*155.22/247.44)
NORTH,SOUTH=85.,-62.
CENTRES=(
    (-123,49),(-118,34),(-96,32),(-74,41),(-99,19),(-46,-23),(-70,-34),
    (-19,64),(0,51),(19,60),(38,55),(31,31),(18,-34),(55,25),(77,29),
    (104,1),(121,31),(139,36),(151,-34)
)


def project(lon,lat):
    q=(lat-SOUTH)/(NORTH-SOUTH)
    width=math.sqrt(1.-.56*(2.*q-1.)**2)
    return W/H*(.5+.465*width*lon/180.),.91-.82*q


def diagram():
    a=Glass(W,H,[(0.,(39,155,201)),(.38,(105,208,235)),(.73,(165,231,236)),(1.,(50,166,200))])
    a.mist(.21,.17,.48,.21,(245,255,255),.81)
    a.mist(1.46,.86,.54,.27,(188,251,155),.68)
    a.arc((-.13,.68),(1.72,.55),-.422,.0028,.86)
    a.arc((-.29,.54),(1.95,.31),-.587,.0017,.7)
    a.arc((-.16,.52),(1.43,.25),.387,.002,.82)
    # A shallow equal-axis relief under a clear pane, using the same
    # coastline mask as the globe on the IT board.
    u,y=a.u,a.y
    q=(.91-y)/.82
    width=np.sqrt(1.-.56*(2.*q-1.)**2)
    lat=SOUTH+q*(NORTH-SOUTH)
    lon=(u-.5)/(.465*width)*180.
    rim=np.maximum(abs(lon)/180.-1,np.abs(q-.5)*2.-1)
    inside=fade(.001,-.003,rim)
    land,grid=earth(lon,lat+0*lon)
    land=gaussian_filter(land,1.35)
    sea=ramp(y+.082*u,[(0.,(9,124,186)),(.32,(11,167,213)),(.61,(0,141,196)),(.97,(5,111,178))])
    # Shore light and the soft underside of raised continents.
    size=H*.008
    base=gaussian_filter(land,size)
    glaze(sea,(6,73,125),.77*np.roll(base,15,axis=0))
    glaze(sea,(88,247,247),np.clip(base*1.35,0,1))
    continents=ramp(y+.145*np.cos(5.1*u-1.6*y)+.06*u,
            [(-.1,(203,244,170)),(.29,(174,226,65)),(.56,(121,203,32)),
             (.79,(36,174,99)),(1.1,(11,141,115))])
    glaze(continents,(245,255,185),.78*(1.-np.roll(land,5,axis=0)))
    glaze(continents,(242,255,202),.44*(1.-base))
    glaze(sea,continents,land)
    glaze(sea,WHITE,.235*glow(grid/.19)+.17*glow(lat/.29))
    glaze(sea,(197,251,255),.56*glow((rim+.01)/.012))
    glaze(a.rgb,(21,104,144),.30*glow((rim-.016)/.034))
    glaze(a.rgb,sea,inside)
    glaze(a.rgb,WHITE,.80*glow((rim-.003)/.0048))
    # A few station lights. Keep the centre open, with no route labels.
    for j,(lon0,lat0) in enumerate(CENTRES):
        x0,y0=project(lon0,lat0)
        r=.0077 if j in (3,5,8,13,17) else .005
        a.mist(x0,y0,2.4*r,2.4*r,(9,105,143),.91)
        a.orb(x0,y0,r,'cyan')
        a.mist(x0,y0,r*.73,r*.73,WHITE,1.)
    a.gloss(1.02)
    return Image.fromarray(a.finish(plate='atlas'))
