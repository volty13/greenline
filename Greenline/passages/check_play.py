"""Verify live walk distances and console milestones without storing player names."""
import argparse
from pathlib import Path
import re
import sys
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid.registration import positions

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
            ('lobbywide',.43,.04,.55,.18),
            ('bridgeglass',.39,.06,.54,.22),('medbay',.40,.05,.60,.15),
            ('upperwell',.47,.05,.63,.18)):
        swatch=region(key,x0,y0,x1,y1)
        assert (swatch[:,:,2]-swatch[:,:,0]>65).mean()>.35,(key,'obstructed sky')
    for key,x0,y0,x1,y1 in (('glasshouse',.27,.42,.40,.60),('stairgarden',.61,.3,.85,.58)):
        swatch=region(key,x0,y0,x1,y1)
        amount=(swatch[:,:,1]-swatch[:,:,2]>55).mean()
        assert .60<amount<.98,(key,'check garden glazing',amount)
    for key in ('skywindow','cityframe','flankgarden'):
        rgb=region(key,.38,.35,.60,.59)
        assert (rgb[:,:,2]-rgb[:,:,0]>70).mean()<.015,(key,'unexpected horizon behind glass')
    print('Both MID bands, four skylights, two gardens and three enclosed window views verified')

def interior_views(root):
    """Measure the visible glass, planter alignment and both courtyard floors."""
    from scipy.ndimage import gaussian_filter1d
    def frame(key):
        with Image.open(root/(key+'.png')) as im:
            return np.asarray(im.convert('RGB'),dtype=np.int16)

    for name in ('ops','store','flank','pine','lab'):
        for angle in ('near','view','edge'):
            key=name+angle
            rgb=frame(key)
            if key=='opsnear':hallway(rgb,key)
            h,w,_=rgb.shape
            tile=rgb[round(.29*h):round(.71*h),round(.29*w):round(.71*w)]
            r,g,b=tile.transpose(2,0,1)
            assert (b-r>70).mean()<.015,(key,'skyline or missing wall')
            assert (tile.min(axis=2)>249).mean()<.04,(key,'clipped exposure')
            if name in ('flank','pine','lab'):
                leafy=(g>r+6)&(g>b+10)&(g<120)
                wood=(r>b+22)&(r>g+5)&(g>b+6)
                assert leafy.mean()>.016 and wood.mean()>.05,(key,'obscured planting or wood')
    for key in ('courtred','courtblu'):
        rgb=frame(key)
        h,w,_=rgb.shape
        r,g,b=rgb[round(.58*h):round(.76*h),round(.22*w):round(.76*w)].transpose(2,0,1)
        grass=(g-b>23)&(g-r>2)&(r<157)&(g<162)
        assert grass.mean()<.0001,(key,'grass on the lobby paving',grass.mean())
        # Keep the front apron clear. Above it the maple crown and both
        # moss banks must remain visible through the glazing on each team.
        for x0,y0,x1,y1 in ((.29,.118,.63,.36),(.33,.473,.499,.57),(.54,.467,.75,.573)):
            tile=rgb[round(y0*h):round(y1*h),round(x0*w):round(x1*w)]
            r,g,b=tile.transpose(2,0,1)
            leaves=(g-b>16)&(g-r>7)&(g<190)
            assert leaves.mean()>.185,(key,'obscured courtyard planting',x0,leaves.mean())
    # This camera looks straight down the middle of the recess. The two
    # strongest opposite transitions across the ceramic plinth are its edges.
    rgb=frame('nichenear')
    h,w,_=rgb.shape
    value=rgb[int(.78*h):int(.793*h)].mean(axis=(0,2))
    edges=np.diff(gaussian_filter1d(value,2))
    left=int(.42*w)+np.argmax(edges[int(.42*w):w//2])
    right=w//2+np.argmin(edges[w//2:int(.58*w)])
    offset=(left+right+2-w)/2
    assert edges[left]>4 and edges[right]<-4 and .10*w<right-left<.13*w,'Planter is obscured'
    assert abs(offset)<.002*w,('Off-centre niche planter',offset)
    print(f'12 window views, three storage walls, two planted maple courts and a planter offset of {offset:.1f} pixels at {w}px')

def readout(rgb,u,v,dx,dy,label):
    """Sample an interior rectangle so the frame cannot pass as a lit trace."""
    h,w=rgb.shape[:2]
    panel=rgb[round((v-dy)*h):round((v+dy)*h),round((u-dx)*w):round((u+dx)*w)]
    value=panel.mean(axis=2)
    lo,mid,hi=np.percentile(value,[3,50,97])
    r,g,b=panel.astype(np.int16).transpose(2,0,1)
    leaf=(g>b+25)&(g>r+5)
    frost=(g-b<25)&(value>140)
    assert (b>r+10).mean()<.025 and .11<leaf.mean()<.60,(label,'wrong glass tint')
    assert .35<frost.mean()<.88 and 143.<mid<213.,(label,'missing frosted background',mid)
    assert hi-lo>48. and hi>162. and hi<224.,(label,'blank glass or clipped highlight',lo,hi)
    if label[0].startswith(('fitpump','fitcabinet')):
        # The crop is inside the bezel. The spray is on the left and the
        # darker, higher-contrast load graph occupies the right half.
        split=panel.shape[1]//2
        assert .06<leaf[:,:split].mean()<.26 and .15<leaf[:,split:].mean()<.36,(
            label,'missing bamboo or electrical load graph')
        assert .07<(value[:,split:]<126.).mean()<.35 and .68<frost.mean()<.88,(
            label,'missing or obsolete cabinet display')


def screens(root,spawn=False):
    """Check for readouts on the actual 2:1 glass in IT, the lobby and spawn."""
    stations={
        'readouts':[(.274,.691,.043,.033),(.641,.670,.026,.023)],
        'lowguide':[(.506,.781,.011,.010),(.573,.778,.010,.009)],
    }
    if spawn:
        stations={key:[(.440,.662,.010,.009),(.514,.663,.011,.010),
                       (.599,.664,.012,.010)] for key in ('briefred','briefblu')}
    for key,points in stations.items():
        with Image.open(root/(key+'.png')) as im:
            rgb=np.asarray(im.convert('RGB'))
        for point in points:readout(rgb,*point,(key,point[0]))
    print('Instrument colours and highlights verified at','both spawn boards' if spawn else 'IT and lobby')


def hallway(rgb,label):
    """Keep the door warm and the projecting wall close to the shade outside."""
    h,w=rgb.shape[:2]
    def field(a,b,c,d):
        return rgb[round(b*h):round(d*h),round(a*w):round(c*w)].astype(float)
    outside=np.median(field(.784,.59,.844,.77),axis=(0,1))
    wall=field(.535,.48,.67,.75)
    inside=np.median(wall,axis=(0,1))
    door=np.median(field(.316,.52,.36,.68),axis=(0,1))
    assert 6.<inside[2]-inside[0]<42. and abs(inside.mean()-outside.mean())<32.,(
        label,'mismatched IT shade',inside,outside)
    assert np.percentile(wall[:,:,0]-wall[:,:,2],98)<2.,(label,'warm transom stripe')
    assert door[0]-door[2]>15. and door.mean()<inside.mean(),(label,'missing timber door')


def locker_alignment(rgb,key):
    """Locate the bezel and both handles in the middle pair of doors."""
    h,w=rgb.shape[:2]
    luma=rgb.mean(axis=2)
    x=np.arange(w)/w
    def edges(top,bottom,limit,coverage,lo,hi):
        strip=luma[round(top*h):round(bottom*h)]
        hit=np.flatnonzero(((strip<limit).mean(axis=0)>coverage)&(x>lo)&(x<hi))
        assert hit.size>3,(key,'missing frame or central locker handles')
        return hit[0],hit[-1]
    left,right=edges(.469,.51,90.,.78,.36,.67)
    a,b=edges(.566,.607,125.,.52,.47,.54)
    assert .10<(right-left)/w<.12 and .023<(b-a)/w<.032,(key,'incorrect frame width')
    offset=(left+right-a-b)/2
    assert abs(offset)<.0015*w,(key,'display offset from door pair',offset)
    print(f'{key} screen offset from center handles {offset:.1f} pixels at {w}px')
    return (left+right+1)/(2*w)


def station_views(frame,team):
    """Cover every visible console once. Check both pump banks, including the solid BLU cabinets."""
    # Centers and internal half-extents in 16:9 photos at the itfix poses.
    tests={
        'station':[(.274,.691,.043,.033),(.641,.670,.026,.023)],
        'lobby':[(.374,.526,.026,.020),(.548,.523,.024,.020)],
        'brief':[(.335,.535,.018,.014),(.471,.535,.018,.014),
                 (.609,.535,.018,.014)],
        'watch':[(u,.522,.054,.027) for u in (.234,.411,.589,.766)],
        'rear':[(u,.532,.076,.040) for u in (.298,.702)],
        'forward':[(.5,.514,.040,.016)],
        'locker':[(locker_alignment(frame('fitlocker'+team),'fitlocker'+team),.489,.040,.016)],
        'cabinet':[(.435,.452,.031,.026)],
    }
    tests['pump']=[(u,.499,.023,.020) for u in (.423,.577)]
    for label,boxes in tests.items():
        key='fit'+label+team
        rgb=frame(key)
        for area in boxes:
            readout(rgb,*area,(key,area[0]))
        if label=='brief':
            h,w=rgb.shape[:2]
            # Sample inside the chart to avoid counting the rolled frame
            # or the smaller consoles as part of the frosted ocean.
            board=rgb[round(.055*h):round(.45*h),round(.34*w):round(.66*w)].astype(np.int16)
            r,g,b=board.transpose(2,0,1)
            land=(g>b+30.)
            sea=(g<b+24.)&(r>160)
            assert .21<land.mean()<.39 and .55<sea.mean()<.76,(key,'missing land or sea')
            low,high=np.percentile(board.mean(axis=2),[5,95])
            assert low>74. and high-low>50.,(key,'low map contrast',low,high)
            assert (b>r+10).mean()<.01 and (r>228).mean()<.005,(key,'tinted or clipped screen')
    return sum(map(len,tests.values()))


def cabinets(run):
    """Check all three cabinet meshes after static lighting, at the same distance."""
    from mid.registration import poses
    root,log=capture(run)
    assert 'Server shutting down' in log and '"fov_desired" = "90"' in log
    eyes=poses(run,'cabinets')
    panels=[k for k in eyes if k.startswith('panel')]
    assert len(panels)==14
    images(root,eyes)
    for key in panels:
        # A 31.92 x 15.42 unit insert at 72 units, directly facing the eye.
        with Image.open(root/(key+'.png')) as im:
            w,h=im.size
            scale=w*3/(8*72)
            dx,dy=round(15.96*scale),round(7.71*scale)
            rect=(w//2-dx,h//2-dy,w//2+dx,h//2+dy)
            panel=np.asarray(im.crop(rect).convert('RGB'),dtype=np.int16)
        light=panel.mean(2)
        mid=np.median(light)
        green=panel[:,:,1]-panel[:,:,2]>28
        assert 153<mid<210 and green[-dy//6:].mean()>.75,(key,'missing lime sill')
        assert .08<green[:round(dy*1.6),:dx].mean()<.30,(key,'missing bamboo')
        # Count separated strokes above and below the shorter marks.
        sample=light[[round(dy*y) for y in (.60,1.24)],round(dx*.93):round(dx*1.81)]
        bars=sample<mid-40
        counts=(bars[:,1:] & ~bars[:,:-1]).sum(1)
        assert counts.tolist()==[1,7],(key,'unreadable or reversed load graph',counts)
    print('14 cabinet displays verified on RED and BLU, including the two solid pump cabinets')


def interiors(run):
    """Repeat the eye-level fixes on both teams, including the original problem angles."""
    from mid.registration import poses
    root,log=capture(run)
    assert 'Server shutting down' in log and '"fov_desired" = "90"' in log
    eyes=poses(run,'itfix')
    assert len(eyes)==48
    images(root,eyes)
    def frame(key):
        with Image.open(root/(key+'.png')) as im:
            return np.asarray(im.convert('RGB'),dtype=np.int16)
    def green(rgb,key,points):
        r,g,b=wall_samples(rgb,eyes[key],points)
        assert len(g)>75,(key,'surface out of view')
        return ((g-b>42)&(g>85)).mean()
    y,z=np.meshgrid(np.linspace(649.,727.,100),np.linspace(581.,621.,51))
    face=np.stack((np.full(y.size,2688.),y.ravel(),z.ravel()),axis=1)
    instruments=0
    for team,sign,level in (('red',1,776.),('blu',-1,772.)):
        for view in ('exit','jamb','seam','slant','aside'):
            k='fit'+view+team
            fraction=green(frame(k),k,face*[sign,sign,1])
            assert fraction<.001,(k,'desk clipping through EXIT wall',fraction)
        # Work in world units. The lower edge must be clean 2 units below
        # the diffuser's frame and green inside the panel, along its full run.
        for view in ('span','end','strip'):
            k='fit'+view+team
            rgb=frame(k)
            ys=sign*np.linspace(700.,1264.,650)
            def course(z,depth=0.):
                return green(rgb,k,np.stack([np.full_like(ys,(1280.+depth)*sign),ys,
                                             np.full_like(ys,z)],axis=1))
            # The satin lip is only 0.79 units tall. Probe the metal itself
            # as well as both sides, otherwise the old 4-unit gap also passes.
            below,rim,above=course(level-2.),course(level+.78,1.22),course(level+7.)
            assert below<.015 and rim<.03 and above>.95,(
                k,'exposed paint or missing glass',below,rim,above)
        hallway(frame('fitops'+team),team)
        instruments+=station_views(frame,team)
    assert instruments==36
    print('48 views verified. Both EXIT partitions, gallery edges, hallway lighting, two world maps and 36 readouts')


def spawn_views(root):
    """Check all six rooms, including the view above the oil drums at mid."""
    screens(root,spawn=True)
    for key,lo,hi in (('home',0.,.01),('spawnwin',0.,.022),
                      ('second',.025,.075),('advin',0.,.01)):
        areas=[]
        for side in ('red','blu'):
            with Image.open(root/(key+side+'.png')) as im:
                rgb=np.asarray(im.convert('RGB'),dtype=np.int16)[::3,::3]
            assert 125<rgb.mean()<195,(key,side,'room brightness',rgb.mean())
            band=(rgb[:,:,1]-rgb[:,:,2]>65).mean()
            assert .055<band<.25,(key,side,'green band or garden',band)
            # Exclude the chart and lockers from the skylight mask.
            r,g,b=rgb.transpose(2,0,1)
            sky=((b-r>70)&(b-g>25)).mean()
            assert lo<=sky<hi,(key,side,'window coverage',sky)
            areas.append(sky)
        assert abs(areas[0]-areas[1])<.01,(key,'uneven window visibility',areas)
    print('Both briefing rooms, growing rooms and four forward spawn views verified')

def pine_views(root):
    """Test the opening from the aisle, under the sill and beside the door."""
    # Sample inside each pane. The adjacent exit still has real outdoor sky
    # and a painted team wall that should not count as part of the courtyard.
    panes={'brookred':(.32,.36,.78,.65),'brookblu':(.32,.36,.78,.65),
           'brooklow':(.21,.32,.78,.69),'bankred':(.46,.42,.77,.61),
           'bankblu':(.46,.42,.77,.61),'yardred':(.27,.44,.49,.59),
           'yardblu':(.06,.43,.29,.62),'brookarch':(.61,.51,.76,.67)}
    for label,(a,b,c,d) in panes.items():
        with Image.open(root/(label+'.png')) as im:
            rgb=np.asarray(im.convert('RGB'),dtype=np.int16)
        h,w=rgb.shape[:2]
        pane=rgb[round(h*b):round(h*d),round(w*a):round(w*c)]
        red,green,blue=np.moveaxis(pane,2,0)
        sky=(blue-red>70).mean()
        water=((green-red>45)&(blue-red>42)).mean()
        leaves=((green>red+6)&(green>blue+10)&(green<120)).mean()
        warm=((red>blue+22)&(red>green+5)&(green>blue+6)).mean()
        assert sky<.005 and water<.005,(label,'old sky or pool behind pane',sky,water)
        assert leaves>.008 and warm>.02,(label,'check visibility through glass',leaves,warm)
        if label!='brooklow':continue
        # Two buried end caps used to flicker through the wall above the
        # frame when viewed from below. The wall is in blue shade here.
        red,_,blue=np.moveaxis(rgb,2,0)
        for a,b,c,d in ((.133,.176,.16,.227),(.81,.228,.84,.285)):
            patch=(red-blue)[round(h*b):round(h*d),round(w*a):round(w*c)]
            assert (patch>3).mean()<.001,('beam cap over glazing',a,patch.max())
    print('Pine court visible from eight angles, both corners clear above the frame')

def storage_wall(root):
    """Check the painted course, upper return and the two former window jambs."""
    with Image.open(root/'stockroom.png') as im:
        rgb=np.asarray(im.convert('RGB'),dtype=np.int16)
    h,w=rgb.shape[:2]
    def panel(top,bottom):
        return rgb[round(top*h):round(bottom*h),round(.29*w):round(.69*w)]
    r,g,b=panel(.49,.74).transpose(2,0,1)
    covered=(g-b>50)&(g>r+5)
    assert covered.mean()>.98 and covered.mean(0).min()>.92,'Missing paint across former opening'
    top=panel(.28,.413)
    assert (np.ptp(top,axis=2)<42).mean()>.995 and np.median(top)>120,'Old window or light leak'
    print('Continuous white panels and lime course over the storage drums')


def wall_samples(rgb,pose,points):
    """Sample world points in a 90 degree TF2 photograph using its recorded eye."""
    h,w=rgb.shape[:2]
    eye=pose[:3]
    pitch,yaw=np.radians(pose[3:5])
    x,y,z=(points-eye).T
    front=x*np.cos(yaw)+y*np.sin(yaw)
    right=x*np.sin(yaw)-y*np.cos(yaw)
    up=z*np.cos(pitch)+front*np.sin(pitch)
    depth=front*np.cos(pitch)-z*np.sin(pitch)
    scale=.375*w/np.maximum(1.,depth)
    i=np.rint(h/2-scale*up).astype(int)
    j=np.rint(w/2+scale*right).astype(int)
    visible=(i>=8)&(j>=8)&(i<h-8)&(j<w-8)&(depth>12)
    return rgb[i[visible],j[visible]].T


def rollout_views(root,poses):
    """Trace both horizontal edges of the repainted band across the old gaps."""
    count=0
    # From the doorway only part of the near wall is on screen. The
    # opposite view covers the full length, including the cut into Last.
    for key,sign,x0,x1,y in (('rollout',1,2616,2872,2112),
                            ('uppersill',-1,2616,2872,2112),
                            ('split',1,2624,2928,1452)):
        with Image.open(root/(key+'.png')) as im:
            rgb=np.asarray(im.convert('RGB'),dtype=np.int16)
        def band(start,end,inside,outside):
            nonlocal count
            x=np.arange(start+3,end-2)*sign
            for z in (*inside,*outside):
                points=np.column_stack((x,np.full(len(x),y*sign),np.full(len(x),z)))
                r,g,b=wall_samples(rgb,poses[key],points)
                green=(g-b>42)&(g>65)&(g>=r-5)
                white=(r>90)&(np.ptp([r,g,b],axis=0)<35)
                hit=green if z in inside else white
                assert len(hit)>50 and hit.mean()>.99,(key,z,len(hit),hit.mean())
                count+=len(hit)
        band(x0,x1,(776,794,809,824),(767,833))
        if key=='split':
            # The stair rail hides the foot of the lower return.
            band(x0,2704,(647,668),(677,))
    print(f'{count} wall samples along the two rollout turns and both stair bands')


def perimeter_views(root,poses):
    """Project the actual folded strips into the 90-degree Soldier captures.

    For each unobstructed stretch, check two rows. One runs through the
    green wall and the other through the bright edge just beneath the lip.
    Exclude parts behind the vent, the pillar, the storage units or the
    corner itself. Work from getpos to catch a shifted mesh or lamp.
    """
    from passcove.layout import RUNS
    runs={r.name:r for r in RUNS}
    checks=[
        ('flankacross',1,{'flank_in':(4,5,6,7),'flank_out':(0,1,2,3)}),
        ('flankhead',1,{'flank_in':(0,2,3,4,5,6)}),
        ('pumpturn',1,{'pump':(0,1,2)}),
        ('courtturn',1,{'court':(0,1,2)}),
        ('bedscorner',1,{'beds':(0,1)}),
        ('returnstep',-1,{'beds':(2,3),'lobby':(0,1)}),
        ('loftturn',1,{'landing':(2,),'lobby':(0,1)}),
        ('stepsaround',1,{'steps':(0,1)}),
        ('stairsout',-1,{'steps':(1,2,3,4,7)}),
        ('underpipes',1,{'steps':(3,4,5,6,7)}),
        ('turnwell',1,{'upper':(3,4,5,6)}),
        ('turnlast',-1,{'upper':(0,6,7)}),
        ('itstart',1,{'gallery':(0,1)}),
        ('itspan',1,{'gallery':(0,1)}),
        ('itend',-1,{'gallery':(1,2)}),
        ('itwrap',1,{'it':(0,1,2)}),
        ('itpipes',-1,{'it':(1,2,3)}),
        ('briefangle',1,{'brief_l':(0,1,2)}),
        ('briefreverse',-1,{'brief_r':(0,1,2)}),
        ('lockerhead',1,{'lockers':(0,1,2)}),
        ('fwout',-1,{'forward':(2,3,4,5)}),
        ('storeturn',1,{'supply':(1,2,3)}),
        ('storeexit',-1,{'supply':(0,1,2,4,5)}),
    ]
    tested=0
    for label,sign,sections in checks:
        with Image.open(root/(label+'.png')) as im:
            rgb=np.asarray(im.convert('RGB'),dtype=np.int16)
        for name,ids in sections.items():
            for ix in ids:
                leg=runs[name].legs[ix].mounted(name,sign)
                # The white pipe covers the glass on the back wall. The
                # diffuser above it is visible across the entire span.
                pipes=label=='underpipes' and ix in (5,6)
                for drop in ((3.2,) if pipes else (10.,3.2)):
                    a,b=(leg.edge(end,.65,drop)*[sign,sign,1] for end in (0,1))
                    points=np.linspace(a,b,round(leg.length*1.25)+2)[2:-2]
                    if label=='itend' and ix==2:
                        # The door post at (1408,1112) hides the far end of
                        # this return. Intersect rays with its front plane.
                        turn=np.array([sign,sign,1.])
                        eye=poses[label][:3]*turn
                        rays=points*turn-eye
                        x=eye[0]+(1112.-eye[1])*rays[:,0]/rays[:,1]
                        covered=x>1408.5
                        rr,gg,bb=wall_samples(rgb,poses[label],points[covered])
                        assert len(gg)>30 and (gg-bb<35).mean()>.95,(label,'door post')
                        points=points[x<1407.5]
                    r,g,b=wall_samples(rgb,poses[label],points)
                    green=(g-b>56)&(g>88)
                    bright=(g-b>61)&(r>148)&(g>195)
                    mask=green if drop>4. else bright
                    assert len(mask)>12 and mask.mean()>.94,(label,name,ix,drop,len(mask),mask.mean())
                    tested+=len(mask)
    print(f'{len(checks)} registered views, {tested} samples along the glass and light strips')


def cameras(run):
    from mid.registration import poses
    for label,route in ((run,'passages'),(run+'c','passgarden'),
                        (run+'d','passspawn'),(run+'e','passbrook'),(run+'f','roomglass'),
                        (run+'g','passcove'),(run+'b','passlight')):
        root,log=capture(label)
        assert 'Server shutting down' in log
        assert 'lighthud' in log and 'mastercomfig' in log
        assert '"mat_hdr_level" = "2"' in log and '"mat_fullbright" = "0"' in log
        assert '"mat_specular" = "1"' in log
        registered=poses(label,route)
        frames=[*registered,'play','wideview','mirror']
        images(root,frames)
        if route=='passages':
            assert '"fov_desired" = "90"' in log
            screens(root)
            rollout_views(root,registered)
        if route=='passgarden':daylight(root)
        if route=='passspawn':spawn_views(root)
        if route=='passbrook':pine_views(root)
        if route=='roomglass':interior_views(root)
        if route=='passcove':
            assert '"fov_desired" = "90"' in log
            perimeter_views(root,registered)
            storage_wall(root)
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
    routes=(('pinephoto','brookblu'),('glassphoto','glasshouse'),('wallphoto','patch'),
            ('stockroom','stockroom'),('lobbylink','lobbylink'),('flankband','flankacross'))
    for key,shot in routes:
        fields=cmds[shot].replace('setpos_exact ','').replace('; setang ',' ')
        target=np.fromstring(fields,sep=' ')
        target[2]+=68.
        delta=full[keys.index(key)]-target
        delta[3:]=(delta[3:]+180.)%360.-180.
        assert abs(delta).max()<.02,(key,delta)
    assert np.linalg.norm(pos['cleared'][:2]-[-710.,88.])<1.,pos['cleared']
    storage_wall(root)
    print(f'{len(routes)} gallery cameras verified in photo mode. Returned to mid in walk mode.')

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

def rollout(run):
    """Trace both upper doors in one walk, then descend and climb each stair."""
    root,log=capture(run)
    assert 'Server shutting down' in log and 'class=3' in log
    assert log.rfind('noclip OFF')>log.rfind('noclip ON')>=0,'walk mode required'
    keys=[line.partition(':')[0] for line in (ROOT/'qa/lastwalk.txt').read_text().splitlines()
          if line.strip() and not line.startswith('#')]
    images(root,keys)
    xyz=positions(log)[3:,:3]-[0.,0.,68.]
    at=dict(zip(keys,xyz,strict=True))
    for team,sign in (('red',1),('blu',-1)):
        def route(stem):
            return np.array([point for key,point in at.items()
                             if key.startswith(stem+team)])*[sign,sign,1.]
        entry=route('entry')
        x,y,z=entry.T
        assert np.ptp(x[:4])<2. and y[0]<1950. and y[1]>2024.,entry
        assert np.min(y[2:])>2128. and np.max(y[2:])<2288.,entry
        assert (abs(z[:5]-704.)<1.).all() and x[4]>2640. and x[5]>2888.,entry
        assert x[-1]>3072. and z[-1]<640.,entry
        court=route('court')
        x,y,z=court.T
        assert np.ptp(x)<2. and y[0]>1472. and (np.diff(y)<-50.).all(),court
        assert z[0]>703. and z[-1]<577. and 342.<y[-1]<445.,court
        climb=route('up')
        x,y,z=climb.T
        assert np.ptp(x)<2. and (np.diff(y)>60.).all() and y[-1]>1430.,climb
        assert z[0]<577. and (np.diff(z)>=-1.).all() and abs(z[-1]-704.)<1.,climb
        print(team,'upper door to last',entry[-1].round(1),'maple court',
              court[-1].round(1),'stair landing',climb[-1].round(1))
    assert np.linalg.norm(at['endhome'][:2]-[-710.,88.])<1.
    print('Both rollout turns and both directions on each lobby staircase verified in walk mode.')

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
    mode.add_argument('--cabinets',action='store_true')
    mode.add_argument('--interiors',action='store_true')
    mode.add_argument('--roof',action='store_true')
    mode.add_argument('--climb',action='store_true')
    mode.add_argument('--rollout',action='store_true')
    mode.add_argument('--home',action='store_true')
    ns=args.parse_args()
    if ns.demo:demo(ns.run)
    elif ns.cameras:cameras(ns.run)
    elif ns.cabinets:cabinets(ns.run)
    elif ns.interiors:interiors(ns.run)
    elif ns.roof:roof(ns.run)
    elif ns.climb:climb(ns.run)
    elif ns.rollout:rollout(ns.run)
    elif ns.home:home(ns.run)
    else:practice(ns.run)
