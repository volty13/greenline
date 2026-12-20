"""Original model shaders for the sunken conservatory, in local planter coordinates."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from textiles import uv, gauss, sm, fbm, color, sat, mix, write_model_texture

def finish(name,rgb,boost=(1.08,1.08,1.025)):
    write_model_texture('us_'+name,rgb,clamp=True,plus={'$color2':'[%.3f %.3f %.3f]'%boost})

def architecture():
    x,y=uv(128,256)
    # Satin-finished aluminium reveal with the yellow light channel just inside.
    ribbon=color(x,[(0,[49,60,37]),(.085,[86,105,66]),(.135,[194,207,166]),(.16,[227,229,199]),
                    (.29,[235,241,218]),(.31,[183,191,165]),(.365,[251,253,223]),(.4,[198,205,172]),
                    (.52,[178,188,153]),(.55,[85,95,60]),(.56,[246,250,146]),(.574,[255,255,225]),
                    (.693,[255,255,210]),(.705,[254,235,88]),(.74,[129,153,49]),(.84,[66,81,21]),
                    (1,[42,56,8])])
    ribbon *= (1+.024*fbm(x,y,10,8,2,seed=532)+.05*gauss((y-.4)/.15))[...,None]
    finish('rail',ribbon,(1.13,1.12,1.0))
    x,y=uv(128,256)
    # Slightly warm opal wash. Concrete and glass walls enclose a much darker soil bed.
    foot=gauss((y-.82)/.12)+.6*gauss((y-.94)/.03)
    backdrop=color(y,[(0,[51,63,38]),(.09,[84,108,49]),(.30,[118,148,34]),
                     (.6,[154,184,30]),(.77,[186,213,50]),(.88,[239,243,92]),
                     (.935,[252,254,123]),(.982,[104,128,26]),(1,[54,76,15])])
    backdrop*= (.86+.13*gauss((x-.3)/.29)+.036*fbm(x,y,4,4,4,seed=120))[...,None]
    backdrop+=np.array([27,25,11])*foot[...,None]
    rim=sm(.004,.012,np.minimum(x,1.-x))
    backdrop*= .72+.28*rim[...,None]
    backdrop+=np.array([33,38,28])*gauss((x-.014)/.003)[...,None]
    # Sky fill from the open grate reaches the white wall of the recess.
    # Keep the foliage green and the areas between stems a paler citron.
    backdrop=.86*backdrop+.14*(backdrop@np.array([.22,.71,.07]))[...,None]
    backdrop+=np.array([13,5,21])*(.84+.16*rim[...,None])
    finish('opal',backdrop)
    x,y=uv(256,512)
    # Four pewter / warm gravel gemstone rows with diffuse occlusion low on the side.
    i=(4*y).astype(int);v=(4*y)%1.
    stone=np.array([[131,145,95],[206,200,158],[182,189,136],[90,115,60]])[i]
    veins=fbm(x,y,10,20,5,seed=808)+.3*fbm(x,y,35,39,3,seed=71)
    app=.93+.21*gauss((x-.55)/.12)-.45*sm(.15,1,v)+.13*veins
    finish('stone',stone*app[...,None])

def vegetation():
    x,y=uv(128,512);row=(8*y).astype(int);v=(8*y)%1.
    # Segmented canes. One dark side and one yellow catching the concealed uplight.
    base=np.array([[63,79,14],[69,89,13],[83,105,16],[101,126,14],[123,151,12],[154,188,14],
                   [181,202,18],[213,227,35]])[row]
    gain=.38+.38*gauss((x-.67)/.17)+.55*gauss((x-.345)/.17)
    gain+=.08*gauss((x-.79)/.035)+.063*fbm(x,y,22,10,4,seed=731)
    gain*=1-.29*gauss((v-.81)/.042)-.16*gauss((v-.04)/.21)
    cane=base*gain[...,None]
    cane+=np.array([56,53,7])*gauss((x-.293)/.041)[...,None]
    cane+=np.array([72,67,13])*gauss((x-.72)/.034)[...,None]
    cane=mix(cane,[242,233,111],gauss((v-.886)/.017)*.65)
    cane*=1-.51*gauss((v-.853)/.012)[...,None]
    finish('cane',cane,(1.07,1.135,1.0))
    x,y=uv(128,1024);row=(8*y).astype(int);v=(8*y)%1.
    # Laminated leaf. Folded cross section gets a pale spine and translucent sun edge.
    data=np.array([[27,56,19],[38,72,16],[55,98,17],[83,123,14],[110,155,15],
                   [150,189,7],[184,221,12],[226,241,34]],float)
    illum=.82+.17*gauss((v-.48)/.25)+.19*sm(.47,.52,x)-.18*gauss((v-.91)/.16)
    illum+=.07*gauss((x-.02)/.02)+.025*fbm(x,y,18,8,3,seed=202)
    leaf=data[row]*illum[...,None]
    feather=gauss((x-.93)/.048)+.72*gauss((x-.5)/.027)+.63*gauss((x-.042)/.021)
    leaf+=np.array([63,61,12])*feather[...,None]
    leaf+=np.array([27,23,4])*sm(.5,.04,v)[...,None]
    finish('leaf',leaf,(1.105,1.14,1.015))

def substrate(name,dim,lamps,wells,cast):
    # A bespoke cast of all stems and leaves on the three recessed bases, with
    # scale-calibrated umbra/penumbra to hold natural depth from the grate above.
    a,b=dim
    w,h=(512,512) if name=='center' else (1024,512)
    u,v=uv(w,h);x=(u-.5)*a;y=(v-.5)*b
    mask=Image.new('L',(w,h))
    dr=ImageDraw.Draw(mask)
    for p in cast:
        s=(p[:,0]+.18*p[:,2])/a+.5
        t=(p[:,1]-.14*p[:,2])/b+.5
        dr.polygon([(round(i*w),round(j*h)) for i,j in zip(s,t)],fill=255)
    shadow=np.array(mask.filter(ImageFilter.GaussianBlur(2.4)),dtype='f')/255.
    soft=np.array(mask.filter(ImageFilter.GaussianBlur(9.4)),dtype='f')/255.
    chamfer=abs(x)/a+abs(y)/b
    wave=.36*fbm(u,v,8,6,5,p=.6,seed=81)+.25*fbm(u,v,58,50,5,p=.68,seed=307)+.27*fbm(u,v,114,80,3,p=.6,seed=202)
    back=color(wave,[(-.74,[34,52,21]),(-.39,[49,75,29]),(-.07,[74,95,41]),(.18,[97,125,41]),
                      (.58,[129,149,48]),(.97,[164,188,52])])
    glow=np.zeros_like(u)
    for a0,b0,r,g in lamps:
        s=((x-a0)**2+(y-b0)**2)/(r*r)
        glow+=g*(.45*np.exp(-s*.27)+.86*np.exp(-s)+.30*np.exp(-s*2.7))
    back+=np.array([122,118,20])*glow[...,None]
    rim=np.minimum(a*.5-abs(x),b*.5-abs(y))
    back+=np.array([99,98,41])*(.9*gauss((rim-10)/26)+.45*gauss(rim/88))[...,None]
    back*= (1.-.26*shadow-.22*soft)[...,None]
    for px,py,rx,ry in wells:
        s=((x-px)/rx)**2+((y-py)/ry)**2
        back*=1.-.43*np.exp(-1.65*s)[...,None]
    back=.81*back+.19*(back@np.array([.22,.71,.07]))[...,None]
    back+=np.array([10,6,12])
    finish('bed_'+name,back,(1.08,1.085,1.0))

