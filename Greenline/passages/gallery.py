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
    ('Daylight','glasshouse','IT gardens'),
    ('Daylight','stairgarden','Stair garden'),
    ('Daylight','brookblu','Pine court'),
    ('Daylight','lobbywide','Lobby garden'),
    ('Daylight','bridgeglass','Sky bridge'),
    ('Daylight','flankgarden','Skyline garden'),
    ('Daylight','medbay','Upper landing'),
    ('Daylight','skywindow','Control room window'),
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
    ('Lobby','courtyard','Garden window'),
    ('Lobby','lowguide','Lower exit'),
    ('Lobby','lobby','From last'),
    ('Upper','underpass','Lower stairs'),
    ('Upper','upperturn','Catwalk entrance'),
    ('Upper','exittop','Upper landing'),
    ('Upper','uppersill','Upper passage'),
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
    ('Spawns','spawnwinred','Pool garden'),
    ('Spawns','exitlred','Garden exit'),
    ('Spawns','exitrblu','Second exit'),
    ('Spawns','secondred','Forward spawn'),
    ('Spawns','secinblu','Utility cabinets'),
    ('Spawns','advinred','Mid store room'),
    ('Points','mid','Mid courtyard'),
    ('Points','freight','Freight containers'),
    ('Points','lastcheck','Last point'),
]
BASELINE='passoriginal'
PREVIOUS='pass09'
DETAILS={'cables','slip','castblu','walkred','relay','exittop'}
def labels(route):
    return {line.split(':',1)[0] for line in (ROOT/'qa'/(route+'.txt')).read_text().splitlines()
            if line.strip() and not line.startswith('#')}

GARDEN=labels('passgarden')
SPAWN=labels('passspawn')
BROOK=labels('passbrook')

def suffix_for(key):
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
        'd':('passspawn',30),'e':('passbrook',8)}

def page():
    data=json.dumps(SHOTS,ensure_ascii=False,separators=(',',':'))
    html=Path(__file__).with_name('gallery.html').read_text(encoding='utf8')
    return html.replace('/*__SHOTS__*/[]',data).replace('/*__CAMERAS__*/{}',json.dumps(cameras()))

def stage(run):
    assert re.fullmatch('[a-z0-9_]+',run)
    count=0
    delta=0.
    for suffix,(route,n) in ROUTES.items():
        old=poses(BASELINE+suffix,route)
        prior=poses(PREVIOUS+suffix,route)
        new=poses(run+suffix,route)
        assert old.keys()==prior.keys()==new.keys() and len(old)==n
        count+=len(old)
        delta=max([delta]+[float(abs(old[k]-new[k]).max()) for k in old])
        delta=max([delta]+[float(abs(prior[k]-new[k]).max()) for k in old])
        for _,k,_ in SHOTS:
            if suffix==suffix_for(k):assert k in old,k
    assert delta<.002,delta
    root=ROOT/'build/passages/review'/run
    photos=root/'passages'
    photos.mkdir(parents=True,exist_ok=True)
    assert len({key for _,key,_ in SHOTS})==len(SHOTS)
    for group,key,name in SHOTS:
        assert re.fullmatch('[a-z0-9]+',key)
        for src,suffix in ((BASELINE,'_stock'),(PREVIOUS,'_before'),(run,'')):
            src+=suffix_for(key)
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
    assert sha(profile/'tf/maps/cp_process_f12.bsp')==sha(ROOT/'build/passages/packed/cp_process_f12.bsp')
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
    ns=args.parse_args()
    root=stage(ns.run)
    if ns.install:publish(root)
