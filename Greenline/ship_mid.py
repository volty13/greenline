"""Assemble the private Greenline Mid profile without touching the old package."""
import argparse
from pathlib import Path
import re
import sys
import tempfile
import uuid

ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from ship import OUT,ORIG,GAME,OUTPUT,SOURCE,compare,deliver,sha,clean_check,VMap
from profile_build import install
from mid import compare as gallery,registration
from mid.verify import verify
from PIL import Image

def build_directory(parent,prefix):
    # Python's mkdtemp sets a creator-only ACL on Windows. The desktop
    # user needs to be able to read a saved BSP and the launcher artwork.
    path=parent/(prefix+uuid.uuid4().hex[:12])
    path.mkdir()
    return path

def publish_file(source,target):
    # A renamed file retains its old permissions on the same NTFS volume.
    # Create the new file in the destination so it inherits the correct ACL.
    staged=target.with_name('.'+target.name+'.'+uuid.uuid4().hex[:12]+'.partial')
    assert not staged.exists()
    try:
        deliver(source,staged)
        staged.replace(target)
    finally:
        staged.unlink(missing_ok=True)

def copy_views(run,dest):
    assert re.fullmatch('[a-z0-9_]+',run) and (ROOT/'qa'/run).is_dir()
    registration.verify(run,gallery.RECENT)
    dest.mkdir(parents=True,exist_ok=False)
    current={x[0] for x in [*gallery.MAP,*gallery.FIXES,*gallery.RECENT]}|{
        'backdrop','play','lastcheck','pad','centerblue','outboard','stacks'}
    for key in sorted(current):
        deliver(ROOT/'qa'/run/(key+'.png'),dest/(key+'.png'))
    for key,_,_ in gallery.MAP:
        deliver(ROOT/'qa/midoriginal'/(key+'.png'),dest/(key+'_stock.png'))
    for key,_,_,oldrun in gallery.FIXES:
        deliver(ROOT/'qa'/oldrun/(key+'.png'),dest/(key+'_before.png'))
    for key,_,_,oldrun in gallery.RECENT:
        deliver(ROOT/'qa'/oldrun/(key+'.png'),dest/(key+'_prior.png'))
        with Image.open(dest/(key+'.png')) as new, Image.open(dest/(key+'_prior.png')) as old:
            assert new.size==old.size==(2560,1440),key
    for f in dest.glob('*.png'):
        with Image.open(f) as im:
            assert abs(im.width*9-im.height*16)<20 and im.width>=1600,f.name
            im.verify()
    (dest.parent/'Compare.html').write_text(gallery.page(),encoding='utf-8')
    return current

def install_update(staging,profile,run,*,map_only=False):
    """Keep local settings, clips, HUD, launch shortcut and logs in place."""
    assert profile==OUT/'Greenline Mid' and profile.resolve()==profile
    assert profile.is_dir() and (profile/'tf/maps/cp_process_f12.bsp').is_file()
    assert 'GLMidPhoto' in (profile/'tf/scripts/vscripts/mapspawn.nut').read_text()
    selections=[Path('tf/maps/cp_process_f12.bsp')]
    if not map_only:
        selections.extend([Path('Greenline.exe'),Path('Quick start.md')])
        selections.extend(sorted(path.relative_to(staging) for path in (staging/'views').glob('*.png')))
        selections.append(Path('Compare.html'))
    changed=[]
    keep=ROOT/'build/mid/prior'
    keep.mkdir(parents=True,exist_ok=True)
    backup=build_directory(keep,run+'_')
    for rel in selections:
        old=profile/rel
        fresh=staging/rel
        assert old.resolve()==old and fresh.resolve()==fresh
        assert old.parent.is_dir() and fresh.is_file()
        if old.exists():
            if sha(old)==sha(fresh):continue
            saved=backup/rel
            saved.parent.mkdir(parents=True,exist_ok=True)
            deliver(old,saved)
        changed.append((rel,sha(fresh)))
    done=[]
    try:
        for rel,digest in changed:
            target=profile/rel
            previous=backup/rel
            if previous.exists():
                assert target.is_file() and sha(target)==sha(previous)
            else:
                assert not target.exists()
            publish_file(staging/rel,target)
            done.append(rel)
            assert sha(target)==digest
    except BaseException:
        for rel in reversed(done):
            if (backup/rel).exists():
                publish_file(backup/rel,profile/rel)
            else:
                # This file was introduced by this attempt. Move it out
                # of the live folder, keeping the copy for inspection.
                (profile/rel).replace(staging/rel)
        raise
    print('Updated',len(changed),'file.' if len(changed)==1 else 'files.',
          'Preserved previous assets in',backup)

def assemble(run,update=False,map_only=False,passages=False,second=False):
    assert re.fullmatch('[a-z0-9_]+',run)
    profile=OUT/'Greenline Mid'
    assert profile.resolve()==profile and profile.is_dir()==update
    if update:
        # This folder is disposable. Only copies created under the playable
        # profile and the accessible backup directory survive publication.
        with tempfile.TemporaryDirectory(prefix='stage_'+run+'_',dir=ROOT/'build') as path:
            prepare(run,profile,Path(path),update,map_only,passages,second)
    else:
        assert not (passages or second)
        prepare(run,profile,profile,update,map_only)

def prepare(run,profile,dst,update,map_only,passages=False,second=False):
    assert sha(ORIG)==GAME
    source,output=SOURCE,OUTPUT
    if second:
        assert update and map_only and not passages
        from yards import CURRENT,PACKED
        from second.verify import verify as check_yards
        source,output=CURRENT,PACKED
        check_yards(output)
    elif passages:
        assert update and map_only
        from corridors import CURRENT,PACKED
        from passages.verify import verify as check_passages
        source,output=CURRENT,PACKED
        check_passages(output)
    else:
        verify(OUTPUT,OUT/'Greenline/tf/maps/cp_process_f12.bsp')
    compare(VMap(source),VMap(output))
    if map_only:
        assert update
        rel=Path('tf/maps/cp_process_f12.bsp')
        (dst/rel.parent).mkdir(parents=True)
        deliver(output,dst/rel)
        install_update(dst,profile,run,map_only=True)
        assert sha(profile/rel)==sha(output)
        print('Installed BSP SHA-256:',sha(profile/rel))
        return
    assert sha(ROOT/'qa'/run/'mid.png')==sha(ROOT/'launcher/assets/mid.png')
    views=copy_views(run,dst/'views')
    install(dst/'tf',mid=True)
    deliver(OUTPUT,dst/'tf/maps/cp_process_f12.bsp')
    deliver(ROOT/'launcher/target/release/Greenline.exe',dst/'Greenline.exe')
    deliver(ROOT/'mid/Quick start.md',dst/'Quick start.md')
    clean_check(dst,views=views)
    assert 'gl_court_a' in (dst/'tf/cfg/gl_red.cfg').read_text()
    assert 'gl_court_b' in (dst/'tf/cfg/gl_blue.cfg').read_text()
    assert 'GLMidPhoto' in (dst/'tf/scripts/vscripts/mapspawn.nut').read_text()
    assert len(list((dst/'tf').rglob('*.bsp')))==1
    if update:
        install_update(dst,profile,run)
        dst=profile
    print(dst,round(sum(f.stat().st_size for f in dst.rglob('*') if f.is_file())/2**20,2),'MiB')
    print('Local BSP SHA-256:',sha(OUTPUT))

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('run')
    options=args.add_mutually_exclusive_group()
    options.add_argument('--viewer-test',action='store_true')
    options.add_argument('--update',action='store_true')
    options.add_argument('--update-map',action='store_true',help='Replace only the playable BSP, retaining a backup')
    options.add_argument('--passages',action='store_true',help='Install just the verified corridor BSP and back up the playable map')
    options.add_argument('--second',action='store_true',help='Install the verified second-yard BSP and retain the prior map')
    ns=args.parse_args()
    if ns.viewer_test:
        dst=ROOT/'build'/('proof_'+ns.run+'_qhd')
        copy_views(ns.run,dst/'views')
        print('Viewer ready',dst)
    else:
        map_only=ns.update_map or ns.passages or ns.second
        assemble(ns.run,update=ns.update or map_only,map_only=map_only,
                 passages=ns.passages,second=ns.second)
