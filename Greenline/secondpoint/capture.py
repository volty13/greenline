"""Parametric enamel finish for the existing Process capture-base UVs.

One continuous band follows the raised rim. TF2 changes the small inset
lamp with the base skin. The model, collision and ownership logic stay in
the game. The map contains only original material definitions and textures.
"""
from pathlib import Path
import struct
import numpy as np
from PIL import Image
from textiles import sm, mix, gauss
import textiles

# Neutral, RED and BLU use the same material slots on all five prop_dynamics.
LENSES = {
    '': (218, 226, 190),
    '_red': (232, 99, 69),
    '_blue': (74, 161, 224),
}
SURFACE = 'models/props_gameplay/cap_point_base'
PIGMENT = 'models/greenline/sq_capture'
# The holograms, beams and HUD continue to use TF2's normal materials.
OVERRIDES = frozenset('materials/'+SURFACE+suffix+'.vmt' for suffix in LENSES)


def course(d, start, end, fade=.14):
    return sm(start-fade, start+fade, d)*sm(end+fade, end-fade, d)


def enamel(suffix, size=1024):
    uv = (np.arange(size, dtype='f')+.5)/size
    u, v = uv[None,:], uv[:,None]
    # The turned insert and skirt have separate centres, differing by about
    # a texel. Keep the two projections joined inside the same dark gasket.
    inner = np.hypot(u-.500490, v-.518184)/.004738
    outer = np.hypot(u-.499494, v-.517732)/.004738
    r = np.where(inner < 67.9, inner, outer)
    theta = np.arctan2(v-.517732, u-.499494)
    # Broad satin ceramic, then the narrow recess around the screw seats.
    white = (229,233,230)
    p = mix(white, (213,222,221), sm(36.,63.,r))
    p += (3.8*gauss((r-25.3)/2.9) - 6.*gauss((r-61.7)/1.1))[...,None]
    p = mix(p, (183,197,196), course(r,61.9,68.3,.24))
    p += (-43.*gauss((r-67.45)/1.26) + 32.*gauss((r-62.36)/.39))[...,None]
    p = mix(p, (84,104,101), course(r,67.1,69.46))
    p = mix(p, white, sm(69.,69.65,r))

    # A single green return around the proud lip. A thin top highlight
    # and a dark inner edge give the paint some depth without a second stripe.
    green = mix((132,174,11), (160,205,20), sm(69.,76.,r))
    p = mix(p, green, course(r,69.75,79.18,.16))
    p += (13.*gauss((r-78.48)/.54) - 27.*gauss((r-79.37)/.34)
          + 11.*gauss((r-80.67)/.47))[...,None]

    # Eight flush joins terminate on the two rolled edges of the skirt.
    seam = np.abs(np.sin(4*theta))*r/4
    p += (course(r,81.97,99.79,.23) *
          (-33.*gauss(seam/.21)+4.*gauss((seam-.36)/.19)))[...,None]
    p += (-16.*gauss((r-81.68)/.2) - 39.*sm(96.,101.4,r))[...,None]
    p = mix(p, (141,157,157), sm(99.96,100.51,r))

    # Recessed porcelain boss. A frosted lens sits inside a brushed bezel.
    p = mix(p, (176,188,186), sm(24.85,21.8,r))
    p = mix(p, (74,93,91), sm(21.54,20.8,r))
    p = mix(p, (201,213,209), sm(20.1,19.5,r))
    p += (20.*gauss((r-19.23)/.33) - 18.*gauss((r-17.82)/.32))[...,None]
    lens = mix((232,237,226), LENSES[suffix], .73+.27*sm(2.,16.,r))
    lens += (5.*gauss((r-14.68)/.47) - 28.*gauss((r-17.11)/.92))[...,None]
    p = mix(p, lens, sm(17.69,17.13,r))

    # Two narrow UV strips on top hold the lower lips, with a third
    # island for all of the actual small bolt heads.
    side = v < .034
    studs = (u < .055) & (v > .048) & (v < .112)
    p = mix(p, (110,126,126), side)
    # Each small head has its own rolled edge. The mesh reuses that
    # one island for all sixteen heads around the raised centre.
    bolt = np.hypot(u-.0217,v-.0749)
    steel = mix((151,165,164), (103,118,117), sm(.011,.0157,bolt))
    steel += (16.*gauss((bolt-.011)/.0019))[...,None]
    p = mix(p, steel, studs)
    on_face = ~(side | studs)
    # Bring the high sun and cold ambient probes into the same usable
    # range while retaining changes across the real mesh normals.
    lens_area = on_face * sm(17.7,17.12,r)
    p *= (1.064-.064*lens_area)[...,None]
    a = .806+.1*lens_area
    rgba = np.dstack((p, a*255))
    return np.clip(np.rint(rgba),0,255).astype('u1')


LIGHT = 'models/greenline/sq_capture_light'


def lighting(size=512):
    """Sun on both second points, mid canopy and the two mirrored skylights.

    Project the same seams as gm_pad and gl_deck up onto the rounded paint.
    The lens is a light source in every room. Its colour is never shadowed.
    """
    from sun import roof
    uv=(np.arange(size,dtype='f')+.5)/size
    u,v=uv[None,:],uv[:,None]
    r=np.hypot(u-.5,v-.518)/.004738
    x=np.where(r<67.9, v*211.334-109.605, v*210.907-109.288)
    y=np.where(r<67.9, u*211.334-105.83, u*210.907-105.406)
    z=np.interp(r,[0,20,25,46,62,68,78.5,81,101],[6.2,6,7,6.8,5,2.7,5.8,7.5,1.42])
    # The lower skirt is unrolled in two halves at the top of the sheet.
    edge=v<.034
    angle=np.pi*((u-.00265)/.991+np.where(v<.017,1.,0.))
    x=np.where(edge,101.35*np.cos(angle)-.095,x)
    y=np.where(edge,101.35*np.sin(angle)-.059,y)
    z=np.where(edge,.8,z)
    studs=(u<.055)&(v>.048)&(v<.112)
    lamp=sm(18.5,17.,r)

    # In Source's modulate mode 128 is a pass-through detail channel.
    yield np.rint(mix((145,137,132),(128,128,128),lamp)).astype('u1')
    lit=sm(82.42,76.4,x-1.+.45*z)*sm(-34.,-41.,y-.62*z)
    mid=mix((29,42,65),(131,128,124),lit)
    # Screw heads share UVs. Keep their finish in shade so they cannot
    # sparkle through the shadow cast by the container.
    mid[studs]=(32,45,65)
    yield np.rint(mix(mid,(128,128,128),lamp)).astype('u1')
    # The BLU prop samples a darker ambient probe under the same skylight.
    for sign,shade,sun in ((1,(84,87,100),(135,129,130)),
                           (-1,(114,115,126),(188,177,170))):
        lit=roof(3540.+sign*x,1280.+sign*y,576.+z)
        last=mix(shade,sun,lit)
        last[studs]=np.asarray(sun)*.83
        yield np.rint(mix(last,(128,128,128),lamp)).astype('u1')


def write_lighting():
    # One shared, non-animated detail sheet. Each location selects a frame,
    # regardless of whether the neutral, RED or BLU base skin is visible.
    frames=[Image.fromarray(p) for p in lighting()]
    path=textiles.vtf(LIGHT,frames[0],clamp=True)
    header=bytearray(path.read_bytes()[:80])
    struct.pack_into('<H',header,24,len(frames))
    levels=[]
    for i in range(header[56]):
        levels.append(b''.join(im.tobytes() for im in frames))
        if frames[0].width==1:break
        n=frames[0].width//2
        frames=[im.resize((n,n),Image.Resampling.BOX) for im in frames]
    path.write_bytes(bytes(header)+b''.join(reversed(levels)))


def material(name):
    # The dynamic bases face +X on both teams. The first component of their
    # origin separates the five locations at -3540, -1664, -1, 1664, 3540.
    # Default to the unshadowed finish when material proxies are disabled.
    switches=[('westend','blulast','yard','first'),
              ('west','first','center','next'),
              ('east','next','yard','third'),
              ('eastend','third','redlast','detailframe')]
    condition=''.join(f'''
        "LessOrEqual"
        {{
            "srcVar1" "$entityorigin"
            "srcVar2" "${limit}"
            "lessEqualVar" "${low}"
            "greaterVar" "${high}"
            "resultVar" "${result}"
        }}''' for limit,low,high,result in switches)
    return f'''"VertexLitGeneric"
{{
    "$basetexture" "{name}"
    "$model" "1"
    "$surfaceprop" "metal"
    "$selfillum" "1"
    "$detail" "{LIGHT}"
    "$detailscale" "1"
    "$detailblendmode" "0"
    "$detailblendfactor" "1"
    "$detailframe" "0"
    "$entityorigin" "[1664 0 0]"
    "$westend" "-2500"
    "$west" "-1000"
    "$east" "1000"
    "$eastend" "2500"
    "$yard" "0"
    "$center" "1"
    "$redlast" "2"
    "$blulast" "3"
    "$first" "0"
    "$next" "0"
    "$third" "0"
    "Proxies"
    {{
        "EntityOrigin" {{}}{condition}
    }}
}}
'''


def emit(materials):
    old=textiles.MATROOT
    try:
        textiles.MATROOT=Path(materials)
        write_lighting()
        for suffix in LENSES:
            name=PIGMENT+suffix
            textiles.vtf(name,enamel(suffix),clamp=True)
            vmt=textiles.MATROOT/(SURFACE+suffix+'.vmt')
            vmt.parent.mkdir(parents=True,exist_ok=True)
            vmt.write_text(material(name),encoding='ascii')
    finally:
        textiles.MATROOT=old
