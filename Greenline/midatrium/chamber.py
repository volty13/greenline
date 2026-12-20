"""The occupied room behind the curved glass, measured in world units."""
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from textiles import color, gauss, mix, sm, uv, vtf, write_model_texture, write_vmt


ROOT=Path(__file__).resolve().parent
REAR=1021.
RADIUS=275.
# The straight back and the inside face of the glass enclose a half drum.
# Put the light and planter on the same axis halfway across the usable depth.
POT=((1024.-RADIUS+REAR)/2.,0.)
LAMP=(*POT,23.)
# A broad, unobstructed middle light, with equal smaller bays at either end.
HALF_BAYS=np.linspace(13.,90.,6)
JOINTS=np.radians(np.r_[-HALF_BAYS[::-1],HALF_BAYS])


def drum_cut():
    # The 32 stock facets run from z864 to z1088. Preserve their original
    # lightmap response up to the hidden part of the collar. V wraps at z960.
    # Giving the mask 20 units of margin below 864 also protects distant mips.
    src=(ROOT.parent/'shell/tf/materials/greenline/gl_wall.vtf').read_bytes()
    assert struct.unpack_from('<HH',src,16)==(1024,1024)
    assert struct.unpack_from('<I',src,52)[0]==2
    diffuse=np.frombuffer(src,'u1')[-3*1024*1024:].reshape(1024,1024,3)
    rows=np.arange(1024)[:,None]
    alpha=np.broadcast_to(np.uint8((rows<464)|(rows>=984))*255,(1024,1024))
    name='greenline/ma_drumcut'
    vtf(name,np.dstack((diffuse,alpha)))
    write_vmt(name,'LightmappedGeneric',{'$basetexture':name,'$surfaceprop':'metal',
              '$envmap':'greenline/gl_atrium','$envmaptint':'[0.00418 0.00418 0.00361]',
              '$alphatest':1,'$alphatestreference':.5})


def draw_room(m,origin,bottom,top):
    def patch(material,x,y,z,u,v):
        x,y,z,u,v=np.broadcast_arrays(x,y,z,u,v)
        m.grid('ma_'+material,np.stack([x,y,z],axis=-1)-origin,np.stack([u,v],axis=-1))

    def box(x,y,z,w,l,h,t=.29):
        # A soft, bevelled powder-coated post. The atlas U direction encodes
        # face illumination so these props stay stable behind world brushes.
        a=w/2.
        b=l/2.
        c=min(.69,a*.46,b*.46)
        xx=np.array([-a+c, a-c, a, a, a-c,-a+c,-a,-a,-a+c])+x
        yy=np.array([-b,-b,-b+c,b-c,b,b,b-c,-b+c,-b])+y
        lum=np.array([.78,.78,.62,.62,.84,.84,.99,.99,.78])*t
        patch('alloy',xx,yy,[[z],[z+h]],lum,[[.986],[.014]])
        for side in (-1,1):
            patch('alloy',[[x-a+c,x+a-c]],[[y-b],[y+b]],z+(h if side==1 else 0.),
                  [[.58*t,.64*t]],[[.64],[.42]])

    # The room fills the half drum from x741 to x1021. The two outer cool
    # bays fold forward, leaving the central diffuser another 50 units back.
    yy=np.array([281.,247.,186.,147.,116.,-116.,-147.,-186.,-247.,-281.])
    xx=np.array([1021.,1021.,983.,967.,REAR,REAR,967.,983.,1021.,1021.])
    patch('wall',xx,yy,[[bottom-.25],[top+.25]],.5-yy/564.,[[1.],[0.]])
    # Close the three-unit gap on the two outer jambs along the roof edge.
    for sign in (-1,1):
        patch('return',[1020.9,1024.2],sign*280.,[[bottom],[top]],[.78,.9],[[1.],[0.]])
    angles=np.linspace(-np.pi/2,np.pi/2,61)
    for name,z in [('ceiling',top),('floor',bottom)]:
        rs=np.array([.25,RADIUS])[:,None]
        x=1024.-rs*np.cos(angles)
        y=-rs*np.sin(angles)
        patch(name,x,y,z,.5-y/(2*RADIUS),(x-1024.+RADIUS)/RADIUS)

    # Restrict the supports to the cooler side bays, leaving a continuous
    # plaster ceiling across the entire central planting area.
    for sign in (-1,1):
        box(964.,sign*146.,bottom-1.,7.,6.,top-bottom+2.,.47)
        box(932.,sign*208.,bottom-1.,5.,4.,top-bottom+2.,.53)

    # One opal diffuser and a rolled, 1.4-unit reveal. The lens sits slightly
    # above the narrow lip, still fully visible at low grazing angles.
    x,y,radius=LAMP
    t=np.linspace(0.,2.*np.pi,73)
    r=np.array([.008,.55*radius,radius-1.42,radius-1.22,radius-.94,radius-.39,radius,radius])[:,None]
    h=np.array([.88,.89,.90,.96,1.10,1.10,.76,-.15])[:,None]
    q=np.array([.004,.47,.79,.835,.89,.938,.977,.996])[:,None]
    patch('led',x+r*np.cos(t),y+r*np.sin(t),top-h,q,.5)
    patch('led',x+np.array([-.02,.02]),y+np.array([[-.02],[.02]]),top-.84,.004,.5)

    # A low ceramic dish and a shadowed soil cap, visible only from higher
    # cameras. The lower stems penetrate the soil rather than floating.
    t=np.linspace(0,2*np.pi,57)
    z=np.array([-.4,1.8,2.1,13.,14.4,15.2,15.2,14.95,14.95])
    r=np.array([46.,46.,50.,50.,49.7,49.,44.,43.,.05])[:,None]
    patch('alloy',POT[0]+r*np.cos(t),POT[1]+r*np.sin(t),bottom+z[:,None],
          np.array([.08,.12,.43,.70,.84,.96,.78,.08,.033])[:,None],
          .45+.32*np.sin(t))
    patch('alloy',POT[0]+np.array([-.2,.2]),POT[1]+np.array([[-.2],[.2]]),bottom+14.94,.04,.5)


def backlight(shapes,bottom,top):
    # The rear cove washes the wall, with a much softer falloff than the lens.
    # Only the plant silhouette, diffused by distance, breaks the light pool.
    w,h=1024,512
    mask=Image.new('L',(w,h))
    draw=ImageDraw.Draw(mask)
    for poly in shapes:
        u,z,d=poly.T
        px=(u+.43*d+282.)*w/564.
        py=(top-z+.36*d)*h/(top-bottom)
        draw.polygon([tuple(p) for p in np.stack([px,py],axis=-1)],fill=231)
    soft=np.asarray(mask.filter(ImageFilter.GaussianBlur(radius=15.)),dtype='f')/255.
    shadow=np.asarray(mask.filter(ImageFilter.GaussianBlur(radius=5.1)),dtype='f')/255.
    x,y=uv(w,h)
    u=(x-.5)*564.
    side=np.abs(u)
    foot=gauss((1-y)/.12)
    core=gauss(u/89.)
    light=.75+.11*gauss(u/115.)-.17*foot-.16*gauss(y/.135)
    light+=core*(.165+.235*gauss((y-.22)/.31))
    light+=.097*gauss(u/67.)*gauss(y/.22)
    light-=.19*gauss((side-117.)/18.)+.11*gauss((side-147.)/7.)
    light-=.20*shadow+.32*soft
    panel=color(light,[(.10,[56,80,7]),(.38,[123,147,8]),(.64,[172,201,23]),
                       (.89,[211,229,37]),(1.09,[240,255,54]),(1.46,[255,255,170])])
    bay=sm(147,186,side)
    falloff=.47+.23*gauss((y-.39)/.27)+.13*gauss((side-218.)/41.)-.22*foot
    falloff-=.18*gauss(y/.16)+.09*gauss((side-150.)/25.)
    returns=color(falloff,[(.05,[27,60,8]),(.31,[57,95,21]),(.54,[88,131,45]),
                            (.73,[113,168,104]),(.91,[171,212,159])])
    daylight=gauss((side-227.)/24.)*sm(.74,.58,y)*sm(.13,.21,y)
    returns=mix(returns,(93,186,196),daylight*.75)
    for q in (173.,196.,239.,255.):
        returns*= (1.-.25*gauss((side-q)/1.4)+.083*gauss((side-q-1.6)/1.22))[...,None]
    wall=mix(panel,returns,bay)
    write_model_texture('ma_wall',wall,plus={'$color2':'[1.13 1.18 1.015]'},clamp=True)


def finishes(shapes,bottom,top):
    backlight(shapes,bottom,top)
    a,b=uv(128,128)
    value=a*(1.-.27*gauss(b/.10)-.17*gauss((1.-b)/.12))
    alloy=color(value,[(0.,[27,41,12]),(.20,[47,72,5]),(.38,[78,96,23]),(.70,[147,165,47]),
                       (.86,[182,202,73]),(1.,[229,243,162])])
    write_model_texture('ma_alloy',alloy,clamp=True)
    rear=mix((136,143,153),(220,221,209),.26+.54*sm(.02,.85,a)+.07*b-.22*gauss((b-.97)/.11))
    write_model_texture('ma_rear',rear,clamp=True)
    end=color(a,[(.0,[44,59,39]),(.24,[91,129,82]),(.75,[62,112,106]),(1.,[48,66,34])])
    write_model_texture('ma_return',end*(1.-.36*gauss(b/.15)-.16*gauss((b-1.)/.16))[...,None],clamp=True)
    u,v=uv(1024,512)
    x=1024.-RADIUS*(1.-v)
    y=RADIUS*(1.-2.*u)
    r=np.hypot(x-1024.,y)
    a,b,radius=LAMP
    d=np.hypot(x-a,y-b)
    halo=np.maximum(d-radius,0.)
    ambient=.53-.15*gauss((r-273.)/38.)-.08*gauss((x-1021.)/26.)
    ambient+=.24*gauss((x-1008.)/92.)*gauss(y/115.)
    ambient+=.18*gauss(halo/78.)+.23*gauss(halo/22.)-.16*gauss(halo/1.5)
    roof=color(ambient,[(.0,[32,51,7]),(.38,[99,119,23]),(.68,[149,173,44]),
                        (.93,[214,224,99]),(1.13,[249,248,184])])
    write_model_texture('ma_ceiling',roof,clamp=True)
    d=np.hypot(x-POT[0],y-POT[1])
    floor=.67-.34*gauss((r-277.)/18.)-.44*gauss(np.maximum(0,d-46.)/22.)
    floor-=.21*gauss((x-1020.)/23.)+.12*gauss((np.abs(y)-140.)/14.)
    floor+=.18*gauss((x-799.)/34.)*gauss(y/109.)
    floor=color(floor,[(0.,[36,51,8]),(.68,[154,179,73]),(.94,[216,234,121])])
    write_model_texture('ma_floor',floor,clamp=True)
