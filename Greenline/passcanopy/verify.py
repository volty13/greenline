"""Private, read-only fit checks against the Process F12 stock geometry."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parent/'kit')]
from layout import ROOFS, STOCK, TOP
from geometry import FRAME, SKY, panels, upper, casters, pitched_height
from props import prop_leaves
from room import Atlas
from source_map import VMap
from validation.assets import check_mdl, check_vtf, word


def read(key,folder=HERE):
    return json.loads((folder/(key+'.json')).read_text())


def area(poly):
    a,b = np.asarray(poly)[:,:2].T
    return .5*abs(a@np.roll(b,1)-b@np.roll(a,1))


def overlaps(low,high,poly):
    # Separating-axis test for a 3D polygon projected onto the ceiling.
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        v = (a-b)[[1,0]]*[1,-1]
        rect = np.array([low[:2],high[:2],[low[0],high[1]],[high[0],low[1]]])@v
        p = poly[:,:2]@v
        if p.min()>rect.max()+.01 or p.max()<rect.min()-.01:
            return False
    return True


def beam_fraction(well,triangles):
    # Project actual metalwork along a slanted sunlight direction. A plate
    # accidentally included in the solar mesh would close the entire opening.
    a,b,c,d,z = well
    mask = ((triangles.min(1)<[c,d,z+TOP+.1])&(triangles.max(1)>[a,b,z])).all(1)
    local = triangles[mask]
    sun = np.array([.46,-.39])*(1 if b>0 else -1)
    projected = local[:,:,:2]-(local[:,:,2:]-z)*sun
    x,y = np.meshgrid(np.linspace(a,c,43),np.linspace(b,d,43))
    blocked = np.zeros(x.shape,bool)
    for t in projected:
        if area(t)<.00001:
            continue
        dx,dy = (np.roll(t,-1,axis=0)-t).T
        edges = dx*(y[...,None]-t[:,1])-dy*(x[...,None]-t[:,0])
        blocked |= (edges>=0).all(axis=2)|(edges<=0).all(axis=2)
    return 1.-float(blocked.mean())


def aperture_checks(s):
    hidden = read('hide')
    assert len(hidden)==len(set(hidden))==22
    for i in hidden:
        assert s.skins[i]=='metaldoor001' and s.typ[i]=='world'
        if i in (6121,10284):
            y,z=s.xyz[i][:,1:].T
            assert abs(z-pitched_height(abs(y))).max()<.025
        else:
            assert s.v.norm[i,2]<-.99999
    omitted = {tuple(p) for p in read('omit')}
    lamps = {tuple(p) for _,p,*_ in read('props',HERE.parent/'passlights')}
    assert len(omitted)==18 and set(omitted)=={(x*k,y*k,z) for x,y,z in lamps
                                               for k in (-1,1) if (x*k,y*k,z) in omitted}
    apertures = read('apertures')
    triangles = np.load(HERE/'casters.npy',allow_pickle=False)
    assert np.array_equal(triangles,casters()) and np.isfinite(triangles).all()
    assert len(apertures)==14
    active = []
    for package in HERE.parent.glob('pass*'):
        if package==HERE:
            continue
        for manifest,sides in [('props',(1,-1)),('unique',(1,))]:
            if (package/(manifest+'.json')).is_file():
                for stem,p,_,lo,hi in read(manifest,package):
                    if package.name=='passlights' and tuple(p) in omitted:
                        continue
                    for k in sides:
                        box = (np.array([lo,hi])+p)*[k,k,1]
                        active.append((stem,box.min(0),box.max(0)))
    fractions = []
    for well in apertures:
        a,b,c,d,z = well
        low,high = np.array([a,b,z-2.2]),np.array([c,d,z+TOP])
        if z==817:
            low[2]=pitched_height(max(abs(b),abs(d)))-2.2
        near = np.flatnonzero(((s.hi>low)&(s.lo<high)).all(axis=1))
        for i in near:
            if i in hidden or s.skins[i].startswith('tools') or s.skins[i]=='blue003':
                continue
            assert not overlaps(low,high,s.xyz[i]),('obstructing world face',well,i)
        for stem,lo,hi in active:
            assert not ((lo<high)&(hi>low)).all(),('obstructing prop',well,stem,lo,hi)
        fractions.append(beam_fraction(well,triangles))
    assert min(fractions)>.33 and max(fractions)<.99, fractions
    print(f'{len(apertures)} apertures, checked {len(active)} registered prop bounds')
    print(f'Slanted solar opening {min(fractions):.1%} to {max(fractions):.1%}')


def compiled(s):
    tf = HERE/'tf'
    surfaces = {f'pv_{r.name}':list(panels(r)) for r in ROOFS}
    hall = next(r for r in ROOFS if r.name=='upper')
    surfaces['pv_sleeve'] = list(upper(hall,True))
    records = read('props')+read('unique')
    assert len(records)==len(surfaces)==7
    assert [r[0] for r in read('unique')]==['pv_sleeve']
    source_area = sum(area(s.xyz[i]) for i in read('hide'))
    assembled = 0.
    for stem,p,angles,lo,hi in records:
        assert angles==[0,-90,0]
        base = 'models/greenline/'+stem
        check_mdl(base+'.mdl',lambda k:(tf/k).read_bytes(),lambda k:(tf/k).is_file())
        assert not (tf/(base+'.phy')).exists()
        raw = (tf/(base+'.vvd')).read_bytes()
        vvd = np.frombuffer(raw,'<f4',12*word(raw,16),word(raw,56)).reshape(-1,12)
        assert np.isfinite(vvd[:,4:]).all()
        points = vvd[:,[5,4,6]]*[1.,-1.,1.]
        assert ((points>=lo)&(points<=hi)).all()
        expected = np.concatenate([grid.reshape(-1,3) for _,grid,_ in surfaces[stem]])
        assert cKDTree(expected).query(points+p)[0].max()<.002
        assert cKDTree(points+p).query(expected)[0].max()<.002
        for k in ((1,) if stem=='pv_sleeve' else (1,-1)):
            corners = (np.array([lo,hi])+p)*[k,k,1]
            assert prop_leaves(s.v,corners.min(0),corners.max(0))
            for name,grid,texcoord in surfaces[stem]:
                if name==FRAME:
                    # The sunlit bevel intentionally uses the bright end
                    # of the clamped ramp past u=1.
                    assert word((tf/('materials/models/greenline/'+name+'.vtf')).read_bytes(),20)&4
                    continue
                assert texcoord.min()>=0 and texcoord.max()<=1
                if name==SKY or name.startswith('pv_deck_'):
                    assembled += area(grid.reshape(4,3)[[0,1,3,2]])
    for path in (tf/'materials/models/greenline').glob('pv_*.vtf'):
        check_vtf(path.read_bytes(),path.name)
    assert abs(source_area-assembled)<.1,(source_area,assembled)
    print(f'Compiled roof footprints cover the original {source_area:g} square units')


if __name__=='__main__':
    atlas = Atlas(VMap(STOCK))
    aperture_checks(atlas)
    compiled(atlas)
