"""Test the greenhouse fit and clearances against the original Process F12 BSP."""
from pathlib import Path
import json
import math
import re
import struct
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parent/'kit')]
from chamber import LAMP, POT, REAR, RADIUS, JOINTS
from props import prop_leaves
from room import Atlas
from source_map import VMap
from validation.assets import check_mdl, check_vtf, word


def asset(name):
    for package in ('midatrium','garden','shell'):
        path=HERE.parent/package/'tf'/name
        if path.is_file():
            return path
    raise FileNotFoundError(name)


def verify_drum(atlas):
    v=atlas.v
    hidden=json.loads((HERE/'hide.json').read_text())
    x,y,z=atlas.ct.T
    frame=(abs(x-780)<35)&(abs(y)<155)&(z>875)&(z<1080)
    beams=np.isin(atlas.skins,['ibeam001b','ibeam003b'])
    roof=(x>767.8)&(x<1024)&(abs(y)<256)&(z>1088)&(z<=1104)
    roof&=np.isin(atlas.skins,['metaltrim02','imetal005','imetal006'])
    assert hidden['faces']==np.flatnonzero((frame&beams)|roof).tolist()
    assert np.count_nonzero(roof)==35
    for index in hidden['overlays']:
        origin=struct.unpack_from('<3f',v.lumps[45],index*352+328)
        assert 700<abs(origin[0])<770 and abs(origin[1])<2 and 825<origin[2]<990
    drum=(x>=768)&(x<1024)&(abs(y)<256)&(atlas.skins=='concretewall014a')&(z>865)&(z<1088)
    ids=np.flatnonzero(drum)
    assert len(ids)==32 and hidden['cut']==ids.tolist()
    original=np.vstack([atlas.xyz[i]*atlas.flip[i] for i in ids])
    r=np.linalg.norm(original[:,:2]-[1024,0],axis=1)
    assert r.min()>252. and r.max()<259.
    # No undisclosed cap, wall, or old beam may cut through the planted chamber.
    lo,hi=atlas.low,atlas.high
    room=(lo[:,0]<1023.9)&(hi[:,0]>767)&(lo[:,1]<255.9)&(hi[:,1]>-255.9)
    room&=(lo[:,2]<1191)&(hi[:,2]>977)
    assert not set(np.flatnonzero(room)).difference(hidden['faces']+hidden['cut'])
    src=asset('materials/greenline/gl_wall.vtf').read_bytes()
    cut=asset('materials/greenline/ma_drumcut.vtf').read_bytes()
    assert check_vtf(cut,'drumcut')==(1024,1024,False)
    rgb=np.frombuffer(src,'u1')[-3*1024*1024:].reshape(1024,1024,3)
    rgba=np.frombuffer(cut,'u1')[-4*1024*1024:].reshape(1024,1024,4)
    assert np.array_equal(rgb,rgba[:,:,:3])
    z=np.arange(864.125,1088.,.25)
    rows=np.int32((1216.-z)*4)%1024
    assert np.all(rgba[rows,:,3]==np.uint8(z[:,None]<970)*255)
    print('Original wall alignment, alpha, and roof clearance verified on both teams')


def verify_light(shell):
    # Project the compiled opal diffuser onto the actual half-cylinder from
    # three existing camera positions. At each angle the full circle must be
    # visible through a single pane, with a margin beyond the metal posts.
    x,y,r=LAMP
    assert (x,y)==POT and y==0. and x==(REAR+1024.-RADIUS)*.5
    assert np.allclose(JOINTS,-JOINTS[::-1])
    bound=np.hypot(shell[:,0]-x,shell[:,1]-y)
    lens=shell[(bound<=r+.01)&(shell[:,2]>1189.5)]
    assert len(lens)>100
    assert 1189.85<lens[:,2].min()<1190. and lens[:,2].max()>1191.
    for label,eye in [('mid',(-970.57,376.59)),('atrium',(536.,293.)),
                      ('atriumblue',(476.,-34.))]:
        origin=np.asarray(eye)-[1024.,0.]
        direction=lens[:,:2]-eye
        a=(direction**2).sum(axis=1)
        b=direction@origin
        c=origin@origin-283.**2
        dist=(-b-np.sqrt(b**2-a*c))/a
        hit=origin+dist[:,None]*direction
        angle=np.arctan2(-hit[:,1],-hit[:,0])
        panel=np.searchsorted(JOINTS,angle)
        assert panel.min()==panel.max()
        clearance=np.min(np.abs(angle[:,None]-JOINTS))*283.-2.1
        assert clearance>1.
        if label=='mid':
            assert panel[0]==len(JOINTS)//2
        print(f'{label} downlight clears the nearest mullion by {clearance:.2f} units')


def verify():
    v=VMap()
    verify_drum(Atlas(v))

    manifests=json.loads((HERE/'props.json').read_text())
    assert {e[0] for e in manifests}=={'ma_arcade','ma_panes','ma_canes','ma_canopy'}
    foliage=[]
    shell_leaves={}
    for name,p,angles,lo,hi in manifests:
        base='models/greenline/'+name
        check_mdl(base+'.mdl', lambda k: asset(k).read_bytes(),lambda k: asset(k).is_file())
        assert not (HERE/'tf'/(base+'.phy')).exists()
        raw=asset(base+'.vvd').read_bytes()
        verts=np.frombuffer(raw,'<f4',12*word(raw,16),word(raw,56)).reshape(-1,12)
        assert np.isfinite(verts[:,4:]).all()
        assert angles==[0,-90,0]
        points=verts[:,[5,4,6]]*[1.,-1.,1.]
        assert (points>=lo).all() and (points<=hi).all()
        world=points+p
        for side in (-1,1):
            mirrored=(np.array([lo,hi])+p)*[side,side,1]
            leaves=prop_leaves(v,mirrored.min(axis=0),mirrored.max(axis=0))
            assert leaves and leaves==shell_leaves.setdefault(side,leaves)
        radius=np.linalg.norm(world[:,:2]-[1024,0],axis=1)
        print(f'{name:12s} {len(verts):5d} vertices, radial range {radius.min():.2f} to {radius.max():.2f}')
        if name in ('ma_canes','ma_canopy'):
            assert radius.min()>81. and radius.max()<201.
            assert 991.6<=world[:,2].min() and world[:,2].max()<1187.
            foliage.append(world)
            if name=='ma_canes':
                roots=world[world[:,2]<992.1,:2]
                assert np.max(np.linalg.norm(roots-POT,axis=1))<43.
        if name=='ma_arcade':
            assert world[:,0].max()>=1277. and world[:,2].max()>=1202.
            verify_light(world)
        if name=='ma_panes':
            assert np.allclose(radius,283.,atol=.001)
            assert radius.min()*math.cos(np.diff(JOINTS).max()/12.)>281.
    plants=np.vstack(foliage)
    x,y,z=plants.T
    assert x.min()>741.+95. and x.max()<REAR-95.
    assert z.max()<1189.-23.
    # Project onto the entrance camera's horizontal axis, measured as a
    # fraction of the full glass width. Keep an uninterrupted central grove.
    dx,dy=1994.57,-376.59
    dist=math.hypot(dx,dy)
    lateral=((x-1024.)*dy-y*dx)/dist
    projected=lateral*dist/(dist+((x-1024.)*dx+y*dy)/dist)
    ratio=np.ptp(projected)/566.
    print(f'Bamboo spans {100.*ratio:.1f}% of the glass, at least {x.min()-741.:.1f} units behind the center pane')
    assert .14<ratio<.30 and abs(np.mean(projected))<70.

    for vmt in (HERE/'tf/materials/models/greenline').glob('*.vmt'):
        source=vmt.read_text()
        for key,path in re.findall(r'"\$(basetexture|envmap)"\s+"([^"]+)"',source):
            tex=asset('materials/'+path+'.vtf').read_bytes()
            w,h,cube=check_vtf(tex,path)
            assert cube==(key=='envmap')
            if vmt.stem=='ma_optic' and not cube:
                assert '"$translucent" "1"' in source and word(tex,52)==0
                alpha=np.frombuffer(tex,'u1')[-w*h*4:].reshape(-1,4)[:,3]
                assert 0<alpha.min()<alpha.max()<176
                print(f'Average optical transparency {100.*(1.-alpha.mean()/255.):.1f}%')


if __name__=='__main__':
    verify()
