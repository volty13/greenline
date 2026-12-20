"""Light fittings in Process F12's indoor passages. Positions use RED axes."""
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
STOCK = HERE.parent / 'build/passages/stock.bsp'

# Pairs of mirrored stock static prop indices. The exterior security lamps
# on the yard side of the sewer shutters stay intact.
RETIRE = {
    'sewer': [
        (228,229),(529,339),(530,340),(531,341),(532,342),(533,548),
        (534,547),(535,549),(536,550),(537,551),(538,337),(539,338),
        (540,552),(541,553),(542,546),(543,345),(544,344),(545,343),
        (1316,1324),(1317,1325),(1318,1326),(1319,1327),(1320,1322),(1321,1323),
    ],
    'choke': [(234,236),(235,237)],
    'it': [
        (355,357),(356,358),(359,361),(360,443),(246,242),(527,740),
        (528,346),(392,383),(393,387),(394,389),(395,388),(396,390),
        (397,384),(398,385),(399,386),
    ],
    'lobby': [
        (244,243),(287,1336),(288,508),(289,507),(290,506),(291,505),
        (362,373),(363,372),(364,371),(365,370),(366,369),(367,368),
        (814,1313),(822,503),(823,504),(1311,523),(1312,524),(292,334),
    ],
    'upper': [(405,411),(406,412),(407,409),(408,410)],
    'flank': [(297,304),(298,305),(299,306),(349,350)],
}


# A single run above each long room, with round lights in the shorter bays.
# The lobby has two floors at x2168. The flank and lobby recess have 45° eaves.
# Shape, centre of lid on the existing ceiling, yaw, gain, half-power radius.
PLACEMENT = {
    'sewer': [
        ('slot',  16, 1064,688, 0, .75,126),
        ('slot', 196, 1368,912,90,1.26,186),
        ('slot', 196, 1664,912,90,1.26,186),
        ('slot', 196, 1960,912,90,1.26,186),
        ('disc',-126, 1912,912, 0,1.07,182),
        ('disc', 388, 1856,816, 0, .79,126),
        ('disc',  88, 2224,816, 0, .79,126),
    ],
    'it': [
        ('slot',1280,160,796, 0,1.12,174),
        ('slot',1536,940,960,90,1.50,222),
        ('disc',1536,1174,888,0,.78,131),
        ('slot',1716,1440,880,0,1.19,184),
        ('slot',1536,1440,664,0,1.03,158),
    ],
    'lobby': [
        ('slot',2456,540,856,90,1.15,175),
        ('slot',2456,860,856,90,1.15,175),
        ('slot',2456,1184,856,90,.99,161),
        ('rake',2658,800,690,90,.72,126),
        ('disc',2456,1504,880,0,.91,152),
        ('disc',2168,1504,880,0,.91,152),
        ('slot',2168,1504,624,0, .91,139),
        # Match the existing pool of light beside the machinery on the
        # last-point side of the lobby, directly above the tank platform.
        ('slot',2824,1280,832,0, .94,150),
    ],
    'upper': [
        ('slot',2540,2156,896,90,.98,160),
        ('slot',2768,2204,896,0,.89,142),
    ],
    'flank': [
        ('rake',2880,2344,778,0,1.08,162),
        ('rake',3264,2344,778,0,1.08,162),
        ('disc',3072,2652,744,0,.81,128),
    ],
}


def basis(shape, yaw):
    """Columns are longitudinal, transverse and into the ceiling."""
    assert yaw in (0, 90)
    axis = np.array([1.,0.,0.] if yaw==0 else [0.,1.,0.])
    across = np.cross([0.,0.,1.], axis)
    if shape == 'rake':
        across = (across+[0.,0.,1.])*np.sqrt(.5)
    return np.column_stack((axis, across, np.cross(axis,across)))


def design():
    for fixtures in PLACEMENT.values():
        for shape,x,y,z,yaw,gain,radius in fixtures:
            yield shape, np.array([x,y,z]), yaw, gain, radius


def emissions():
    values = []
    for shape,origin,yaw,gain,radius in design():
        u,_,n = basis(shape,yaw).T
        delta = u*(0 if shape=='disc' else 45)
        for side in (1,-1):
            rot = [side,side,1]
            point = (origin-4.25*n)*rot
            values.append([point.round(4).tolist(), (delta*rot).astype(int).tolist(),
                           gain, radius])
    return values


def retired(v):
    """Resolve decorative glows by position and type. Hammer IDs are reused."""
    from props import PROP
    version,names,_,count,raw = v.parse_props()
    assert version==10 and count*PROP.size==len(raw)
    props = list(PROP.iter_unpack(raw))
    ids = set()
    for pairs in RETIRE.values():
        for i,j in pairs:
            a,b = props[i],props[j]
            assert a[9]==b[9]==0 and a[6]==b[6] and 'light' in names[a[6]]
            assert np.linalg.norm(np.array(a[:3])*[-1,-1,1]-b[:3])<33
            assert not ids.intersection((i,j))
            ids.update([i,j])
    origins = np.array([props[i][:3] for i in sorted(ids)])
    by_class = {'point_spotlight':[], 'env_lightglow':[]}
    for index,ent in enumerate(v.ents):
        kind = ent.get('classname')
        if kind in by_class:
            p = np.fromstring(ent['origin'],sep=' ')
            if np.linalg.norm(origins-p,axis=1).min()<28.:
                by_class[kind].append(index)
    spots = by_class['point_spotlight']
    glows = by_class['env_lightglow']
    assert (len(ids),len(spots),len(glows))==(134,92,10)
    return dict.fromkeys(sorted(ids),'hide'), spots, glows
