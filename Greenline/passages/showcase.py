"""Package registered in-game TF2 captures as a static offline or Pages site.

The export includes only photo pairs/triples and two numeric camera commands.
It never copies files from a user's TF2 profile or recorded matches.
"""
from pathlib import Path
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid.registration import poses
from passages.gallery import cameras, include_yards, SHOTS, stage

SITE=ROOT.parent/'site'
# Group views by the route a player would use, including the close-ups from
# the indoor lighting and window surveys.
AREAS = {
    'Mid': 'mid freight',
    'Last': 'lastcheck fitexitred',
    'IT': 'glasshouse brookblu bridgeglass skywindow itspan itpipes pinenear opsnear fitendblu itband',
    'Choke': 'patch',
    'Sewer': 'stairgarden medbay underpipes stepsaround pumpturn',
    'Lobby': 'lobbywide courtturn lobbylink loftturn fitlobbyblu courtred nichenear beds lobbyband',
    'Upper': 'turnwell',
    'Flank': 'flankgarden flankacross flankhead flankview',
    'Spawns': ('briefreverse lockerhead fwout stockroom storeturn drumroom drumred fitwatchred '
               'fitbriefred fitforwardred labnear storeedge homeband'),
}
AREA = {key: area for area, keys in AREAS.items() for key in keys.split()}
LABELS = {'readouts': 'Bamboo Glass consoles', 'patch': 'MID sign', 'patchblu': 'BLU approach', 'glasshouse': 'IT gardens',
          'lastcheck': 'Last atrium', 'mid': 'Mid courtyard', 'homered': 'RED briefing room',
          'briefblu': 'BLU world chart', 'itpanes': 'Bamboo windows', 'split': 'Split stairs',
          'bridgeglass': 'Sky bridge', 'glassred': 'Planted hall', 'chokeblu': 'BLU crest',
          'opsnear': 'Hall beyond IT', 'fitexitred': 'Exit to lobby',
          'fitendblu': 'BLU gallery lights', 'fitwatchred': 'Observation desks'}
EXTRA = {
    'midmirror': 'Opposite courtyard', 'south': 'South lawn', 'north': 'Tree line',
    'capture': 'Capture pad', 'bluhut': 'Garden window', 'glazing': 'Glass walkway',
    'bamboo': 'Corner garden', 'skyline': 'City skyline', 'atrium': 'Observatory glass',
    'garden': 'Rock garden', 'bridge': 'Freight crossing', 'front': 'Capture point',
    'blulast': 'BLU approach',
}


def encode(item):
    source,output,width,quality=item
    with Image.open(source) as im:
        assert im.format=='PNG' and im.size==(2560,1440),source
        native=im.width
        assert width<=native,(source,width)
        im.verify()
    size=width,width*9//16
    if output.is_file() and output.stat().st_mtime_ns>=max(
            source.stat().st_mtime_ns,Path(__file__).stat().st_mtime_ns):
        with Image.open(output) as im:
            if im.size==size and im.format=='WEBP':
                im.load()
                return
    temp=output.with_suffix('.partial.webp')
    args=['ffmpeg','-hide_banner','-v','error','-nostdin','-y','-threads','1',
          '-i',str(source),'-map_metadata','-1','-frames:v','1']
    if width!=native:
        args+=['-vf',f'scale={width}:-2:flags=lanczos']
    subprocess.run(args+['-threads','1','-c:v','libwebp','-q:v',str(quality),
                   '-compression_level','5','-pix_fmt','yuv420p',str(temp)],check=True)
    with Image.open(temp) as im:
        assert im.size==size and im.format=='WEBP'
        im.load()
    temp.replace(output)

def showcase_pairs(run, stock):
    """Keep the original gallery links with new matched captures on both maps."""
    current = poses(run + 'x', 'showcase')
    reference = poses(stock, 'showcase')
    assert current.keys() == reference.keys() == EXTRA.keys()
    for line in (ROOT / 'qa/showcase.txt').read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        key, command = line.split(':', 1)
        assert max(abs(current[key] - reference[key])) < .002, key
        cmd = command[command.index('setpos_exact '):].replace(';', '; ')
        area = 'Last' if key in ('front', 'blulast') else 'Mid'
        yield key, area, EXTRA[key], cmd, [ROOT / 'qa' / name / (key + '.png')
                                          for name in (run + 'x', stock)]


# The practice clean view hides prop_dynamic bases and their holograms.
# Keep the same switch for each location on both sides of a comparison.
POINT_VIEWS = {'padredlast','padredsecond','padmid','padblusecond','padblulast'}


def camera_route(rows):
    """Replay the published poses, including camera IDs retired from newer QA routes."""
    lines = ['# All public Greenline cameras at 2560x1440. Use a Soldier.']
    number = r' -?(?:[0-9]*\.)?[0-9]+'
    assert rows and len({row['id'] for row in rows}) == len(rows)
    models = False
    for i, row in enumerate(rows):
        key, cmd = row['id'], row['camera']
        assert re.fullmatch('[a-z0-9]+', key)
        assert re.fullmatch('setpos_exact' + number*3 + '; setang' + number*3, cmd)
        live = key in POINT_VIEWS
        if live != models:
            switch = f';r_drawothermodels {int(live)};r_shadows {int(live)}'
        else:
            switch = ''
        prefix = 'r_shadows 0;' if not i and not live else ''
        lines.append(key + ':' + prefix + cmd.replace('; ', ';') + switch)
        models = live
    return '\n'.join(lines) + '\n'


def export_current(run, rows):
    """Only update the Greenline side. Stock and historical references stay intact."""
    from passages.check_play import capture, images
    from ship_mid import publish_file
    folder, log = capture(run)
    assert 'Server shutting down' in log and 'class=3' in log and 'preset=ultra' in log
    assert (folder / 'cameras.txt').read_text() == camera_route(rows)
    frames = poses(run, run + '/cameras')
    images(folder, frames)
    include_yards()
    titles = {key: LABELS.get(key, title) for _, key, title in SHOTS}
    covers = {'glazing':'walkway', 'spiregate':'second', 'readouts':'it', 'fitbriefred':'briefing'}
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as stage:
        stage = Path(stage)
        for name in ('shots', 'thumbs', 'v2'):
            (stage/name).mkdir()
        jobs = []
        for row in rows:
            key = row['id']
            row['title'] = titles.get(key, row['title'])
            source = folder/(key + '.png')
            for name, width, quality in [('shots', 2560, 92), ('thumbs', 768, 84)]:
                jobs.append((source, stage/name/(key+'.webp'), width, quality))
            if key in covers:
                shutil.copyfile(source, stage/'v2'/(covers[key]+'.png'))
        with ThreadPoolExecutor(3) as pool:
            for n, _ in enumerate(pool.map(encode, jobs), 1):
                if n % 50 == 0:
                    print(n, 'of', len(jobs), flush=True)
        # A move from a private temporary directory would retain its
        # creator-only permissions and break the offline viewer on Windows.
        for file in stage.glob('*/*'):
            publish_file(file, SITE/file.relative_to(stage))
    data = json.dumps(rows, indent=2, ensure_ascii=False)
    (SITE/'photos.js').write_text('const PHOTOS = ' + data + ';\n', encoding='utf8')
    print(len(frames), 'registered Greenline photos refreshed')


def refresh(run):
    """Capture the exact published BSP into a new private session."""
    from profile_build import RELEASES
    def digest(path):
        with path.open('rb') as src:
            return hashlib.file_digest(src, 'sha256').hexdigest()
    bsp = 'cp_process_f12.bsp'
    release = digest(ROOT/'build/second/packed'/bsp)
    assert '/releases/download/' + RELEASES[release] + '/' + bsp in (SITE/'index.html').read_text(encoding='utf8')
    data = (SITE/'photos.js').read_text(encoding='utf8')
    rows = json.loads(data.removeprefix('const PHOTOS = ').strip().removesuffix(';'))
    route = camera_route(rows)
    folder = ROOT/'qa'/run
    folder.mkdir()
    (folder/'cameras.txt').write_text(route, encoding='utf8')
    subprocess.run([sys.executable, '-B', 'check_session.py', run, '--route', run+'/cameras',
                    '--mid-profile', '--width', '2560', '--second', '--packed'], cwd=ROOT, check=True)
    assert digest(ROOT/'build/tf/maps'/bsp) == release
    export_current(run, rows)


def build(run, stock):
    include_yards()
    original=stage(run)/'passages'
    commands=cameras()
    jobs=[]
    records=[]
    (SITE/'shots').mkdir(parents=True,exist_ok=True)
    (SITE/'thumbs').mkdir(exist_ok=True)
    def photo(key,area,title,cmd,paths):
        assert re.fullmatch('[a-z0-9]+',key)
        assert re.fullmatch(r'setpos_exact [-.0-9 ]+; setang [-.0-9 ]+',cmd)
        assert all(len(s.split())==4 for s in cmd.split(';'))
        for source,suffix in zip(paths,('','-stock','-previous')):
            with Image.open(source) as image:
                width=image.width
                assert width==2560
            jobs.append((source,SITE/'shots'/(key+suffix+'.webp'),width,92))
        jobs.append((paths[0],SITE/'thumbs'/(key+'.webp'),768,84))
        records.append(dict(id=key,area=area,title=title,camera=cmd,previous=len(paths)==3))
    current=poses(run,'passages')
    earlier={'mid':('mid09','mid'),'freight':('freight09','midfreight')}
    for group,key,name in SHOTS:
        paths=[original/(key+suffix+'.png') for suffix in ('','_stock','_before')]
        if key in earlier:
            prior,route=earlier[key]
            assert max(abs(current[key]-poses(prior,route)[key]))<.002,key
            paths[2]=ROOT/'qa'/prior/(key+'.png')
        elif key=='lastcheck':
            paths.pop()  # Last was already finished in the previous corridor build.
        photo(key,AREA.get(key,group),LABELS.get(key,name),commands[key],paths)
    for row in showcase_pairs(run, stock):
        photo(*row)
    assert len({row['id'] for row in records})==len(records)
    assert len({p for _,p,_,_ in jobs})==len(jobs)
    with ThreadPoolExecutor(3) as pool:
        for n,_ in enumerate(pool.map(encode,jobs),1):
            if n%50==0:print(n,'of',len(jobs),flush=True)
    manifest=json.dumps(records,indent=2,ensure_ascii=False)
    (SITE/'photos.js').write_text('const PHOTOS = '+manifest+';\n',encoding='utf8')
    expected={dest for _,dest,_,_ in jobs}
    assert set(SITE.glob('*/*.webp'))==expected,'Unexpected images in public folder'
    print(len(records),'camera positions',len(jobs),'files',sum(p.stat().st_size for p in expected),'bytes')

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('run')
    mode=args.add_mutually_exclusive_group(required=True)
    mode.add_argument('--stock', help='Stock capture from the showcase route')
    mode.add_argument('--refresh', action='store_true', help='Recapture all published cameras on the release BSP in offline TF2')
    options=args.parse_args()
    assert re.fullmatch('[a-z0-9_]+',options.run)
    assert re.fullmatch('[a-z0-9_]+',options.stock)
    if options.refresh:
        refresh(options.run)
    else:
        build(options.run, options.stock)
