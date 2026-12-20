"""Check both halves of the lamp installation against the untouched offline BSP."""
import json
import os
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parent/'kit')]
from layout import STOCK, basis, design, emissions, retired
from passages.finish import LIGHTS, PACKS, fixtures, manifest, survey, material, select
from spawnlight.build import SITES, layout as supply_layout, retire as supply_retire
from occlusion.fittings import model, place
from props import PROP, prop_leaves
from room import Atlas
from source_map import VMap
from validation.assets import check_mdl, check_vtf, word, world_box


def load(key):
    return json.loads((HERE/(key+'.json')).read_text())


def compiled(stem):
    folder = HERE/'tf'
    base = 'models/greenline/'+stem
    check_mdl(base+'.mdl',lambda k:(folder/k).read_bytes(),lambda k:(folder/k).is_file())
    assert not (folder/(base+'.phy')).exists()
    data = (folder/(base+'.vvd')).read_bytes()
    verts = np.frombuffer(data,'<f4',12*word(data,16),word(data,56)).reshape(-1,12)
    assert np.isfinite(verts[:,4:]).all()
    # Undo the Source compiler's 90-degree turn.
    return verts[:,[5,4,6]]*[1.,-1.,1.]


def check_ceiling(s,routes,origin,rot,size):
    # Test the whole mount footprint at a fine pitch. Include an installation
    # allowance at the edge, including the full bounding corners of each lens.
    a,b = size
    u,w = np.meshgrid(np.linspace(-a,a,51),np.linspace(-b,b,21))
    probe = np.column_stack((u.ravel(),w.ravel()))
    covered = np.zeros(len(probe),bool)
    # Reserve eight units below the light. Check this box against every nearby
    # brush polygon, even on an angled return or a different floor.
    center = origin-rot[:,2]*4.
    half = abs(rot) @ [a,b,4.1]
    near = ((s.lo<=center+half)&(s.hi>=center-half)).all(axis=1)
    for i in np.flatnonzero(near):
        if s.skins[i].startswith('tools') or s.skins[i]=='no_entry':
            continue
        if i in routes and material(s,i,routes[i])=='hidden':
            continue
        poly = (s.xyz[i]-origin)@rot
        # The BLU pump bay sits 0.067 units above its RED counterpart.
        # There must still be at least .32 of the .40 rim embedded.
        tolerance = .08 if i==9976 else .025
        if np.max(abs(poly[:,2]))<tolerance and np.dot(s.v.norm[i],rot[:,2])<-.9999:
            assert i in routes or i in (10171,6910,9976),(i,origin)
            edges = np.roll(poly,-1,axis=0)-poly
            turns = (edges[:,0]*(probe[:,1:2]-poly[:,1])-
                     edges[:,1]*(probe[:,:1]-poly[:,0]))
            covered |= (turns>=-.01).all(axis=1)|(turns<=.01).all(axis=1)
        else:
            assert ((poly.min(0)>[a,b,-.025]).any() or
                    (poly.max(0)<[-a,-b,-8]).any()), ('obstruction',i,origin)
    assert covered.all(),('ceiling gap',origin,probe[~covered][0])


def neighbors(v):
    """Use adjacent passage packages' final bounds if they are available."""
    *_,raw = v.parse_props()
    props = list(PROP.iter_unpack(raw))
    lamps = set(fixtures('replacements'))
    boxes,meshes = [],[]
    # Roof assemblies include their surrounding ceiling in the model bounds.
    # Their actual openings are tested by passcanopy and spawnroof.
    for package in PACKS:
        if package in (*LIGHTS,'passcanopy','spawnroof'):
            continue
        directory = HERE.parent/package
        path = directory/'replacements.json'
        if path.exists():
            repl = json.loads(path.read_text())
            assert not lamps.intersection(repl)
            for i,stem in repl.items():
                if stem=='hide':
                    continue
                q = Path('tf/models/greenline')/(stem+'.mdl')
                path = next((p/q for p in (directory,*HERE.parent.iterdir()) if (p/q).is_file()),None)
                if path is not None:
                    bounds = np.array(struct.unpack_from('<6f',path.read_bytes(),104)).reshape(2,3)
                    boxes.append(world_box(bounds,props[int(i)]))
                    meshes.append((stem,props[int(i)][:3],props[int(i)][3:6],1))
        for filename,signs in [('props.json',(1,-1)),('unique.json',(1,))]:
            path = directory/filename
            if path.exists():
                for stem,p,angles,lo,hi in json.loads(path.read_text()):
                    for side in signs:
                        pair = (np.array([lo,hi])+p)*[side,side,1]
                        boxes.append((pair.min(0),pair.max(0)))
                        meshes.append((stem,p,angles,side))
    return np.array(boxes).reshape(-1,2,3),meshes


def clearance(world,boxes,meshes):
    # A bent supply pipe can surround a lamp without touching it. Keep
    # a quarter unit clear all around the fitting, even on the elbows.
    lo,hi = world.min(0)-.25,world.max(0)+.25
    near = ((boxes[:,0]<=hi)&(boxes[:,1]>=lo)).all(axis=1)
    for i in np.flatnonzero(near):
        stem,p,angles,side = meshes[i]
        name = Path('tf/models/greenline')/(stem+'.mdl')
        path = next(HERE.parent/pkg/name for pkg in PACKS if (HERE.parent/pkg/name).is_file())
        tri = place(model(path),p,angles)*[side,side,1]
        overlap = ((tri.min(1)<=hi)&(tri.max(1)>=lo)).all(axis=1)
        assert not overlap.any(),('prop overlap',stem,p,lo,hi)


def verify():
    v = VMap(STOCK)
    s = Atlas(v)
    routes = survey(s)
    repl,spots,glows = retired(v)
    assert repl=={int(k):a for k,a in load('replacements').items()}
    assert spots==load('spot') and glows==load('glow')
    for indices,kind in [(spots,'point_spotlight'),(glows,'env_lightglow')]:
        assert len(indices)==len(set(indices))
        assert all(v.ents[i]['classname']==kind for i in indices)
    supply = supply_retire(s)
    supply.update(supply_layout(s,supply['hide']))
    for key,expected in supply.items():
        if key=='replacements':expected={str(k):v for k,v in expected.items()}
        assert manifest('spawnlight',key)==expected,key
    strips = {i for i in routes if s.skins[i]=='blue003'}
    extra = {i for i in strips if routes[i] in ('home','forward','supply')}
    assert len(strips-extra)==28 and len(extra)==16 and extra==set(supply['hide'])
    keys = select(s,routes)
    assert all(keys[i]=='hidden' for i in strips)
    assert len(set(fixtures('replacements')))==180
    assert len(set(fixtures('spot')))==108 and len(set(fixtures('glow')))==10
    print(f'180 non-solid lamps and {len(strips)} old light strips covered')
    print('108 point_spotlights and 10 glows uniquely matched')
    emit = emissions()
    assert load('emit')==emit
    for path in (HERE/'tf/materials/models/greenline').glob('pl_*.vtf'):
        check_vtf(path.read_bytes(),path.name)
    meshes = {stem:compiled(stem) for stem in ('pl_disc','pl_slot','pl_rake')}
    boxes,neighbors_geo = neighbors(v)
    original = list(design())
    assert len(original)==len(load('props'))==25
    omitted = {tuple(p) for p in manifest('passcanopy','omit')}
    active = [entry for entry in original if tuple(entry[1]) not in omitted]
    assert len(active)==16 and len(omitted)==18
    assert manifest('passlights','emit')==[e for i,entry in enumerate(original)
            if tuple(entry[1]) not in omitted for e in emit[2*i:2*i+2]]
    for _,stem,origin,gain,radius,_ in SITES:
        active.append((stem[3:],np.array(origin),90 if stem=='pl_slot' else 0,gain,radius))
    props = fixtures('props')
    assert len(props)*2==len(fixtures('emit'))==44
    for record,(shape,p,yaw,_,_) in zip(props,active,strict=True):
        stem,origin,angles,lo,hi = record
        assert stem=='pl_'+shape and origin==p.tolist() and angles==[0,yaw-90,0]
        points = meshes[stem] @ basis('slot',yaw).T
        assert ((points>=lo)&(points<=hi)).all()
        plane = basis(shape,yaw)
        skin = points@plane
        assert np.allclose([skin[:,2].min(),skin[:,2].max()],[-2.05,.40],atol=.001)
        size = np.max(abs(skin[:,:2]),axis=0)+.2
        for side in (1,-1):
            flip = np.array([side,side,1])
            world = (points+p)*flip
            box = (np.array([lo,hi])+p)*flip
            assert prop_leaves(v,box.min(0),box.max(0)),origin
            check_ceiling(s,routes,p*flip,plane*flip[:,None],size)
            clearance(world,boxes,neighbors_geo)
    print(f'{2*len(props)} flush fittings verified on both teams against {len(boxes)} adjacent props')


if __name__=='__main__':
    verify()
