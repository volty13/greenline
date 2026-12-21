"""Nature and water instruments for the Greenline consoles."""
import numpy as np
from PIL import Image,ImageDraw
from passages.aero import Glass,fade,glow,glaze,WHITE

ATLAS='materials/models/greenline/sp_telemetry.vtf'
GAIN={'$color2':'[1.32 1.36 1.34]'}
LIGHT={'$color2':'[1.24 1.26 1.24]'}
PALE=[(0.,(116,211,240)),(.45,(229,252,252)),(.84,(154,227,234)),(1.,(76,190,217))]
DEEP=[(0.,(24,128,171)),(.38,(8,80,131)),(.68,(1,99,153)),(1.,(14,167,198))]
TEAL=[(0.,(22,147,146)),(.44,(9,105,129)),(.68,(0,112,136)),(1.,(44,196,186))]


def scale(a,x0,x1,y,light=False):
    """Etched graduations. They remain behind the glass and clear of the icon."""
    ink=(12,105,139) if light else (182,248,255)
    q=(a.x-x0)/(x1-x0)
    ticks=np.rint(q*20.)
    dist=np.abs(q*20.-ticks)
    height=np.where(ticks%5==0,.028,.012)
    mask=fade(.085,.035,dist)*fade(height+.002,height-.003,np.abs(a.y-y))
    glaze(a.rgb,ink,.64*mask*(q>-.01)*(q<1.01))


def status(width=1024,height=512):
    """Water flow. The locker has a separate panoramic piece of glass."""
    a=Glass(width*2,height*2,DEEP)
    a.mist(.54,.44,.74,.50,(85,228,254),.64)
    a.mist(a.aspect-.25,.76,.53,.64,(82,201,156),.7)
    a.currents(.86)
    a.arc((-.13,.49),(a.aspect+.24,.42),.29,.0028,.64)
    wide=width>height*3
    x=.56 if not wide else .65
    a.orb(x,.485,.282,'blue')
    # A single glass droplet in the blue lens.
    d=(a.y-.476)/.138
    r=.101*np.sqrt(np.maximum(0.,1-d*d))*(.8+.51*d)
    glaze(a.rgb,(235,255,255),fade(.004,-.002,abs(a.x-x)-r)*fade(.008,.04,r))
    a.mist(x-.055,.524,.014,.028,(38,154,197),.76)
    a.orb(x+.28,.648,.071)
    a.sparkle(x-.136,.24,.093)
    if wide:
        a.orb(3.21,.446,.09)
    scale(a,x+.48,a.aspect-.19,.775)
    a.gloss(.94)
    return a.finish(width,height)


def signal():
    """Backlit greenhouse instrument with one leaf and a sunlit profile."""
    a=Glass(1536,768,PALE)
    a.mist(.63,.35,.80,.54,WHITE,1.)
    a.mist(1.88,.75,.66,.42,(144,218,50),.56)
    a.currents(-1.59,sky=True)
    a.orb(.618,.489,.325,'dew')
    a.leaf((.406,.653),(.816,.265),.124,-.18)
    a.leaf((.415,.669),(.872,.571),.074,-.13)
    a.orb(.768,.627,.067)
    a.sparkle(.40,.27,.12)
    scale(a,1.076,1.861,.806,True)
    a.gloss(.79)
    return a.finish(1024,512)


def meter():
    """Pressure panel in the spawn chair, replacing the pair of flat dials."""
    a=Glass(1536,768,PALE)
    a.mist(1.13,.305,.7,.33,WHITE,.98)
    a.currents(1.56,sky=True)
    a.orb(1.,.51,.324,'world')
    a.arc((.28,.678),(1.72,.24),-.113,.006,.9)
    a.orb(1.5,.36,.078)
    a.orb(.51,.68,.054)
    a.sparkle(.779,.27,.109)
    a.gloss(.75)
    return a.finish(1024,512)


def reader(index):
    # The physical face is 73.36 by 22.56. Only .984 x .962 of each
    # quadrant is sampled. Draw circles at the aspect seen at the chair.
    a=Glass(1628,512,(DEEP,TEAL,TEAL,DEEP)[index])
    cx=(.58,2.50,.68,2.63)[index]
    a.mist(cx,.4,.77,.62,(131,236,255),.54)
    a.currents((.5,2.1,1.19,2.71)[index])
    a.arc((-.13,.515),(3.48,.44),.241+.05*index,.0027,.81)
    if index==0:
        a.orb(cx,.51,.334,'world')
    elif index==1:
        a.orb(cx,.50,.32,'dew')
        a.leaf((cx-.208,.664),(cx+.19,.243),.109)
        a.leaf((cx-.199,.668),(cx+.263,.545),.068)
        a.orb(cx+.13,.628,.066)
    elif index==2:
        a.orb(cx-.049,.51,.29,'lime')
        a.orb(cx+.198,.587,.155,'blue')
    else:
        a.orb(cx,.48,.30,'blue')
        a.orb(cx-.244,.644,.122)
    a.sparkle(cx-.198,.27,.103)
    scale(a,*( (1.22,2.93) if index%2==0 else (.25,1.96) ),.807)
    a.gloss(.85)
    return a.finish(1024,256)


def workstations():
    return np.concatenate([reader(i) for i in range(4)])


def cabinet():
    """Keep the original quiet black-and-white spectrum under curved glass."""
    a=Glass(1024,496,[(0.,(50,67,76)),(.43,(24,37,44)),(.87,(39,55,64)),(1.,(74,90,94))])
    a.mist(1.05,.95,1.3,.52,(140,178,180),.16)
    a.arc((-.13,.42),(2.21,.17),-.215,.003,.26)
    # A single variable-height chart. The old silhouette is preserved
    # even with the reflective strip reduced to a few pixels in the mip.
    levels=(1.1,1.4,1.4,2.,4.,5.,4.7,3.8,6.,5.,4.,2.,3.,5.3)
    for i,level in enumerate(levels):
        x=.215+.125*i
        w=.083
        top=.783-level*.068
        d=np.maximum(abs(a.x-x)-w/2+.011,0.)**2+np.maximum.reduce(
            [np.zeros_like(a.y),top+.011-a.y,a.y-.772])**2
        glaze(a.rgb,(211,226,228),fade(.000159,.000065,d))
        glaze(a.rgb,WHITE,glow((a.y-top-.015)/.015)*fade(.000142,.000073,d))
    a.gloss(1.08)
    im=Image.fromarray(a.finish(plate='mono'))
    dr=ImageDraw.Draw(im)
    for box in ((90,102,539,126),(845,102,925,126)):
        dr.rounded_rectangle(box,radius=11,fill=(229,238,238))
    return np.asarray(im.resize((512,256),Image.Resampling.LANCZOS))


def boiler():
    a=Glass(888,512,TEAL)
    a.mist(.40,.56,.67,.40,(23,192,226),.72)
    a.currents(.824)
    a.orb(.498,.476,.248,'dew')
    a.orb(.788,.635,.066)
    scale(a,.921,1.565,.764)
    a.gloss(.85)
    return a.finish(512,256)


def level():
    # A fluid level in the round pressure receiver on the boiler. Keep
    # the luminous meniscus below the reflection of the top window.
    a=Glass(512,512,DEEP)
    x,y=a.x,a.y
    f=y-.516-.034*np.sin(7.23*x-.21)
    glaze(a.rgb,(9,216,237),.72*fade(-.02,.08,f))
    glaze(a.rgb,WHITE,.98*glow(f/.018))
    a.mist(.54,.78,.41,.13,(84,250,242),.72)
    r=np.hypot(x-.5,y-.5)
    glaze(a.rgb,WHITE,.47*glow((r-.452)/.016))
    a.orb(.635,.698,.077)
    a.orb(.748,.595,.041)
    a.gloss(1.17)
    return a.finish(256,256)
