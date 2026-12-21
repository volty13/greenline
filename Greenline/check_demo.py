"""Replay a supplied local Process demo using the same cue structure as the Rust launcher."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent.resolve()))
from check_session import *
from source_map import DEMO
def test_demo(args):
    preflight()
    assert re.fullmatch('[a-z0-9_]+',args.name)
    second=getattr(args,'second',False)
    assert sum([args.baseline,args.passages,second])<=1
    dst=install(HERE/'build/tf',mid=args.passages or second)
    folder=HERE/'qa'/args.name
    folder.mkdir(exist_ok=True,parents=True)
    (dst/'demos').mkdir(exist_ok=True)
    log=dst/'console.log'
    if log.exists():log.replace(folder/'previous.log')
    recording=DEMO.with_name('rec_2026-10-04_21-21-39.dem') if args.october else DEMO
    assert recording.exists()
    source=HERE/('packsize' if args.packed else 'build')
    if args.passages or second:
        source=HERE/'build'/('second' if second else 'passages')
        if args.packed:source=source/'packed'
    shutil.copyfile(ORIG if args.baseline else source/'cp_process_f12.bsp',dst/'maps/cp_process_f12.bsp')
    cfg=dst/'cfg'
    (cfg/'gl_mode.cfg').write_text('exec gl_view\n')
    # Match the Rust launcher's fixed modes as well as testing switches
    # inside a recording. In fixed modes the three images are time samples.
    view=getattr(args,'view','cycle')
    players=int(view in ('frag','full'))
    hud=int(view=='full')
    (cfg/'gl_view.cfg').write_text(
        f'con_enable 1\nsv_cheats 1\ncl_drawhud {hud}\nr_drawothermodels {players}\n'
        f'r_drawviewmodel {hud}\nr_shadows {players}\n'
        'bind "F6" "demoui"\nbind "F7" "demo_togglepause"\n'
        'bind "F8" "toggle cl_drawhud 0 1"\nbind "F9" "toggle r_drawviewmodel 0 1"\n'
        'bind "F10" "toggleconsole"\n',encoding='ascii')
    (cfg/'gl_demo.cfg').write_text('exec gl_view\nplaydemo demos/'+recording.stem+'\n')
    cue=dst/'demos'/(recording.stem+'.vdm')
    tick=args.tick
    entries=[]
    def add(t,cmd,key='commands',factory='PlayCommands'):
        j=len(entries)+1
        entries.append(f'{j}\n{{\n factory "{factory}"\n name "Greenline{j}"\n starttick "{t}"\n {key} "{cmd}"\n}}\n')
    add(15,'exec gl_view; demo_timescale 6')
    add(65,tick-470,'skiptotick','SkipAhead')
    add(tick-165,'demo_timescale 1; exec gl_view; hideconsole; gameui_hide; echo GREENLINE_DEMO_READY')
    if args.passages or second:
        add(tick-86,'r_drawbeams')
        add(tick-77,'r_drawsprites')
    add(tick-48,'engine_no_focus_sleep 0; host_framerate 0.015; bind f6; bind f8; sv_cheats; r_drawothermodels; mat_hdr_level')
    add(tick-2,'echo GL_QA_TARGET; getpos; startmovie rawbase_ tga')
    add(tick+2,'endmovie')
    if view=='cycle':add(tick+16,'r_drawothermodels 1; r_shadows 1')
    add(tick+49,'getpos; startmovie rawplayers_ tga')
    add(tick+53,'endmovie')
    if view=='cycle':add(tick+71,'r_drawviewmodel 1; cl_drawhud 1')
    add(tick+104,'getpos; startmovie rawfull_ tga')
    add(tick+108,'endmovie')
    add(tick+144,'echo GL_DEMO_END; quit')
    cue.write_text('demoactions\n{\n'+''.join(entries)+'}\n',encoding='ascii')
    w=args.width
    command=[str(TF/'tf_win64.exe'),'-game',str(dst),'-insecure','-noip','-nosound','-nojoy','-novid','-noborder','-windowed','-w',str(w),'-h',str(int(w*9/16)),'-x','0','-y','0','-nowriteconfig','-condebug','-nocrashdialog','+engine_no_focus_sleep','0','+sv_lan','1','+exec','gl_demo']
    command[1:1]=['-nomouse']
    si=subprocess.STARTUPINFO()
    si.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow=subprocess.SW_HIDE
    proc=subprocess.Popen(command,cwd=TF,startupinfo=si)
    print('Offline demo test started',proc.pid,flush=True)
    try:print('Return',proc.wait(timeout=155))
    except subprocess.TimeoutExpired:
        proc.terminate();proc.wait(timeout=10)
    if log.exists():shutil.copyfile(log,folder/'console.log')
    cue.replace(folder/'cue.vdm')
    for key in ('base','players','full'):
        images=sorted(dst.glob('raw'+key+'_*.tga'))
        if not len(images):raise RuntimeError('No '+key+' frames')
        with Image.open(images[len(images)//2]) as im:
            im.convert('RGB').save(folder/(key+'.png'),compress_level=2)
        print(key,len(images))
        for path in images:
            assert path.parent==dst
            path.unlink()
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('name')
    a.add_argument('--width',type=int,default=1440)
    a.add_argument('--view',choices=('cycle','frag','full','scenery'),default='cycle',
                   help='Use a fixed launcher view or cycle through the three modes')
    a.add_argument('--tick',type=int,default=54230)
    a.add_argument('--baseline',action='store_true')
    a.add_argument('--packed',action='store_true')
    a.add_argument('--passages',action='store_true')
    a.add_argument('--second',action='store_true')
    a.add_argument('--october',action='store_true')
    test_demo(a.parse_args())
