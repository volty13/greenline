"""Registered photos for the ramps, glazing, trim, lobby, spawns and yard details."""
from pathlib import Path
import argparse
import re
import sys
import numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter1d

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid.registration import poses
from second.gallery import SESSIONS
from secondcam.check import photos,route


def detail_views(run):
    """Measure the new high windows, timber and boiler from registered player positions."""
    from passcove.layout import RUNS
    from secondglass.survey import ROOMS
    from passages.check_play import wall_samples

    views = poses(run,'yardfinish')
    boiler = next(r for r in RUNS if r.name == 'boiler')
    trio = next(r for r in ROOMS if r.name == 'trio')
    upper = next(r for r in ROOMS if r.name == 'upper')
    for team, side in (('red',1),('blu',-1)):
        rot = np.array([side,side,1])
        def camera(name):
            key = name+team
            with Image.open(ROOT/'qa'/run/(key+'.png')) as im:
                image = np.asarray(im.convert('RGB'),dtype=np.int16)
            return lambda pts:wall_samples(image,views[key],pts*rot)

        # The dark undercut should run uninterrupted from mid across the
        # previous material break at Y=1376, on both sides of choke.
        for view,x,y_end,side_in in (('eaveside',608.,1500.,1), ('eaveback',864.,1490.,-1)):
            sample = camera(view)
            ys = np.linspace(1072.,y_end,500)
            def mean_level(depth,z):
                pts = np.column_stack([np.full_like(ys,x+side_in*depth),ys,np.full_like(ys,z)])
                channels = sample(pts)
                assert len(channels[0])==len(ys), (team,view,'incomplete view')
                return np.mean(channels,axis=0)
            under = mean_level(2.65,881.8)
            metal = mean_level(11.,891.)
            face = mean_level(0.,876.)
            assert (np.minimum(metal,face)-under>30).mean() > .98, (team,view,'ledge gap')

        # On the rear wall, project only through the open spaces between
        # the instrument case, vessel and pipes. Include all four returns.
        sample = camera('boilernear')
        for i in (3,4,5,6,7):
            leg = boiler.legs[i]
            pts = np.linspace(leg.a[:3],leg.b[:3],110)[4:-4]
            if i==5:
                y = np.r_[1177:1190,1242:1246,1325:1329,1374:1384]
                pts = np.column_stack([np.full_like(y,2992.),y,np.zeros_like(y)])
            for z in (620.,655.,685.):
                pts[:,2] = z
                r,g,b = sample(pts)
                paint = (g-b>56)&(g>r+5)
                neutral = (np.ptp([r,g,b],axis=0)<42)&(g>78)
                hit = paint if z<672 else neutral
                assert len(hit)==len(pts) and hit.mean()>.95, (team,i,z,'lower return',hit.mean())

        # Check the wall between the light and sign, the dark lettering
        # and arrow, and the header above the doorway under the sign.
        sample = camera('boilerturn')
        y = np.linspace(740.,860.,81)
        for z in (712.,726.,738.,748.,763.,805.):
            r,g,b = sample(np.column_stack([np.full_like(y,2624.),y,np.full_like(y,z)]))
            assert len(g)==len(y)
            lime = (g-b>55)&(g>r+5)
            if z in (712.,763.):
                assert (np.ptp([r,g,b],axis=0)<45).mean()>.95 and min(g)>90, (team,'sign gap',z)
            elif z==738.:
                assert (g<95).sum()>13, (team,'missing letters')
            elif z==805.:
                assert lime.mean()>.96, (team,'missing glass above sign')
            else:
                assert 15<=lime.sum()<=24, (team,'clipped sign',z)

        # The old veneer stopped nine units below the ceiling.
        sample = camera('ash')
        for z in (116.,122.,125.):
            r,g,b = sample(trio.project([[104.5+7*i,118.94,z] for i in range(7)]))
            assert len(r)==7 and ((r-g>10)&(r-b>45)).sum()>=6, (team,z,'gap above timber')

        # Sample the paint visible through all three upper panes, excluding
        # only the slim metal mullions that stand in front of the back wall.
        sample = camera('sashfront')
        x = np.linspace(7.,249.,800)
        x = x[(abs(x-66.)>7.) & (abs(x-190.)>7.)]
        for z in (44.,49.):
            pts = upper.project(np.column_stack([x,np.full_like(x,80.),np.full_like(x,z)]))
            r,g,b = sample(pts)
            assert len(g)>600 and (g-b>52).mean()>.95, (team,z,'upper window obstruction')

        sample = camera('wall')
        y,z = np.meshgrid(np.linspace(-440.,-336.,67),np.linspace(620.,673.,28))
        r,g,b = sample(np.column_stack([np.full(y.size,1216.),y.ravel(),z.ravel()]))
        assert (g-b>55).mean()>.96 and len(g)==y.size, (team,'resupply wall')

        # Use the least oblique view of each return. Follow the green glass
        # and luminous edge independently so neither can pass for the other.
        checked = set()
        for view, sections in (('boilerwide',(1,2,8,9)),('boilernear',(3,4,5,6,7)),
                               ('boilerleft',(2,3,4)),('boilerright',(6,7,8))):
            sample = camera(view)
            for i in sections:
                leg = boiler.legs[i]
                for drop in (10.,3.2):
                    a,b = (leg.edge(end,.65,drop) for end in (0,1))
                    r,g,b = sample(np.linspace(a,b,round(leg.length*1.25)+2)[3:-3])
                    lit = (g-b>56)&(g>88) if drop>4 else (g-b>61)&(r>148)&(g>195)
                    assert len(lit)>12 and lit.mean()>.94, (team,view,i,drop,len(lit),lit.mean())
                    checked.add((i,drop))
        # Leg 0 is around the corner on the lobby stairs, outside this room.
        assert checked=={(i,d) for i in range(1,len(boiler.legs)) for d in (10.,3.2)}
        print(team, 'boiler lighting, paint, guide sign, choke ledges, upper panes, slats and resupply checked')


def inspect_run(run):
    assert re.fullmatch('[a-z0-9_]+',run)
    def frame(suffix,key,width):
        file=ROOT/'qa'/(run+suffix)/(key+'.png')
        with Image.open(file) as im:
            assert im.size==(2560,1440)
            if width!=2560:im=im.resize((width,round(width*9/16)))
            return np.asarray(im.convert('RGB'),dtype='f')
    total=0
    for suffix,(path,count,stock,prior) in SESSIONS.items():
        shots=route(path)
        assert count==len(shots)
        current=run+suffix
        photos(current,shots)
        actual=poses(current,path)
        for previous in (stock,prior):
            before=poses(previous,path)
            assert before.keys()==actual.keys()
            assert max(abs(before[k]-actual[k]).max() for k in before)<.002
        total+=count
    print(total,'camera triplets align')
    detail_views(run+'k')

    for team in ('red','blu'):
        front=frame('h','axis'+team,840)
        # Include the old side rails in the sample. Checking just the white
        # centre would also pass when a blank billboard is still in place.
        top=front[73:146,430:528]
        assert top.std((0,1)).max()<5.,('billboard shadow',team)
        assert abs(np.diff(top.mean(0),axis=0)).max()<14.,('billboard frame',team)
        panel=front[220:294,363:440]
        brightness=panel.mean(2)
        ink=(panel[:,:,1]-panel[:,:,2]>15)&(brightness<np.median(brightness)*.90)
        y,x=np.nonzero(ink)
        assert .135<ink.mean()<.212,('olive 02 coverage',team)
        assert 40<=np.ptp(y)<=51 and 40<=np.ptp(x)<=51,('02 bounds',team)
        # A short team-colour rule sits below the figures on both faces.
        rule=panel[60:70]
        mask=rule.mean(2)<np.median(brightness)*.84
        assert 25<=mask.sum()<=72 and 22<=np.ptp(np.nonzero(mask)[1])<=35,('rule',team)
        r,g,b=rule[mask].mean(0)
        assert (r-g>20 if team=='red' else b-g>15 and g-r>15),('team colour',team)
        pier=frame('j',team+'pier',960)[64:130,438:499]
        assert pier.std((0,1)).max()<8. and (pier[:,:,1]-pier[:,:,2]).max()<4.,('IT wall',team)
        print(team,'marker',np.ptp(x)+1,'by',np.ptp(y)+1,'at 840 px, facade and IT clear')

    # Measure unshadowed BLU asphalt at both joins. On RED a real cast from
    # the railing and the building crosses the same area, so the brightness
    # difference there is intentional.
    for key in ('bluwestfoot','blueastfoot'):
        asphalt=frame('j',key,2560)[620:1380,1120:1440]
        rows=uniform_filter1d(asphalt.mean(1),15,axis=0)
        jump=abs(rows[8:]-rows[:-8]).max()
        assert jump<3 and np.ptp(rows,axis=0).max()<9,(key,jump)
        print(key,'largest 8-pixel change in average channel',round(float(jump),2))
    lid=frame('s','drumflat',480)
    center=lid[120:154,224:256].mean(2)
    plug=lid[102:111,220:228].mean(2)
    assert center.std()<3. and center.min()>center.mean()-6 and plug.mean()<center.mean()*.75
    print('Lid centre even, offset filler retained')


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('run')
    inspect_run(args.parse_args().run)
