"""Repaint Process F12's six active corridor arrows on their original faces.

Generate the three pairs of materials once with kit/python-portable/python.exe
-B passmarks/wayfind.py. In the assembler, call apply(base, layer, tx) after
retiring decorative overlays and before serialising the texture lumps.
"""
from dataclasses import dataclass
import os
from pathlib import Path
import struct
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SIZE=(512,128)
RECORD=352


@dataclass(frozen=True)
class Route:
    key: str
    label: str
    arrows: str
    center: tuple
    span: tuple
    red: tuple
    blue: tuple


# The upper IT route branches around the divider. Both routes lead to mid.
# The right-hand turn by the console leads to last via the lower lobby door.
ROUTES=(
    Route('pw_choke','MID','<',(608,1486,704),(100,32),
          (2,'arrow_lt_red',7780),(162,'arrow_lt_blue',9157)),
    Route('pw_divider','MID','<>',(1536,1120,780),(120,32),
          (108,'sign090',506),(107,'sign090',1528)),
    # Center above the console opening with a 16-unit margin below the
    # court glazing. Its old centre put the top 10 units behind the sill.
    Route('pw_lobby','LAST','>',(2624,800,738),(128,36),
          (130,'sign073',7335),(85,'sign074',9509)),
)


def ids():
    return {entry[0] for route in ROUTES for entry in (route.red,route.blue)}


def axes(layer,off):
    """Return world-space vectors toward increasing U and V."""
    u0,u1,v0,v1=struct.unpack_from('<4f',layer,off+264)
    normal=np.array(struct.unpack_from('<3f',layer,off+340))
    bx,by,bz,flip=[struct.unpack_from('<f',layer,off+288+12*i)[0] for i in range(4)]
    x=np.array([bx,by,bz])
    y=np.cross(normal,x)*(-1 if flip else 1)
    return x*(u1-u0),y*(v1-v0),normal


def apply(base,layer,tx):
    """Patch overlay materials and align the paired placards, in place.

    The face lists, draw order, world normals and texture bases all come
    from the existing overlays. BLU has different UV ranges on two signs.
    """
    src=base.lumps[45]
    assert len(layer)==len(src) and not len(layer)%RECORD
    offsets={struct.unpack_from('<i',src,i)[0]:i for i in range(0,len(src),RECORD)}
    for route in ROUTES:
        tx.meta[route.key]=('greenline/'+route.key,*SIZE,1.,1.)
        for side,(oid,material,receiver) in ((1,route.red),(-1,route.blue)):
            off=offsets[oid]
            _,old,n=struct.unpack_from('<ihH',src,off)
            targets=struct.unpack_from(f'<{n&0x3fff}i',src,off+8)
            assert base.names[base.tid[old]]=='signs/'+material and receiver in targets,oid
            u,v,normal=axes(src,off)
            assert np.allclose(v,[0,0,-1]) and np.allclose(u,np.cross([0,0,1],normal)),oid
            raw=base.lumps[6][old*72:old*72+68]+struct.pack('<i',tx.entry(route.key))
            # Restore count and render order from the base if the parent
            # pass retired all stock overlays touching this wall.
            struct.pack_into('<hH',layer,off+4,tx.put(raw),n)
            center=np.array(route.center)*[side,side,1]
            struct.pack_into('<3f',layer,off+328,*center)
            w,h=route.span
            for j,(sx,sy) in enumerate(((-1,-1),(-1,1),(1,1),(1,-1))):
                struct.pack_into('<2f',layer,off+280+12*j,sx*w*.5,sy*h*.5)
    return layer


def plate(route):
    """Rasterise the lettering and arrows in physical units before resampling."""
    from PIL import Image,ImageDraw,ImageFilter,ImageFont
    scale=12
    w,h=(k*scale for k in route.span)
    charcoal=(42,54,55,255)
    rim=int(.68*scale)
    x0,y0,x1,y1=2*scale,int(1.5*scale),w-2*scale,h-int(2.5*scale)
    r=int(1.1*scale)
    img=Image.new('RGBA',(w,h),(0,0,0,0))
    dr=ImageDraw.Draw(img)
    dr.rounded_rectangle((x0,y0+scale,x1,y1+scale),r,(24,37,42,110))
    img=img.filter(ImageFilter.GaussianBlur(radius=scale*.63))
    dr=ImageDraw.Draw(img)
    dr.rounded_rectangle((x0,y0,x1,y1),r,(91,104,104,255))
    dr.rounded_rectangle((x0+2,y0+2,x1-2,y1-2),r,(191,201,195,255))
    x0,y0,x1,y1=x0+rim,y0+rim,x1-rim,y1-rim
    side=y1-y0
    left=x0+(side if '<' in route.arrows else 0)
    right=x1-(side if '>' in route.arrows else 0)
    for y in range(y0,y1+1):
        t=(y-y0)/side
        shade=round(8*t)
        dr.line((x0,y,x1,y),(182-shade,220-shade,16,255))
        dr.line((left,y,right,y),(249-shade,250-shade,245-shade,255))
    cy=(y0+y1)/2
    # A consistent optical shaft width and open chevron at every junction.
    shape=[(-.337,0),(-.052,-.288),(.048,-.188),(-.07,-.069),
           (.302,-.069),(.302,.069),(-.07,.069),(.048,.188),(-.052,.288)]
    for symbol in route.arrows:
        cx,sign=(x0+side*.5,1) if symbol=='<' else (x1-side*.5,-1)
        dr.polygon([(cx+sign*x*side,cy+y*side) for x,y in shape],charcoal)
    family=Path(os.environ.get('WINDIR',r'C:\Windows'))/'Fonts/segoeuib.ttf'
    font=ImageFont.truetype(str(family),round(side*.786))
    gap=side*.073
    bounds=[font.getbbox(c) for c in route.label]
    advances=[font.getlength(c)+gap for c in route.label]
    total=sum(advances[:-1])+bounds[-1][2]-bounds[0][0]
    assert total < right-left-side*.48
    x=(left+right-total)/2-bounds[0][0]
    y=cy-(min(b[1] for b in bounds)+max(b[3] for b in bounds))*.5
    for c,step in zip(route.label,advances):
        dr.text((x,y),c,charcoal,font=font)
        x+=step
    return img.resize(SIZE,Image.Resampling.LANCZOS)


def build():
    sys.path.insert(0,str(ROOT/'kit'))
    import textiles
    old=textiles.MATROOT
    textiles.MATROOT=HERE/'tf/materials'
    try:
        for route in ROUTES:
            path='greenline/'+route.key
            textiles.vtf(path,plate(route),clamp=True)
            textiles.write_vmt(path,'LightmappedGeneric',
                               {'$basetexture':path,'$decal':1,'$translucent':1,
                                '$vertexcolor':1,'$vertexalpha':1})
    finally:
        textiles.MATROOT=old


if __name__=='__main__':
    build()
