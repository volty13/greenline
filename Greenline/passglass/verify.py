"""Verify the fitted court and clear glazing in the finished BSP."""
from pathlib import Path
import numpy as np
from validation.assets import require
from validation import check
from midcargo import verify as freight


def courtyard(bsp,stats):
    _,names,_,_,records=bsp.parse_props()
    placements={}
    for row in check.PROP.iter_unpack(records):
        key=Path(names[row[6]]).stem
        if key not in ('pg_outlook','pg_outlook_pane'):
            continue
        require(row[9]==0 and row[8]>0,f'Solid or unassigned {key}')
        placements.setdefault(key,[]).append((*row[:6],row[8]))
    for key in ('pg_outlook','pg_outlook_pane'):
        poses=placements.get(key,[])
        require(len(poses)==2 and {p[:6] for p in poses}=={
            (2456.,272.,704.,0.,90.,0.),(-2456.,-272.,704.,0.,270.,0.)},
            f'Lobby court offset on {key}')
    require(sorted(placements['pg_outlook'])==sorted(placements['pg_outlook_pane']),
            'Different garden and glass visibility bounds')
    def meshes(stem):
        asset='models/greenline/'+stem
        return dict(freight.charts(bsp.zip.read(asset+'.mdl'),bsp.zip.read(asset+'.vvd')))
    pane=meshes('pg_outlook_pane')
    require(set(pane)=={'pg_clear'},'Unexpected lobby glass finish')
    sheet=pane['pg_clear'][:3]
    require(np.max(np.abs(sheet[0]+5.25))<.001 and
            np.allclose(np.ptp(sheet,axis=1),[0.,221.28,108.93],atol=.001),
            'Changed court aperture')
    mats=meshes('pg_outlook')
    require(set(mats)=={'pg_satin','pg_maple_bark','pg_maple_leaf','pg_frond','pg_slate',
                        'pg_yard_screed','pg_yard_left','pg_yard_right','pg_yard_cap',
                        'pg_yard_rear','pg_yard_landing'},'Missing or stale courtyard material')
    require(not any(Path(k).stem in ('pg_oak','pg_seed0','pg_seed1') for k in bsp.zip.namelist()),
            'Old planter or timber left in the resource pack')
    # In the compiled model the first axis points towards the viewer.
    # Require parallax between at least three layers behind the actual pane.
    wood=mats['pg_maple_bark'][:3]
    crown=mats['pg_maple_leaf'][:3]
    stone=mats['pg_slate'][:3]
    bed=mats['pg_yard_screed'][:3]
    require(np.ptp(wood[2])>122. and wood[2].min()<bed[2].max() and
            np.ptp(crown[1])>195. and crown[2].max()>wood[2].max(),
            'Missing root flare or incomplete crown')
    require(np.ptp(stone[1])>275. and stone[2].max()>bed[2].max()+33.,
            'Missing outcrop or buried stonework')
    require(-66.01<=bed[2].min()<=-65.99 and np.ptp(bed[2])>17.,
            'Incorrect garden floor or flat planting bed')
    for key in ('pg_maple_bark','pg_maple_leaf','pg_frond','pg_slate'):
        pos=mats[key][:3]
        require(np.isfinite(pos).all() and (pos.min(1)>=[-247.99,-129.99,-66.01]).all()
                and (pos.max(1)<=[-98.,256.99,146.]).all(),f'Garden clipping on {key}')
    stats.append('Two non-solid maple courts with clear glazing, raised moss and inset stonework')
