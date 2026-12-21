"""Build the offline before/after viewer from registered, HUD-free TF2 photos."""
import argparse
import json
from pathlib import Path
import re
import sys
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid.registration import poses
from ship import OUT,sha,deliver
from ship_mid import publish_file

SHOTS=[
    ('Lighting','flankacross','Flank recess'),
    ('Lighting','underpipes','Pipe gallery'),
    ('Lighting','stockroom','Storeroom window'),
    ('Lighting','courtturn','Lobby skylight'),
    ('Lighting','lobbylink','Planter to stairs'),
    ('Lighting','loftturn','Stair landing'),
    ('Lighting','turnwell','Upper hallway'),
    ('Lighting','flankhead','Shutter roof'),
    ('Lighting','stepsaround','Stairwell'),
    ('Lighting','pumpturn','Exit alcove'),
    ('Lighting','itspan','IT transom'),
    ('Lighting','itpipes','IT doorway'),
    ('Lighting','briefreverse','Sloped skylight'),
    ('Lighting','lockerhead','Equipment room'),
    ('Lighting','fwout','Forward spawn'),
    ('Lighting','storeturn','Storeroom corner'),
    ('Rooms','flankview','Seating bay'),
    ('Rooms','pinenear','Under the pine'),
    ('Rooms','opsnear','Side hallway'),
    ('Rooms','labnear','Plant bench'),
    ('Rooms','storeedge','Storeroom'),
    ('Rooms','courtred','Maple court'),
    ('Rooms','nichenear','Bamboo case'),
    ('Rooms','beds','Raised planter'),
    ('Rooms','lobbyband','Stair lighting'),
    ('Rooms','homeband','Painted joints'),
    ('Rooms','itband','Upper gallery'),
    ('Daylight','glasshouse','IT gardens'),
    ('Daylight','stairgarden','Stair garden'),
    ('Daylight','brookblu','Pine court'),
    ('Daylight','lobbywide','Lobby garden'),
    ('Daylight','bridgeglass','Sky bridge'),
    ('Daylight','flankgarden','Flank lounge'),
    ('Daylight','medbay','Upper landing'),
    ('Daylight','skywindow','IT window'),
    ('Daylight','patch','MID wall repair'),
    ('IT','console','Control room'),
    ('IT','readouts','Instrument panels'),
    ('IT','itturn','From the dogleg'),
    ('IT','itfloor','Lower ramp'),
    ('IT','cables','Overhead services'),
    ('IT','bankred','Under the bridge'),
    ('IT','slip','Lower exit'),
    ('IT','itslot','Above the underpass'),
    ('IT','itpanes','Bamboo clerestory'),
    ('IT','itcanopy','High window'),
    ('IT','plantwall','From the ramp'),
    ('IT','skydeck','Skylight shadows'),
    ('IT','itcross','High crossing'),
    ('IT','itguide','Return to mid'),
    ('Choke','chokeblu','The crest'),
    ('Choke','castblu','Truss shadow'),
    ('Choke','walkred','Ramp to second'),
    ('Choke','chokeguide','Turn to mid'),
    ('Choke','patchblu','Opposite wall'),
    ('Choke','patchin','Looking uphill'),
    ('Sewer','sewer','Stair hall'),
    ('Sewer','sluice','Shutter landing'),
    ('Sewer','pump','Pump room'),
    ('Sewer','medroof','Lightwell'),
    ('Sewer','stepup','Up the stairs'),
    ('Sewer','stepdown','Bamboo shadows'),
    ('Lobby','split','Split stairs'),
    ('Lobby','glassred','Planted hall'),
    ('Lobby','lobbybeam','Morning light'),
    ('Lobby','lobbyteam','From the alcove'),
    ('Lobby','office','Bamboo alcove'),
    ('Lobby','relay','Pump bay'),
    ('Lobby','courtyard','Maple from the hall'),
    ('Lobby','lowguide','Lower exit'),
    ('Lobby','lobby','From last'),
    ('Upper','underpass','Lower stairs'),
    ('Upper','upperturn','Catwalk entrance'),
    ('Upper','exittop','Upper landing'),
    ('Upper','uppersill','Rollout turn'),
    ('Upper','upperwell','Slatted roof'),
    ('Upper','cross','Balcony to last'),
    ('Flank','flank','Side shutter'),
    ('Flank','flankdoor','Long hall'),
    ('Flank','flankend','Entrance to last'),
    ('Flank','flankbay','Glazed recess'),
    ('Spawns','homered','Briefing room'),
    ('Spawns','briefblu','Process route map'),
    ('Spawns','supplyred','Supply hall'),
    ('Spawns','lockersblu','Equipment bay'),
    ('Spawns','spawnwinred','Growing room'),
    ('Spawns','exitlred','Garden exit'),
    ('Spawns','exitrblu','Second exit'),
    ('Spawns','secondred','Forward spawn'),
    ('Spawns','secinblu','Utility cabinets'),
    ('Spawns','advinred','Mid storeroom'),
    ('Points','mid','Mid courtyard'),
    ('Points','freight','Freight containers'),
    ('Points','lastcheck','Last point'),
]
JUNCTIONS={}
DETAIL_REFERENCES={}
AREA='passages'
BASELINE='passoriginal'

def baseline(suffix):
    return JUNCTIONS[suffix][0] if suffix in JUNCTIONS else BASELINE+suffix

PREVIOUS='garden09'
DETAILS={'cables','slip','castblu','walkred','relay','exittop'}
def labels(route):
    return {line.split(':',1)[0] for line in (ROOT/'qa'/(route+'.txt')).read_text().splitlines()
            if line.strip() and not line.startswith('#')}

GARDEN=labels('passgarden')
SPAWN=labels('passspawn')
BROOK=labels('passbrook')
ROOMS=labels('roomglass')
LIGHTING=labels('passcove')

def previous(suffix):
    # The lighting sweep compares the actual wall panels that were replaced.
    # Other sections keep the published v1.2.0 reference.
    if suffix in JUNCTIONS:return JUNCTIONS[suffix][1]
    return 'lightsprior' if suffix=='g' else PREVIOUS+suffix

def suffix_for(key):
    for suffix,(_,_,keys) in JUNCTIONS.items():
        if key in keys:return suffix
    if key in LIGHTING:return 'g'
    if key in ROOMS:return 'f'
    if key in BROOK:return 'e'
    if key in SPAWN:return 'd'
    if key in GARDEN:return 'c'
    if key in DETAILS:return 'b'
    return ''

def cameras():
    """Expose just the two numeric camera commands for each registered shot."""
    commands={}
    for suffix,(route,_) in ROUTES.items():
        for line in (ROOT/'qa'/(route+'.txt')).read_text().splitlines():
            if not line.strip() or line.startswith('#'):continue
            key,_,text=line.partition(':')
            if suffix_for(key)!=suffix:continue
            pose=re.search(r'(?:^|;)setpos_exact ([-.0-9 ]+);setang ([-.0-9 ]+)(?:;|$)',text)
            assert pose and all(len(v.split())==3 for v in pose.groups()),key
            assert key not in commands,key
            commands[key]='setpos_exact '+pose[1]+'; setang '+pose[2]
    return {key:commands[key] for _,key,_ in SHOTS}

ROUTES={'':('passages',36),'b':('passlight',25),'c':('passgarden',26),
        'd':('passspawn',30),'e':('passbrook',8),'f':('roomglass',28),'g':('passcove',38)}

def include_yards():
    global AREA
    if AREA=='second':return
    from second.gallery import GALLERY,SESSIONS,REVISIONS
    DETAIL_REFERENCES.update(REVISIONS)
    AREA='second'
    for suffix,(route,count,stock,prior) in SESSIONS.items():
        ROUTES[suffix]=(route,count)
        JUNCTIONS[suffix]=(stock,prior,labels(route))
    SHOTS[:0]=[shot for shot in GALLERY if shot[0]!='Rooms']
    at=next(i for i,shot in enumerate(SHOTS) if shot[0]=='Rooms')
    SHOTS[at:at]=[shot for shot in GALLERY if shot[0]=='Rooms']

def page():
    data=json.dumps(SHOTS,ensure_ascii=False,separators=(',',':'))
    html=Path(__file__).with_name('gallery.html').read_text(encoding='utf8')
    if AREA=='second':
        html=html.replace('>Corridors</b>','>Second &amp; corridors</b>')
    html=html.replace('>Flank recess</h1>','>'+SHOTS[0][2]+'</h1>')
    html=html.replace('/*__REVISIONS__*/[]',json.dumps(sorted(DETAIL_REFERENCES)))
    return html.replace('/*__SHOTS__*/[]',data).replace('/*__CAMERAS__*/{}',json.dumps(cameras()))

def stage(run):
    assert re.fullmatch('[a-z0-9_]+',run)
    count=0
    delta=0.
    assert DETAIL_REFERENCES.keys()<={key for _,key,_ in SHOTS}
    for suffix,(route,n) in ROUTES.items():
        old=poses(baseline(suffix),route)
        prior=poses(previous(suffix),route)
        new=poses(run+suffix,route)
        assert old.keys()==prior.keys()==new.keys() and len(old)==n
        count+=len(old)
        delta=max([delta]+[float(abs(old[k]-new[k]).max()) for k in old])
        delta=max([delta]+[float(abs(prior[k]-new[k]).max()) for k in old])
        for _,k,_ in SHOTS:
            if suffix!=suffix_for(k):continue
            assert k in old,k
            if k in DETAIL_REFERENCES:
                detail=poses(DETAIL_REFERENCES[k],route)
                delta=max(delta,float(abs(detail[k]-new[k]).max()))
    assert delta<.002,delta
    root=ROOT/'build'/AREA/'review'/run
    photos=root/'passages'
    photos.mkdir(parents=True,exist_ok=True)
    assert len({key for _,key,_ in SHOTS})==len(SHOTS)
    for group,key,name in SHOTS:
        assert re.fullmatch('[a-z0-9]+',key)
        group_suffix=suffix_for(key)
        reference=DETAIL_REFERENCES.get(key,previous(group_suffix))
        for src,suffix in ((baseline(group_suffix),'_stock'),
                           (reference,'_before'),(run+group_suffix,'')):
            png=ROOT/'qa'/src/(key+'.png')
            dst=photos/(key+suffix+'.png')
            with Image.open(png) as image:
                assert image.size==(2560,1440) and image.format=='PNG'
                image.verify()
            if dst.exists():assert sha(png)==sha(dst)
            else:deliver(png,dst)
    (root/'Corridors.html').write_text(page(),encoding='utf8')
    print(f'{count} verified camera triplets. Maximum registration difference {delta:.5f}.')
    print(f'{len(SHOTS)} matched comparisons in {root}')
    return root

def publish(root):
    # The playable package and its earlier mid viewer retain their own files.
    profile=OUT/'Greenline Mid'
    assert profile.resolve()==profile and (profile/'Compare.html').is_file()
    assert sha(profile/'tf/maps/cp_process_f12.bsp')==sha(ROOT/'build'/AREA/'packed/cp_process_f12.bsp')
    target=profile/'passages'
    assert target.resolve()==target
    target.mkdir(exist_ok=True)
    files=list(sorted((root/'passages').glob('*.png')))+[root/'Corridors.html']
    assert len(files)==3*len(SHOTS)+1
    for src in files:
        dest=profile/src.relative_to(root)
        assert dest.resolve()==dest
        if not dest.exists() or sha(dest)!=sha(src):publish_file(src,dest)
        assert sha(src)==sha(dest)
    print('Local viewer installed',profile/'Corridors.html')

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('run')
    args.add_argument('--install',action='store_true')
    args.add_argument('--second',action='store_true')
    ns=args.parse_args()
    if ns.second:include_yards()
    root=stage(ns.run)
    if ns.install:publish(root)
