"""Fine sunlight on the Process balcony, front gallery and capture pad.

The handrail rods are much smaller than a Source lightmap sample. Project their
direct-sun transmittance in world coordinates into the hard-surface finish.
Ambient, near-field occlusion and tone mapping still use both BSP lightmaps.
"""
from pathlib import Path
import hashlib
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image,ImageDraw,ImageFont
import textiles
from midground.ground import CENTRE

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'build/mid/penumbra'
NORTH=(5760,5763,5768,8396,8397,8398,8399,8400,8401)
SAFETY=(277,286,5596,5597,5601,5602)
SIZES={'gm_deck_e':(1024,2048),'gm_deck_w':(1024,2048),
       'gm_gallery':(4096,512),'gm_pad':(2048,2048)}

def assign(s,keys):
    for i,k in keys.items():
        if k=='mg_stone' and s.c[i,2]==576.:
            assert abs(s.c[i,0])>512. and s.model[i]==0
            keys[i]='gm_deck_e' if s.c[i,0]>0 else 'gm_deck_w'
    for i in NORTH:
        assert keys[i]=='band' and (s.v.norm[i]==[-1.,0.,0.]).all() and s.c[i,0]==1024.
        keys[i]='gm_gallery'
    for i in CENTRE:
        assert keys[i]=='mg_stone' and s.c[i,2]==480.
        keys[i]='gm_pad'
    for i in SAFETY:
        assert s.skins[i]=='hazardstrip001a' and s.c[i,2]==480.
        keys[i]='gm_pad'

def specs():
    return {name:('greenline/'+name,w,h,2.,2.) for name,(w,h) in SIZES.items()}

def axes(s,i,k):
    if k=='gm_gallery':
        a=[[0.,2.,0.,2048.],[0.,0.,-2.,1920.]]
    else:
        start={'gm_pad':-512.,'gm_deck_e':512.,'gm_deck_w':-1024.}[k]
        a=[[2.,0.,0.,-start*2.],[0.,2.,0.,1024.]]
    a=np.asarray(a,'f')
    uv=s.xyz[i]@a[:,:3].T+a[:,3]
    assert (uv>=-.02).all() and (uv<=np.array(SIZES[k])+.02).all(),(i,k,uv)
    return a

def half(src,h=1024):
    a=np.frombuffer(src.read_bytes(),'u1')[-3*1024*h:].reshape(h//2,2,512,2,3)
    return a.mean((1,3),dtype='f')

def paint_boundary(base,u,v):
    """Keep the original 768 by 256 capture boundary exactly in place.

    Apply the lettering and safety paint before shading, so a moving camera
    sees the same continuous container shadow across all seventeen faces.
    """
    ring=np.maximum(np.abs(u)-376.,np.abs(v)-120.)
    border=np.abs(ring)<8.
    phase=np.sin((u[border]-v[border])*np.pi/7.)
    paint=textiles.mix([32,36,37],[234,176,49],textiles.sm(-.17,.17,phase))
    margin=textiles.sm(5.95,6.6,np.abs(ring[border]))
    paint=textiles.mix(paint,[44,47,45],margin)
    paint+=textiles.gauss((np.abs(ring[border])-7.1)/.34)[:,None]*[47,49,46]
    base[border]=paint*.963+base[border]*.037
    # Face each entry as on the original floor. The two labels are below
    # the material's clear coat and pick up the same light as the paving.
    font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',52)
    mask=Image.new('L',(590,88))
    d=ImageDraw.Draw(mask)
    d.text((295,44),'CAPTURE  ZONE',font=font,fill=255,anchor='mm',stroke_width=1)
    ink=mask.crop(mask.getbbox()).resize((212,23),Image.Resampling.LANCZOS)
    for side in (-1,1):
        x=1024+544*side
        patch=base[918:1130,x-11:x+12]
        # A player facing +X sees -Y to the right and +X toward the
        # top of the frame. The floor's world UV axes have opposite parity.
        alpha=np.rot90(np.asarray(ink,'f')[::-1],k=-side)*(.84/255.)
        patch[:]=textiles.mix(patch,[180.,99.,34.],alpha)

def render(tri,cast):
    floor=ROOT/'midground/tf/materials/greenline/mg_stone.vtf'
    wall=ROOT/'midtrim/tf/materials/greenline/gm_spandrel.vtf'
    stamp=hashlib.sha256(tri.tobytes())
    for path in (floor,wall,Path(__file__),ROOT/'mid/daylight.py',ROOT/'occlusion/trace.rs'):
        stamp.update(path.read_bytes())
    stamp=stamp.hexdigest()[:16]
    materials={}
    save=textiles.MATROOT
    try:
        textiles.MATROOT=CACHE/stamp/'materials'
        for k,(w,h) in SIZES.items():
            name='greenline/'+k
            file=textiles.MATROOT/(name+'.vtf')
            if not file.exists():
                print('Fine daylight',k,flush=True)
                # Reduce the active receiver set to the useful part of each
                # image, with room for filtering and lower mip levels.
                x=(np.arange(w,dtype='f')+.5)/2.
                y=(np.arange(h,dtype='f')+.5)/2.
                if k=='gm_gallery':
                    u,v=np.meshgrid(x-1024.,960.-y)
                    base=np.tile(half(wall,2048)[512:],(1,8,1))
                    active=(v>722.)&(v<911.)&(np.abs(u)>170.)&(u>-930.)
                    points=np.stack((np.full(active.sum(),1024.,'f'),u[active],v[active]),axis=1)
                    normal=(-1.,0.,0.)
                    tint=np.array([.628,.713,.799],'f')
                else:
                    base=np.tile(half(floor),(h//512,w//512,1))
                    u,v=np.meshgrid(x,y-512.)
                    if k=='gm_pad':
                        u-=512.
                        paint_boundary(base,u,v)
                        active=(np.abs(v)<154.)|(np.abs(u)<202.)
                        z=480.
                    else:
                        u+=512. if k=='gm_deck_e' else -1024.
                        active=np.abs(v)<313.
                        z=576.
                    normal=(0.,0.,1.)
                    points=np.stack((u[active],v[active],np.full(active.sum(),z,'f')),axis=1)
                    tint=np.array([.44,.554,.714],'f')
                direct=np.ones((h,w),'f')
                normals=np.broadcast_to(np.array(normal,'f'),points.shape)
                direct[active]=cast(tri,points,normals,18,spread=.0075)
                direct=gaussian_filter(direct,.94,mode='nearest')
                # The smoothstep response avoids dark halos in fine, almost
                # fully shaded areas and keeps close rail shadows distinct.
                direct=direct*.72+.28*direct**2*(3.-2.*direct)
                base*=tint+direct[...,None]*(1.-tint)
                textiles.vtf(name,np.rint(base),clamp=True)
            params={'$basetexture':name,'$surfaceprop':'concrete'}
            if k=='gm_gallery':
                params.update({'$surfaceprop':'metal','$envmap':'greenline/gl_atrium',
                               '$envmaptint':'[.00418 .00418 .00361]'})
            textiles.write_vmt(name,'LightmappedGeneric',params)
            for ext in ('.vmt','.vtf'):
                materials['materials/'+name+ext]=file.with_suffix(ext).read_bytes()
    finally:
        textiles.MATROOT=save
    return materials
