"""Package registered in-game TF2 captures as a static offline or Pages site.

The export includes only photo pairs/triples and two numeric camera commands.
It never copies files from a user's TF2 profile or recorded matches.
"""
from pathlib import Path
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re
import subprocess
import sys
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid.registration import poses
from passages.gallery import cameras, SHOTS, stage

SITE=ROOT.parent/'site'
AREA={'glasshouse':'IT','stairgarden':'Sewer','brookblu':'IT','lobbywide':'Lobby',
      'bridgeglass':'IT','flankgarden':'Flank','medbay':'Sewer','skywindow':'IT',
      'patch':'Choke','mid':'Mid','freight':'Mid','lastcheck':'Last'}
LABELS={'patch':'MID sign','patchblu':'BLU approach','glasshouse':'IT gardens',
        'lastcheck':'Last atrium','mid':'Mid courtyard','homered':'RED briefing room',
        'briefblu':'BLU route map','itpanes':'Bamboo windows','split':'Split stairs',
        'bridgeglass':'Sky bridge','glassred':'Planted hall','chokeblu':'BLU crest'}
def encode(item):
    source,output,width,quality=item
    with Image.open(source) as im:
        assert im.format=='PNG' and im.size in ((2560,1440),(1600,900)),source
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

def courtyard_pairs():
    """Use the verified mid release for the additional courtyard close-ups."""
    titles={'midmirror':'Opposite courtyard','south':'South lawn','north':'Tree line',
            'capture':'Capture pad','bluhut':'Garden window','glazing':'Glass walkway',
            'bamboo':'Corner garden'}
    current=poses('mid15','midreview')
    # Stock used the profile's own overview camera for the first image.
    # The eight remaining views were then recorded in route order.
    rows=(ROOT/'qa/midcompare.txt').read_text().splitlines()[1:]
    log=(ROOT/'qa/midoriginal/console.log').read_text(encoding='utf8',errors='replace')
    samples=re.findall(r'^setpos (.+);setang (.+)$',log,re.M)[3:]
    assert len(rows)==len(samples)==8
    for row,sample in zip(rows,samples):
        key,text=row.split(':',1)
        if key not in titles:continue
        xyz=[float(v) for v in ' '.join(sample).split()]
        assert len(xyz)==6 and max(abs(current[key]-xyz))<.002,key
        yield key,titles[key],text.replace(';','; '),[
            ROOT/'qa'/r/(key+'.png') for r in ('mid15','midoriginal')]

def release_pairs():
    """Additional shots using the native 1600px stock capture set."""
    qa=ROOT/'qa'
    current=poses('mid15','midreview')
    log=(qa/'midstock/console.log').read_text(encoding='utf8',errors='replace')
    readings=re.findall(r'^setpos (.+);setang (.+)$',log,re.M)
    samples=[[float(v) for v in ' '.join(s).split()] for s in readings]
    commands=dict(line.split(':',1) for line in (qa/'midreview.txt').read_text().splitlines()
                  if line and not line.startswith('#'))
    for key,title in [('skyline','City skyline'),('atrium','Observatory glass'),
                      ('garden','Rock garden'),('bridge','Freight crossing'),
                      ('lastcheck','Capture point')]:
        assert min(max(abs(current[key]-s)) for s in samples[3:])<.002,key
        frames=[qa/run/(key+'.png') for run in ('mid15','midstock')]
        last=key=='lastcheck'
        yield ('front' if last else key),('Last' if last else 'Mid'),title,commands[key].replace(';','; '),frames
    # The published Last mirror shot used the BLU preset from gl_practice.
    # Check the earlier stock console record against that preset's eye.
    expected=[-2920.,-848.,644.03,.956,-143.998,0.]
    assert max(abs(a-b) for a,b in zip(samples[2],expected))<.002
    cfg=(ROOT/'config/tf/cfg/gl_practice.cfg').read_text()
    cmd='setpos_exact -2920 -848 576.03; setang 0.96 -144 0'
    assert cmd in cfg
    yield 'blulast','Last','BLU approach',cmd,[qa/'polished/mirror.png',qa/'midstock/mirror.png']

def build(run):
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
                assert width==2560 or (suffix=='-stock' and width==1600)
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
    for key,title,cmd,paths in courtyard_pairs():
        photo(key,'Mid',title,cmd,paths)
    for row in release_pairs():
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
    options=args.parse_args()
    assert re.fullmatch('[a-z0-9_]+',options.run)
    build(options.run)
