"""Artwork tied to existing Process architecture. No decals on open space."""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw
import textiles
from passages import joinery

ROOT=Path(__file__).resolve().parents[1]
# Width and height in texels, then the two nominal texel densities.
SPECS={
    'telemetry':(2048,1024,1,1),
    'gate':(1024,1024,1,1),
    'hatch':(512,1024,1,1),
    'emblem':(1024,1024,1,1),
    'wash':(1024,2048,4,4),
    'return':(1024,2048,4,4),
    'wing':(1024,2048,4,4),
    'loft':(1024,2048,4,4),
    'landing':(1024,2048,4,4),
    'forward':(1024,2048,4,4),
    'store':(1024,2048,4,4),
}
RIBBONS={'wash':(668,724),'return':(604,672),'wing':(776,840),'loft':(772,836),
         'landing':(772,828),'forward':(712,776),'store':(616,676)}

def telemetry():
    """Abstract backlit transmission plot for the original 208 by 102 screen.

    All curves are constructed in equal-scale panel coordinates. Compensate
    for the final power-of-two VTF at the last step. No lettering or logos.
    """
    w,h=2080,1020
    im=Image.new('RGB',(w,h),(215,233,219))
    pen=ImageDraw.Draw(im,'RGBA')
    def ring(x,y,r):
        return (round(x-r),round(y-r),round(x+r),round(y+r))
    for x in range(10,w,52):
        pen.line((x,0,x,h),fill=(59,111,100,31),width=2)
    for y in range(16,h,52):
        pen.line((0,y,w,y),fill=(59,111,100,31),width=2)
    for x in range(10,w,156):
        for y in range(16,h,156):
            pen.line((x-5,y,x+5,y),fill=(76,121,99,77),width=2)
            pen.line((x,y-5,x,y+5),fill=(76,121,99,77),width=2)
    # Deliberately abbreviated, original coastlines. Each continent can
    # be recognized across the hall without a wall of fine labels.
    coasts=(
        [(-169,68),(-153,71),(-138,69),(-118,70),(-113,67),(-97,69),(-85,65),
         (-95,56),(-79,52),(-76,62),(-62,56),(-57,50),(-72,47),(-65,45),(-74,41),
         (-81,32),(-80,25),(-86,30),(-95,29),(-97,23),(-92,18),(-87,22),(-89,16),
         (-82,14),(-83,10),(-78,9),(-78,6),(-85,9),(-92,15),(-103,18),(-107,24),
         (-111,27),(-115,33),(-111,24),(-117,30),(-124,41),(-124,49),(-130,54),
         (-134,59),(-144,60),(-151,57),(-162,56),(-157,61),(-166,64)],
        [(-81,6),(-75,10),(-71,12),(-63,10),(-59,7),(-53,4),(-51,0),
         (-46,-2),(-42,-3),(-35,-6),(-38,-13),(-40,-20),(-47,-25),(-51,-31),
         (-58,-36),(-63,-40),(-66,-46),(-66,-50),(-70,-54),(-74,-52),(-73,-40),
         (-71,-32),(-71,-20),(-77,-13),(-82,-5),(-79,0)],
        [(-18,16),(-12,23),(-8,28),(-6,35),(3,37),(10,36),(11,32),(18,30),
         (23,33),(32,31),(36,23),(44,12),(51,11),(49,5),(42,-2),(39,-7),
         (40,-13),(34,-19),(35,-25),(26,-34),(18,-34),(13,-24),(12,-15),
         (14,-10),(10,-3),(8,4),(1,5),(-4,6),(-10,5),(-15,10)],
        [(-10,36),(-10,44),(-2,44),(-5,48),(1,49),(6,53),(10,54),(13,56),
         (8,60),(5,59),(12,65),(20,69),(29,70),(33,66),(25,62),(24,59),
         (31,60),(41,66),(58,69),(64,66),(75,72),(94,76),(101,73),(106,69),
         (119,72),(132,69),(142,72),(157,69),(173,67),(167,61),(153,59),
         (141,54),(133,43),(129,43),(129,35),(125,37),(120,30),(119,24),
         (110,20),(106,17),(108,11),(104,9),(100,14),(101,4),(96,9),
         (96,18),(90,22),(86,20),(81,16),(78,8),(75,12),(72,20),(67,24),(59,25),
         (57,21),(49,26),(55,18),(48,14),(43,12),(40,18),(37,26),(33,29),(35,35),
         (27,37),(22,40),(24,36),(19,40),(16,44),(12,45),(17,39),(14,38),
         (8,43),(3,43),(-1,37)],
        [(113,-22),(118,-17),(127,-15),(133,-11),(137,-16),(142,-11),(147,-19),
         (154,-28),(151,-33),(145,-37),(138,-35),(130,-31),(116,-35)],
        [(-73,79),(-58,83),(-28,83),(-20,75),(-24,70),(-39,64),(-44,60),(-51,64),(-57,72)],
        [(-10,50),(-6,55),(-5,58),(-2,57),(2,51)],[(44,-17),(49,-13),(49,-19),(44,-26)],
        [(130,32),(135,34),(141,40),(143,44),(145,42),(141,36),(135,33)],
        [(95,5),(99,2),(105,-5),(101,-4)],[(109,1),(114,7),(119,1),(114,-5),(110,-3)])
    def world(lon,lat):
        return (round(1070+lon*6.28),round(602-lat*6.28))
    mask=Image.new('L',im.size)
    land=ImageDraw.Draw(mask)
    for points in coasts:
        land.polygon([world(*a) for a in points],fill=255)
    im.paste((147,184,167),(0,0,w,h),mask)
    pen=ImageDraw.Draw(im,'RGBA')
    for y in range(35,h,14):
        for x in range(35,w,14):
            if mask.getpixel((x,y)):pen.ellipse(ring(x,y,2),fill=(240,255,242,99))
    nodes=[world(*q) for q in [(-116,34),(-76,39),(-45,-20),(-3,50),(20,45),
                                (32,0),(78,22),(105,30),(142,39),(145,-32)]]
    for j,r,phase in ((1,352,215),(4,174,148),(7,259,34),(9,88,212)):
        x,y=nodes[j]
        pen.ellipse(ring(x,y,r),fill=(196,231,51,95),outline=(115,163,32,175),width=4)
        pen.ellipse(ring(x,y,r*.7),outline=(250,255,219,179),width=3)
        pen.arc(ring(x,y,r+20),phase,phase+112,fill=(73,127,116,140),width=6)
        for k in range(0,360,5):
            a=math.radians(k)
            pen.line([(x+t*math.cos(a),y+t*math.sin(a))
                      for t in (r+8,r+(24 if k%30==0 else 15))],(81,123,105,152),width=2)
    t=np.linspace(0,1,160)[:,None]
    for j,k,offset in ((0,1,64),(1,3,155),(1,2,-69),(3,4,50),(2,5,-178),
                       (4,5,0),(4,6,96),(5,6,103),(6,7,53),(7,8,69),(7,9,38)):
        points=(1.-t)*nodes[j]+t*nodes[k]-4*t*(1-t)*[0,offset]
        pen.line([tuple(p) for p in points],fill=(45,103,90,201),width=5)
    for j,(x,y) in enumerate(nodes):
        pen.ellipse(ring(x,y,20),fill=(250,255,235),outline=(54,105,89),width=4)
        pen.ellipse(ring(x,y,10),(232,151,40) if j%3==0 else (72,130,38))
    # Analog reference scale in the lower unused part of the panel.
    for j in range(42):
        x=77+9*j
        pen.line((x,921,x,921-(29 if j%5==0 else 14)),(79,122,107),width=3)
    pen.polygon([(220,933),(247,933),(234,947)],fill=(232,161,46))
    pen.line((77,932,453,932),(65,105,99),width=2)
    for y in (70,87,104):
        pen.line((78,y,204,y),(91,135,118,184),width=7)
        pen.line((213,y,263,y),(124,175,25,196),width=7)
    for x in range(w-141,w-58,27):pen.ellipse(ring(x,75,8),(85,140,130))
    y=np.arange(h)[:,None]
    x=np.arange(w)[None,:]
    outer=np.minimum(np.minimum(x,w-x-1),np.minimum(y,h-y-1))
    gain=1.-.12*np.exp(-outer/28.)+.067*np.exp(-((x+.41*y-1780)/127.)**2)
    pixels=np.clip(np.asarray(im)*gain[...,None],0,255)
    pixels[outer<12]=(115,143,134)
    pixels[outer<6]=(175,194,183)
    return np.asarray(Image.fromarray(pixels.astype('u1')).resize((2048,1024),Image.Resampling.LANCZOS))

def gate():
    """One white rolling shutter between two brushed tracks. No printed signs."""
    x,z=(np.arange(1024)+.5)/1024*176.,(np.arange(1024)+.5)/1024*144.
    x=x[None,:];z=z[:,None]
    seam=((z+6.)%12.)-6.
    base=1.-.29*np.exp(-(seam/.42)**2)+.087*np.exp(-((seam-.8)/.47)**2)
    base*=1.-.065*(seam/6.)**2
    border=np.minimum(x,176.-x)
    frame=1.-.15*np.exp(-np.maximum(0.,border-6)/5.)
    rgb=(base*frame)[...,None]*[214,219,214]
    # The handles sit below the player sightline, clear of the main panel.
    for center in (13.,163.):
        d=np.maximum(abs(x-center)-1.9,abs(z-112.)-10.)
        rgb[d<1.0]=[236,240,234]
        rgb[d<.4]=[82,99,97]
        rgb[d<-.3]=[157,204,11]
    rgb=np.where((border<5.4)[...,None],np.array([173,184,180]),rgb)
    rgb=np.where(((border>4.5)&(border<5.4))[...,None],np.array([93,109,112]),rgb)
    rgb=np.where((z>140.)[...,None],np.array([106,119,119]),rgb)
    return rgb+np.random.default_rng(712).normal(0,.66,rgb.shape[:2])[...,None]

def paint(base,name):
    """Change ribbon elevations independently of the continuous 128-unit grid."""
    tex=base.zip.read('materials/greenline/gl_wall.vtf')
    surface=np.tile(np.frombuffer(tex,'u1')[-1024*1024*3:].reshape(1024,1024,3),(2,1,1))
    lo,hi=RIBBONS[name]
    # Do not leave a second scored edge running just underneath the
    # painted edge. Resurface the full bevel, including the highlights,
    # interpolating column by column to retain the vertical panel lines.
    for z in range(512,1025,128):
        if lo-42<=z<=hi+42:
            row=(1024-z)*4
            indices=np.arange(row-12,row+13)%len(surface)
            ends=surface[indices[[0,-1]]].astype(float)
            surface[indices]=np.rint(np.linspace(*ends,len(indices)))
    a,b=(1024-hi)*4,(1024-lo)*4
    t=np.linspace(0,1,b-a)
    line=np.tile(np.array([161.,209.,8.]),(b-a,1))
    line+=np.exp(-t[:,None]*8)*[9.,7.,6.]
    line-=np.exp(-(1.-t[:,None])*14)*[5.,4.,2.]
    # Color is constant along each row, including across world subdivisions.
    surface[a:b]=np.rint(line[:,None,:])
    return surface

def assets(s,base):
    saved=textiles.MATROOT
    out={}
    try:
        textiles.MATROOT=ROOT/'build/passages/inlays/materials'
        for key,(w,h,_,_) in SPECS.items():
            name='greenline/gp_'+key
            if key=='telemetry':data=telemetry()
            elif key=='gate':data=gate()
            elif key=='hatch':data=joinery.hatch()
            elif key=='emblem':data=joinery.emblem()
            else:data=paint(base,key)
            assert data.shape==(h,w,3)
            single=key not in RIBBONS
            fn=textiles.vtf(name,np.rint(data),clamp=single)
            if single:
                shader='UnlitGeneric' if key=='telemetry' else 'LightmappedGeneric'
                settings={'$basetexture':name,'$surfaceprop':'metal'}
                if key=='telemetry':settings['$color2']='[1.46 1.46 1.45]'
                textiles.write_vmt(name,shader,settings)
                vmt=fn.with_suffix('.vmt').read_bytes()
            else:
                vmt=base.zip.read('materials/greenline/gl_wall.vmt').replace(
                    b'greenline/gl_wall',name.encode('ascii'))
            out['materials/'+name+'.vmt']=vmt
            out['materials/'+name+'.vtf']=fn.read_bytes()
    finally:
        textiles.MATROOT=saved
    return out
