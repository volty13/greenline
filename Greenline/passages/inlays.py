"""Artwork tied to existing Process architecture. No decals on open space."""
from pathlib import Path
import numpy as np
import textiles
from passages import bamboo,joinery,screens

ROOT=Path(__file__).resolve().parents[1]
# Width and height in texels, then the two nominal texel densities.
SPECS={
    'telemetry':(2048,1024,1,1),
    'hatch':(512,1024,1,1),
    'emblem':(1024,1024,1,1),
    'wash':(1024,2048,4,4),
    'return':(1024,2048,4,4),
    'wing':(1024,2048,4,4),
    'loft':(1024,2048,4,4),
    'landing':(1024,2048,4,4),
    'stair':(1024,2048,4,4),
    'forward':(1024,2048,4,4),
    'store':(1024,2048,4,4),
}
RIBBONS={'wash':(668,724),'return':(604,672),'wing':(776,840),'loft':(772,836),
         'landing':(772,828),'forward':(712,776),'store':(616,676)}

# One uncut wall beside the stairs spans the lobby and the upper landing.
# Both courses must remain in their own world coordinates on this surface.
COURSES={k:(v,) for k,v in RIBBONS.items()}
COURSES['stair']=(RIBBONS['return'],RIBBONS['landing'])

def coastlines():
    # Deliberately abbreviated, original coastlines. Each continent can
    # be recognized across the hall without a wall of fine labels.
    return (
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


def telemetry():
    # The original IT display is 208 by 102 on both sides.
    return bamboo.it_glass()


def paint(base,name):
    """Keep Last's recessed panel joints in the paint at each elevation."""
    if name=='stair':
        out=paint(base,'return')
        upper=paint(base,'landing')
        split=(1024-704)*4
        assert np.array_equal(out[split-3:split+3],upper[split-3:split+3])
        out[:split]=upper[:split]
        return out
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
    # Use the painted ceramic itself, including the scale and phase of
    # the vertical grooves and the bevel through the middle of the band.
    # Crop equally on either side of Last's z=638 centre. Stretching this
    # strip would change the width of the hairline on the shorter walls.
    ref=base.zip.read('materials/greenline/gl_band.vtf')
    band=np.frombuffer(ref,'u1')[-2048*1024*3:].reshape(2048,1024,3)
    start=(1024-638)*4-(b-a)//2
    assert 1408<=start and start+b-a<=1680
    surface[a:b]=band[start:start+b-a]
    return surface

def workstation_atlas():
    """Only the older observation desks share this existing atlas and UV layout."""
    saved=textiles.MATROOT
    try:
        textiles.MATROOT=ROOT/'build/passages/inlays/materials'
        textiles.write_model_texture('sp_telemetry',bamboo.observation(),clamp=True,plus=screens.GAIN)
        return {key:(textiles.MATROOT.parent/key).read_bytes()
                for key in (screens.ATLAS,screens.ATLAS_VMT)}
    finally:
        textiles.MATROOT=saved


def assets(s,base):
    saved=textiles.MATROOT
    out={}
    try:
        textiles.MATROOT=ROOT/'build/passages/inlays/materials'
        for key,(w,h,_,_) in SPECS.items():
            name='greenline/gp_'+key
            if key=='telemetry':data=telemetry()
            elif key=='hatch':data=joinery.hatch()
            elif key=='emblem':data=joinery.it_panel()
            else:data=paint(base,key)
            assert data.shape==(h,w,3)
            single=key not in COURSES
            fn=textiles.vtf(name,np.rint(data),clamp=single)
            if single:
                shader='UnlitGeneric' if key=='telemetry' else 'LightmappedGeneric'
                settings={'$basetexture':name,'$surfaceprop':'metal'}
                if key=='telemetry':settings['$color2']=bamboo.WALL_POWER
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
