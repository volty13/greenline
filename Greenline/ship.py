"""Assemble a clean private install using only packaged inputs and approved views."""
from pathlib import Path
import sys
HERE=Path(__file__).parent.resolve()
sys.path.insert(0,str(HERE))
import hashlib,shutil,argparse,re
from source_map import ORIG
from profile_build import install
from packsize.pack import compare,OUTPUT,SOURCE,VMap
from PIL import Image

OUT=HERE.parent/'outputs'
VIEWS=('concept','play','corner','supply','under','front','booth','low','mirror','right')
REPAIRS=('topwall','framed','turnexit','lime','upperroom','garage')
VPK='cdabc8251864a1ab2ef7f7ffed1b44f52810956e476d62183b8d7e3e960d8650'
GAME='cebe58a8014d26498b4a7eee49f6ed33372aa115131488d96b2ca8364d2a64f9'
def sha(f):
    with f.open('rb') as r:return hashlib.file_digest(r,'sha256').hexdigest()
def deliver(source,dest):
    assert not dest.exists()
    shutil.copyfile(source,dest)
    assert sha(source)==sha(dest)
def reviewed_files(test,repairs):
    """Files shared by a new profile and an in-place visual update."""
    for run in (test,repairs):
        assert re.fullmatch('[a-z0-9_]+',run)
    frames=HERE/'qa'/test
    fixes=HERE/'qa'/repairs
    assert sha(frames/'concept.png')==sha(HERE/'launcher/assets/cover.png')
    for key in VIEWS:
        yield frames/(key+'.png'),Path('views')/(key+'.png')
    for key in REPAIRS:
        original=HERE/'qa'/('prior' if key=='upperroom' else 'former')/(key+'.png')
        with Image.open(original) as pre,Image.open(fixes/(key+'.png')) as post:
            assert pre.size==post.size==(1600,900),key
            pre.verify()
            post.verify()
        yield original,Path('views')/(key+'_before.png')
        yield fixes/(key+'.png'),Path('views')/(key+'.png')
    yield HERE/'qa/r09/front.png',Path('views/previous.png')
    for f in ('Compare.html','Quick start.md'):
        yield HERE/'proof'/f,Path(f)
    yield OUTPUT,Path('tf/maps/cp_process_f12.bsp')
    yield HERE/'launcher/target/release/Greenline.exe',Path('Greenline.exe')
def clean_check(root):
    d=root/'tf'
    assert sha(d/'maps/cp_process_f12.bsp')==sha(OUTPUT)
    assert sha(root/'Greenline.exe')==sha(HERE/'launcher/target/release/Greenline.exe')
    assert sha(d/'custom/mastercomfig-base.vpk')==VPK
    assert 'preset=ultra' in (d/'cfg/overrides/setup_hook.cfg').read_text()
    assert 'exec gl_mode' in (d/'cfg/overrides/autoexec.cfg').read_text()
    assert (d/'cfg/gl_mode.cfg').read_text().strip()=='exec gl_practice'
    assert not any(term in (d/'scripts/vscripts/mapspawn.nut').read_text().lower() for term in ('startmovie','quit','+forward','join_class scout','endmovie'))
    assert not any(f.suffix.lower() in ('.dem','.tga','.vdm','.log','.cache') for f in d.rglob('*'))
    hud=d/'custom/lighthud'
    files=[f for f in hud.rglob('*') if f.is_file()]
    assert len(files)==233,len(files)
    for f in files:assert sha(f)==sha(HERE/'config/upstream/light'/f.relative_to(hud))
    for k in (*VIEWS,'previous'):
        with Image.open(root/'views'/(k+'.png')) as image:
            assert image.width>=1920 and image.height*16==image.width*9
            image.verify()
    for f in ['Original-Last.png','02-Greenline-Last.png']:
        assert (OUT/'Process concepts'/f).is_file()
    assert sha(ORIG)==GAME
    print('Verified',len(files),'HUD resources, Ultra, executable, private starting profile, map and all views')
def ship(test,folder,repairs):
    assert re.fullmatch('[a-z0-9_]+',test)
    assert re.fullmatch('Greenline(?: [0-9]+)?',folder)
    assert sha(ORIG)==GAME
    root=OUT/folder
    assert root.resolve().parent==OUT and not root.exists(),'Use a new local destination'
    files=list(reviewed_files(test,repairs))
    compare(VMap(SOURCE),VMap(OUTPUT))
    (root/'views').mkdir(parents=True)
    install(root/'tf')
    for src,rel in files:deliver(src,root/rel)
    clean_check(root)
    print(root,round(sum(f.stat().st_size for f in root.rglob('*') if f.is_file())/2**20,2),'MiB')
    print('Local BSP SHA-256:',sha(OUTPUT))
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('capture_run')
    a.add_argument('--folder',default='Greenline')
    a.add_argument('--repairs',default='details',help='1600x900 matched camera route')
    args=a.parse_args()
    ship(args.capture_run,args.folder,args.repairs)

