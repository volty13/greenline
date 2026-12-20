"""Procedural materials in linear elevation coordinates for the lightwell."""
import numpy as np
from textiles import color, sm, gauss, mix, uv, fbm, noise, sat, write_model_texture
from PIL import Image, ImageDraw, ImageFilter

def paint(name,rgb,alpha=None,env=None):
    if alpha is not None:
        rgba=np.dstack((rgb,np.clip(alpha,0,255)))
        plus={'$translucent':1}
        if env:
            plus.update({'$envmap':'greenline/gl_atrium','$envmaptint':env})
        write_model_texture('gd_'+name,rgba,plus=plus,clamp=True)
    else:
        # Compensate for HDR exposure inside the roofed court. The porcelain
        # and metallic details should still be dimmer than the grow lights.
        boosts={
            'well':'[1.212 1.335 .89]', 'west':'[1.205 1.222 1.01]',
            'east':'[1.205 1.222 1.01]', 'lining':'[1.12 1.16 1]',
            'blade':'[1.13 1.19 1.01]', 'culm':'[1.10 1.13 1.0]',
            'moss':'[1.16 1.21 1]', 'sill':'[1.05 1.05 1.03]',
            'batten':'[1.06 1.06 1.03]'}
        write_model_texture('gd_'+name,rgb,plus={'$color2':boosts[name]},clamp=True)

def frame_textures():
    # Anodized aluminium: clear outer edges, dark reveal and rubber backing.
    for stem,vertical in (('batten',True),('sill',False)):
        x,y=uv(128,256)
        metal=color(x,[
           (0,[22,32,14]),(.04,[39,47,19]),(.11,[73,81,39]),(.145,[87,95,49]),
           (.19,[104,107,76]),(.24,[59,60,46]),(.28,[61,61,57]),(.3,[84,85,79]),
           (.38,[92,92,85]),(.7,[82,82,74]),(.73,[133,134,115]),(.77,[212,214,178]),
           (.85,[116,123,72]),(.97,[62,75,31]),(1,[34,43,17])])
        gloss=gauss((y-.21)/.15)*.15+gauss((y-.7)/.2)*.10
        gloss+=gauss((y-.63)/.018)*.035+gauss((y-.12)/.007)*.056
        edge=(.22 if vertical else .06)*(gauss(y/.025)+gauss((y-1.)/.025))
        metal*= (1.-edge+gloss + .026*fbm(x,y,18,8,layers=3))[...,None]
        if not vertical:
            metal+= (24*sm(.2,.8,x))[...,None]
        paint(stem,metal)
    x,y=uv(128,256)
    paint('lining',color(x,[(0,[83,100,21]),(.28,[187,225,12]),(.56,[212,242,24]),(1,[80,96,23])])*
        (.8+.24*sm(0,.35,y)-.25*gauss((y-1)/.2))[...,None])

    # The reflected ceiling, segmented daylight bands and structural shadows
    # are continuous across the five separate panes. Preserve clear sightlines
    # through the original lower window with an optical green tint.
    x,y=uv(1024,512)
    shade=(.63+.31*np.sin(x*3.1+y*.3)-.22*y)
    facet=np.floor(np.minimum(x,.999)*5)
    seam=np.minimum((5*x)%1,1-(5*x)%1)
    lamp=gauss((y+.032*x-.18)/.003)*sm(.17,.18,(x*2.7)%1)*sm(.35,.34,(x*2.7)%1)
    sx=x+y*.32
    band=sm(.02,.026,sx)*sm(.085,.074,sx)+sm(.188,.197,sx)*sm(.256,.245,sx)
    bolt=gauss((sx-.393)/.012)+gauss((sx-.402)/.0025)
    day=sm(.27,.29,y+.13*x)*sm(.47,.45,y+.13*x)
    fade=sm(1,.05,y)
    a=9.+2.7*np.sin(facet*5.2)+33*sm(.6,.0,x)+3.8*fade
    a+=fade*(29*band+35*bolt+25*day*sm(.5,.2,x))+49*lamp
    a+=43*gauss((seam-.04)/.005)+9*gauss((seam-.036)/.035)
    shade_roof=sm(.164,.16,y-.046*x)*sm(.104,.108,y-.046*x)
    beam=gauss((y-.045*x-.154)/.0027)+.4*gauss((y-.046*x-.107)/.0022)
    a+=12*shade_roof+25*beam+gauss((seam-.086)/.0021)*12
    tint=mix((213,238,120),(252,255,234),sat(.41*shade+band+bolt+lamp+.45*day))
    # Keep the side lights' existing reflections. Reduce blue where the
    # central glass faces direct sun, away from the silver corner reflection.
    tint[...,2]*=1.-.56*sm(.33,.51,x)
    paint('mirror',tint,a,'[.19 .22 .16]')
    x,y=uv(512,128)
    lift=.55*gauss((x-.48)/.25)+.38*gauss((x-.83)/.11)+.34*gauss((x-.21)/.06)
    optic=sm(0,.08,y)*sm(1,.86,y)
    tint=mix((161,207,14),(235,255,31),sat(lift+.23*optic+.19*y))
    a=45.+22*lift+8*sm(.35,.05,y)+6*np.sin(np.floor(x*5)*3.2)
    seam=np.minimum((5*x)%1,1-(5*x)%1)
    a+=35*gauss((seam-.045)/.01)+14*gauss((y-.15+.08*x)/.024)
    a-=13*gauss((y-.76)/.215)
    paint('veil',tint,a,'[.078 .104 .044]')
    x,y=uv(32,64)
    ao=88*gauss(y/.38)+31*gauss(y/.82)+26*gauss(y/.083)
    paint('falloff',mix((27,31,34),(113,113,120),y),ao)

def foliage_textures():
    x,y=uv(256,1024)
    k=y*8
    v=k-np.floor(k)
    # A row for each of the shaded/sunlit young and old culm colors.
    rows=np.array([
      [44,68,5], [63,94,5], [87,124,5], [109,150,4],
      [143,177,6],[166,202,9],[196,225,12],[218,243,37]],float)
    mid=rows[np.floor(k).astype(int)]
    edge=gauss((x-.27)/.17)
    key=gauss((x-.42)/.10)
    rim=gauss((x-.484)/.025)
    shine=gauss((x-.334)/.015)
    shade=.48+edge*.49+.38*key+.1*gauss((x-.20)/.03)
    shade+=.028*fbm(x,y,33,8,4,seed=701)+.07*fbm(x,y,10,26,4,seed=21)
    shade*= .98-.20*gauss((v-.93)/.037)-.08*gauss((v-.10)/.22)
    internode=mid*shade[...,None]
    internode+=np.array([75.,92.,17.])*(key*.4+rim+shine*.5)[...,None]
    seam=v+.008*fbm(x,y,8,7,3)
    internode*= (1.-.39*gauss((seam-.844)/.011))[...,None]
    internode=mix(internode,[221,223,105],gauss((seam-.881)/.012)*.59)
    internode+=np.array([37.,32.,2.])*gauss((seam-.816)/.013)[...,None]
    paint('culm',internode)
    # Leaves have a folded midrib, fine parallel veins and translucent tips.
    x,y=uv(128,1024)
    k=y*8
    v=k-np.floor(k)
    lamina=np.array([
      [26,49,3], [43,74,2], [66,103,1], [92,132,4],
      [130,174,6],[165,199,9],[204,232,13],[244,252,31]],float)[np.floor(k).astype(int)]
    dist=np.abs(x-.5)
    shade=.87+.20*gauss((v-.42)/.31)+.17*sm(.49,.53,x)-.16*gauss(v/.13)
    shade+=.026*fbm(x,y,20,7,4,seed=4321)+.08*gauss((dist-.27)/.093)
    shade+=.22*gauss((dist-.48)/.014)+.055*gauss((dist-.29)/.012)
    leaf=lamina*shade[...,None]
    leaf+=np.array([68.,72.,11.])*gauss(dist/.022)[...,None]
    leaf+=np.array([38.,31.,0.])*sm(.4,.03,v)[...,None]
    leaf+=np.array([52.,65.,3.])*gauss((x-.949)/.044)[...,None]
    paint('blade',leaf)
    x,y=uv(512,512)
    # Moss and cushioned groundcover act as a scale cue below the long stems.
    f=fbm(x,y,8,6,6,p=.77,seed=30)*.105+fbm(x,y,42,38,3,seed=400)*.16
    f+=.14*fbm(x,y,5,7,4,seed=31)
    light=(1.-y)*.73-.2*gauss((x-.12)/.12)+.15*gauss((x-.32)/.09)
    v=light+.14+f
    col=color(v,[(-.3,[25,39,2]),(.25,[50,68,4]),(.53,[85,109,6]),
                 (.84,[136,160,2]),(1.09,[174,198,12]),(1.45,[218,237,52])])
    paint('moss',col)

def lightwell(shapes, name, a,b,z0,z1,pier=False):
    """Render a sunlit recess with the actual leaves' projected shadows."""
    w,h=(256,512) if pier else (1024,1024)
    x,y=uv(w,h)
    rng=np.random.default_rng(1285)
    projection=Image.new('L',(w,h))
    dr=ImageDraw.Draw(projection)
    for outline,weight in shapes:
        p=np.array(outline)
        mu=np.mean(p[:,0])
        if mu<a-24. or mu>b+38.:continue
        sh=.8+.24*np.mean(p[:,2])
        du=(p[:,0]-a-13.-4.*sh)/(b-a)
        dv=(z1-p[:,1]+7.5+sh)/(z1-z0)
        if max(dv)<0 or min(dv)>1:continue
        dr.polygon(list(zip(du*w,dv*h)),int(232*weight))
    shadow=np.array(projection.filter(ImageFilter.GaussianBlur(radius=1.6 if pier else 2.4)),dtype='f')/255.
    soft=np.array(projection.filter(ImageFilter.GaussianBlur(radius=6.9 if pier else 14.5)),dtype='f')/255.
    # Side wall and return-ceiling perspective are shaded as a deep reveal.
    xedge=.105 if pier else .124
    tilt=.11*x+.038 if pier else .12*x+.03
    side=sm(xedge+.002,xedge-.001,x)
    roof=sm(tilt+.005,tilt-.001,y)
    dy=y-tilt
    darken=.53*gauss(x/.245)+.28*gauss((x-.56)/.17)*gauss((y-.53)/.41)
    light=.815+.19*gauss((y-.68)/.31)-darken
    light+=.22*gauss((x-.31)/.107)*gauss((y-.60)/.5)
    light+=.125*gauss((x-.76)/.226)*gauss((y-.72)/.29)
    light-=.34*gauss(dy/.135)+.19*gauss((y-.41)/.15)*gauss((x-.9)/.22)
    light+=.045*fbm(x,y,4,4,6,seed=34)
    # Uneven bounced light under the canopy.
    light-=.18*soft+.15*shadow
    light+=.048*sm(.45,.44,x+.43*y)
    light-=.10*sm(.49,.497,x+.45*y)*sm(.552,.546,x+.45*y)
    light+=.115*sm(.045,.037,np.abs(.36-x-.40*y))*sm(.68,.35,y)
    # Smooth joint, white bevel, green wall return.
    light-=.096*gauss((x-xedge)/.003)
    light-=.15*gauss((y-.68-.022*x)/.0025)
    light+=.082*gauss((y-.684-.022*x)/.0025)
    if pier:light-=.074
    col=color(light,[(-.5,[40,57,7]),(0,[96,134,7]),(.24,[141,182,7]),
                    (.52,[184,224,9]),(.77,[217,246,14]),(1,[236,255,27]),(1.3,[249,255,73])])
    ceiling=color(.51+.31*gauss((x-.63)/.32)-.18*gauss((x-.1)/.13)-.25*gauss(dy/.009),[
                    (0.,[70,90,16]),(.45,[120,154,7]),(.83,[155,188,11]),(1,[185,222,22])])
    ceiling+=np.array([93,84,21])*(gauss((dy+.021)/.007)*sm(.09,.15,x))[...,None]
    for k in (.24,.48,.72,.96):
        ceiling*=(1-.105*gauss((x-k+y*.42)/.002))[...,None]
    col=mix(col,ceiling,roof)
    wall=color(.42+.21*y-.29*gauss((x-.044)/.025)-.22*gauss(y/.14)-.14*shadow,[
                    (0.,[59,76,15]),(.4,[114,139,7]),(.6,[165,196,11]),(1.,[218,247,25])])
    wall+=np.array([80,92,42])*gauss((x-.072)/.005)[...,None]
    col=mix(col,wall,side)
    if not pier:
        # An offset, soft duplicate of the modeled leaf shadows falls across
        # the near wall of the recess, which catches less direct skylight.
        echo=np.roll(np.array(projection.filter(ImageFilter.GaussianBlur(radius=5.1)),
                             dtype='f')/255.,(-35,-199),axis=(0,1))
        echo*=sm(.38,.25,x)*sm(.07,.135,x)*sm(.90,.73,y)
        col*= (1.-.145*echo)[...,None]
        col[...,0]*=1.-.067*sm(.36,.20,x)
        col[...,2]*=.74
    ao=.22*gauss(x/.015)+.25*gauss((1.-x)/.014)+.33*gauss(y/.016)+.22*gauss((1.-y)/.013)
    col*= (1.-ao)[...,None]
    col+=rng.normal(0,1.25,(*x.shape,1))
    paint(name,col)


