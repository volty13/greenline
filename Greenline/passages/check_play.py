"""Verify live walk distances and console milestones without storing player names."""
import argparse
from pathlib import Path
import re
import sys
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]

def capture(name):
    assert re.fullmatch('[a-z0-9_]+',name)
    root=ROOT/'qa'/name
    log=(root/'console.log').read_text(encoding='utf8',errors='replace')
    bad=('missing map','host_error','map differs from','different from the server',
         'bad inline model','bad surface extents','overflowed cclientrendertargets',
         'error reading demo','bad demo file','bad inline brush','could not load library')
    for phrase in bad:assert phrase not in log.lower(),phrase
    for line in log.splitlines():
        if 'greenline/' in line.lower() and any(k in line.lower() for k in
                ('missing','not found','failed','error','invalid','couldn\'t','cannot load')):
            raise ValueError('Asset error in '+name+' for a Greenline material or model')
    return root,log

def images(root,keys):
    for key in keys:
        with Image.open(root/(key+'.png')) as im:
            assert im.width>=1440 and im.width*9==16*im.height,key
            raster=np.asarray(im.convert('RGB'))
            assert raster.std()>8.,f'Flat capture {key}'
            pink=(raster[:,:,0]>220)&(raster[:,:,2]>218)&(raster[:,:,1]<35)
            assert pink.mean()<.0007,f'Possible missing texture in {key}'

def positions(log):
    # TF2's asynchronous movie logger sometimes writes setang one line
    # before its setpos, or appends the movie notification after the ';'.
    # Check each ordered stream, including interrupted echo lines.
    vector=r'([-+0-9.]+) ([-+0-9.]+) ([-+0-9.]+)'
    xyz=re.findall(r'^setpos '+vector+r';',log,re.M)
    angles=re.findall(r'(?:^|;)setang '+vector,log,re.M)
    assert len(xyz)==len(angles),(len(xyz),len(angles))
    return np.asarray([a+b for a,b in zip(xyz,angles)],float)

def daylight(root):
    """Measure the earlier defects at the registered camera poses."""
    def region(key,x0,y0,x1,y1):
        with Image.open(root/(key+'.png')) as im:
            w,h=im.size
            return np.asarray(im.crop((x0*w,y0*h,x1*w,y1*h)).convert('RGB'),dtype=np.int16)

    for key in ('patch','patchblu'):
        # A spurious silver strip used to cross the entire band here.
        swatch=region(key,.38,.06,.58,.18)
        green=np.median(swatch[:,:,1]-swatch[:,:,2],axis=0)
        assert green.min()>55,(key,'break in the truss band',green.min())
    for key,x0,y0,x1,y1 in (
            ('skywindow',.46,.39,.536,.52),('lobbywide',.43,.04,.55,.18),
            ('bridgeglass',.39,.06,.54,.22),('medbay',.40,.05,.60,.15),
            ('upperwell',.47,.05,.63,.18)):
        swatch=region(key,x0,y0,x1,y1)
        assert (swatch[:,:,2]-swatch[:,:,0]>65).mean()>.35,(key,'obstructed sky')
    for key,x0,y0,x1,y1 in (('glasshouse',.27,.42,.40,.60),('stairgarden',.61,.3,.85,.58)):
        swatch=region(key,x0,y0,x1,y1)
        amount=(swatch[:,:,1]-swatch[:,:,2]>55).mean()
        assert .60<amount<.98,(key,'check garden glazing',amount)
    print('Both MID bands, five sky views and both garden windows visible in TF2')

def spawn_views(root):
    """Check all six rooms, including the view above the oil drums at mid."""
    for key,lo,hi in (('home',0.,.01),('spawnwin',.075,.15),
                      ('second',.025,.075),('advin',.024,.065)):
        areas=[]
        for side in ('red','blu'):
            with Image.open(root/(key+side+'.png')) as im:
                rgb=np.asarray(im.convert('RGB'),dtype=np.int16)[::3,::3]
            assert 125<rgb.mean()<195,(key,side,'room brightness',rgb.mean())
            band=(rgb[:,:,1]-rgb[:,:,2]>65).mean()
            assert .055<band<.25,(key,side,'green band or garden',band)
            sky=(rgb[:,:,2]-rgb[:,:,0]>70).mean()
            assert lo<=sky<hi,(key,side,'window coverage',sky)
            areas.append(sky)
        assert abs(areas[0]-areas[1])<.01,(key,'uneven window visibility',areas)
    print('Both briefing rooms, pool gardens and four forward spawn views verified')

def pine_views(root):
    """Test the opening from the aisle, under the sill and beside the door."""
    for label in ('brookred','brookblu','brooklow','bankred','bankblu','yardred','yardblu','brookarch'):
        with Image.open(root/(label+'.png')) as im:
            rgb=np.asarray(im.convert('RGB'),dtype=np.int16)
        red,green,blue=np.moveaxis(rgb,2,0)
        sky=(blue-red>70).mean()
        water=((green-red>45)&(blue-red>42)).mean()
        floor=.035 if label.startswith('brook') and label!='brookarch' else .004
        assert sky>floor and water>floor,(label,'check visibility through glass',sky,water)
        if label!='brooklow':continue
        # Two buried end caps used to flicker through the wall above the
        # frame when viewed from below. The wall is in blue shade here.
        h,w=red.shape
        for a,b,c,d in ((.133,.176,.16,.227),(.81,.228,.84,.285)):
            patch=(red-blue)[round(h*b):round(h*d),round(w*a):round(w*c)]
            assert (patch>3).mean()<.001,('beam cap over glazing',a,patch.max())
    print('Pine court visible from eight angles, both corners clear above the frame')

def cameras(run):
    from mid.registration import poses
    for label,route in ((run,'passages'),(run+'c','passgarden'),
                        (run+'d','passspawn'),(run+'e','passbrook'),(run+'b','passlight')):
        root,log=capture(label)
        assert 'Server shutting down' in log
        assert 'lighthud' in log and 'mastercomfig' in log
        assert '"mat_hdr_level" = "2"' in log and '"mat_fullbright" = "0"' in log
        assert '"mat_specular" = "1"' in log
        frames=[*poses(label,route),'play','wideview','mirror']
        images(root,frames)
        if route=='passgarden':daylight(root)
        if route=='passspawn':spawn_views(root)
        if route=='passbrook':pine_views(root)
        print(label,len(frames),'frames verified')
    # Compare cuts on the same shaded plane at the crown of the ramp.
    # The window excludes the scored tile lines and the actual sun edge.
    for name,x1,x2 in (('walkred',460,840),('walkblu',1090,1450)):
        with Image.open(root/(name+'.png')) as im:
            scale=im.width/1920
            rgb=np.asarray(im.convert('RGB'))
            cut=rgb[round(650*scale):round(705*scale),round(x1*scale):round(x2*scale)]
        profile=np.median(cut,axis=1)
        step=float(abs(np.diff(profile,axis=0)).max())
        jump=float(abs(np.median(profile[5:12],0)-np.median(profile[-12:-5],0)).max())
        print(name,'peak single-pixel change',step,'across the joint',jump)
        assert step<=3 and jump<=4,(name,'check the change of lighting at the crown')

def practice(run):
    root,log=capture(run)
    keys=[line.partition(':')[0] for line in (ROOT/'qa/passplay.txt').read_text().splitlines()
          if line.strip() and not line.startswith('#')]
    assert 'GL_CHARACTER team=' in log and 'Server shutting down' in log
    assert '"mat_hdr_level" = "2"' in log and '"mat_fullbright" = "0"' in log
    assert 'mastercomfig' in log and 'lighthud' in log
    assert 'noclip OFF' in log and log.rfind('noclip OFF')>log.rfind('noclip ON')
    xyz=positions(log)[3:,:3]
    assert len(xyz)>=len(keys)
    pos=dict(zip(keys,xyz))
    for name,k,sgn,door in (('red',1,1,2300),('blu',1,-1,2300),('side',0,1,444),
                            ('rev',0,-1,444),('flank',0,-1,-2628),('opp',0,1,-2628)):
        a,b=[pos[name+key][k]*sgn for key in ('start','out')]
        print(name,'walked',round(b-a,1),'units, ended',round(b-door,1),'past shutter')
        assert a<door-100 and b>door+20,(name,a,b)
    images(root,['play',*keys,'run','scout','back','adapted','settled'])
    print('All six shutter crossings verified in walk mode.')
    for name,side in (('pine',1),('bluepine',-1)):
        a,b=[pos[name+key]*[side,side,1.] for key in ('start','out')]
        assert a[1]<1280 and b[1]>1615 and abs(b[0]-1624)<2,(name,a,b)
    print('Walked the length of both pine garden windows and reached the yard.')
    from passages.gallery import cameras
    cmds=cameras()
    full=positions(log)[3:]
    for key,shot in (('pinephoto','brookblu'),('glassphoto','glasshouse'),('wallphoto','patch')):
        fields=cmds[shot].replace('setpos_exact ','').replace('; setang ',' ')
        target=np.fromstring(fields,sep=' ')
        target[2]+=68.
        delta=full[keys.index(key)]-target
        delta[3:]=(delta[3:]+180.)%360.-180.
        assert abs(delta).max()<.02,(key,delta)
    assert np.linalg.norm(pos['cleared'][:2]-[-710.,88.])<1.,pos['cleared']
    print('Three gallery cameras verified in photo mode. Returned to mid in walk mode.')

def climb(run):
    """Test actual walk mode beside the new gardens and on the stair treads."""
    root,log=capture(run)
    assert 'Server shutting down' in log and 'GL_CHARACTER team=2 class=3' in log
    assert 'noclip OFF' in log and log.rfind('noclip OFF')>log.rfind('noclip ON')
    keys=[line.partition(':')[0] for line in (ROOT/'qa/passclimb.txt').read_text().splitlines()
          if line.strip() and not line.startswith('#')]
    images(root,keys)
    coords=positions(log)[3:,:3]-[0,0,68]
    assert len(coords)==len(keys)
    for pair,start,x,y,top,z,height in (
            (('red','blu'),'start',1746,735,1112,544,704),
            (('stair','rev'),'base',270,1175,1512,512,624),
            (('lobby','opp'),'base',2376,558,1376,576,704)):
        for stem,sign in zip(pair,(1,-1)):
            path=coords[keys.index(stem+start):keys.index(stem+'out')+1]*[sign,sign,1]
            assert np.max(abs(path[0]-[x,y,z]))<1.,(stem,path)
            assert path[-1,1]>top+10 and abs(path[-1,2]-height)<1.,(stem,path)
            assert abs(path[:,0]-x).max()<2. and np.diff(path[:,2]).min()>-1.,(stem,path)
            print(stem,round(path[-1,1]-y),'units forward, climbed',height-z)
    print('Both IT ramps, both stair gardens and both lobby stairs clear in walk mode.')

def roof(run):
    """Test the two pitched lightwells through the original visibility leaves."""
    from mid.registration import poses
    root,log=capture(run)
    assert 'Server shutting down' in log
    frames=poses(run,'passroof')
    assert len(frames)==12
    images(root,frames)
    for key,lo,hi in (('longview',.0008,.01),('bay',.006,.03),('slot',.12,.28)):
        names=(key,'oppview' if key=='longview' else 'opp'+key)
        coverage=[]
        for label in names:
            with Image.open(root/(label+'.png')) as im:
                rgb=np.asarray(im.convert('RGB'),dtype=np.int16)
            amount=(rgb[:,:,2]-rgb[:,:,0]>70).mean()
            assert lo<amount<hi,(label,'check visible sky at pitched roof',amount)
            coverage.append(amount)
        assert abs(coverage[0]-coverage[1])<.001,(key,'uneven pitched roof visibility')
    print('Both pitched skylights visible along the hall, below the rafters and straight up.')

def home(run):
    root,log=capture(run)
    if run.endswith('redhome'):team,sign,name=2,1,'red'
    elif run.endswith('bluehome'):team,sign,name=3,-1,'blue'
    else:raise ValueError('Use the redhome or bluehome suffix for the corresponding team')
    assert f'GL_CHARACTER team={team} class=3' in log and 'Server shutting down' in log
    assert 'noclip OFF' in log and log.rfind('noclip OFF')>log.rfind('noclip ON')
    for cabinet in ('A','B'):
        health=[]
        for cue in ('BEFORE','AFTER'):
            value=re.search(rf'^GL_{cue}_{cabinet}\s+(\d+)\b',log,re.M)
            assert value,(cabinet,cue)
            health.append(int(value[1]))
        assert health==[155,200],(name,cabinet,health)
    keys=[line.partition(':')[0] for line in (ROOT/('qa/pass'+name+'home.txt')).read_text().splitlines()
          if line.strip() and not line.startswith('#')]
    images(root,keys)
    pos=dict(zip(keys,positions(log)[3:,:3]*[sign,sign,1.],strict=True))
    for key,y in (('first',828),('second',1732)):
        a,b=[pos[key+x] for x in ('start','out')]
        assert a[0]>4400 and b[0]<4200 and abs(b[1]-y)<4,(key,a,b)
    print(name,'both cabinets healed 155 to 200 HP. Walked through both exits to Last.')

def demo(run):
    root,log=capture(run)
    assert 'Playing demo from' in log and 'GREENLINE_DEMO_READY' in log
    assert 'GL_QA_TARGET' in log and 'GL_DEMO_END' in log
    require_normal_effects=('"r_drawbeams" = "1"','"r_drawsprites" = "1"')
    assert all(value in log.lower() for value in require_normal_effects),'Check demo beam and sprite settings'
    pos=positions(log)
    assert len(pos)==3 and np.isfinite(pos).all()
    images(root,('base','players','full'))
    # At the October lobby cue, the old spotlight sprites draw through
    # the new fixture and across the wall. Measure the region above the
    # garden window only when the camera actually matches this recording.
    if np.allclose(pos[0],[-2470.9,-1025,727.4,1.29,86.77,0],atol=[3,3,3,.2,.2,.2]):
        with Image.open(root/'base.png') as im:
            roi=tuple(round(n*im.width/1920) for n in (803,225,1015,520))
            wall=np.asarray(im.crop(roi).convert('RGB'))
        blown=(wall.min(axis=2)>249).mean()
        print(f'Lobby lamp and wall at full white: {blown:.2%}')
        assert blown<.035,'Check recorded spotlight halos above the lobby window'
    print(run,'finished, three captures, camera travel',np.round(np.linalg.norm(pos[-1,:3]-pos[0,:3]),1))

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('run')
    mode=args.add_mutually_exclusive_group()
    mode.add_argument('--demo',action='store_true')
    mode.add_argument('--cameras',action='store_true')
    mode.add_argument('--roof',action='store_true')
    mode.add_argument('--climb',action='store_true')
    mode.add_argument('--home',action='store_true')
    ns=args.parse_args()
    if ns.demo:demo(ns.run)
    elif ns.cameras:cameras(ns.run)
    elif ns.roof:roof(ns.run)
    elif ns.climb:climb(ns.run)
    elif ns.home:home(ns.run)
    else:practice(ns.run)
