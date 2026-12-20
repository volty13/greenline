"""Map-local materials for the stock point_spotlight effect seen in demos."""
from pathlib import Path
import numpy as np
import textiles

ROOT=Path(__file__).resolve().parents[1]
# The stock lamp model may still have its spotlight beam in a recording.
# Keep the draw state enabled for unrelated player and weapon effects.
LAMPS={'materials/sprites/glow_test02.vmt':0.,'materials/sprites/light_glow03.vmt':.5}

def assets():
    previous=textiles.MATROOT
    try:
        textiles.MATROOT=ROOT/'build/passages/inlays/materials'
        result={}
        # The same small halo is used by exterior security lights. Retain
        # a soft point of light there. Avoid a second row of blown-out
        # bulbs above the new fixtures when viewing an old recording.
        xy=(np.arange(128,dtype='f')+.5)/64-1.
        d=xy[None,:]**2+xy[:,None]**2
        falloff=19.*np.exp(-d*7.)+3.*np.exp(-d*3.)
        halo=np.rint(falloff[...,None]*np.array([1.,.96,.89]))
        for key,y in LAMPS.items():
            name='greenline/gp_halo' if y else 'greenline/gp_lens'
            path=textiles.vtf(name,halo if y else np.zeros((8,8,4),'u1'),clamp=True)
            result['materials/'+name+'.vtf']=path.read_bytes()
            result[key]=('"Sprite"\n{\n'
                f'    "$basetexture" "{name}"\n'
                '    "$spriteorientation" "vp_parallel"\n'
                f'    "$spriteorigin" "[0.5 {y}]"\n'
                '}\n').encode('ascii')
        return result
    finally:
        textiles.MATROOT=previous
