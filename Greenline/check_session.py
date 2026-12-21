"""Offscreen engine tests in a disposable, offline -game root. No global input."""
from pathlib import Path
import sys, subprocess, time, ctypes, os, shutil, argparse, re
HERE=Path(__file__).parent.resolve()
sys.path.insert(0,str(HERE))
from source_map import TF, ORIG
from profile_build import install
from local_run import launch
from PIL import Image

def preflight():
    ps=subprocess.check_output(['tasklist.exe','/fo','csv','/nh']).lower()
    if any((b'"'+g+b'.exe"') in ps for g in (b'tf_win64', b'tf', b'hl2')): raise RuntimeError('TF2 is already running')
    if b'"steam.exe"' not in ps: raise RuntimeError('Steam is closed')
def check_launcher(dst,si,end):
    # Use the same signed-in Steam client, local profile and launcher binary as
    # the private installation. Only this throwaway profile gets QA commands.
    assert dst.parent==HERE/'build'
    exe=dst.parent/'Greenline.exe'
    shutil.copyfile(HERE/'launcher/target/release/Greenline.exe',exe)
    with (dst/'cfg/overrides/autoexec.cfg').open('a') as f:
        f.write('\nvolume 0\nengine_no_focus_sleep 0\nsensitivity 0\n')
    with (dst/'cfg/config.cfg').open('a') as f:
        f.write('\nvolume 0\n')
    proc=subprocess.Popen([str(exe),'--play'],cwd=dst.parent,startupinfo=si)
    code=proc.wait(timeout=150)
    print('Direct play launcher exited with',code,flush=True)
    assert code==0
    until=time.monotonic()+end+70.
    while time.monotonic()<until:
        if b'"tf_win64.exe"' not in subprocess.check_output(['tasklist.exe','/fo','csv','/nh','/fi','imagename eq tf_win64.exe']).lower():
            return
        time.sleep(1.)
    raise RuntimeError('No automatic quit from launcher test')
def test(args):
    preflight()
    assert re.fullmatch('[a-z0-9_]+',args.name)
    folder=HERE/'qa'/args.name
    folder.mkdir(exist_ok=True,parents=True)
    dst=install(HERE/'build/tf',3 if args.blue else 2,args.player,mid=args.mid_profile)
    second=getattr(args,'second',False)
    if args.passages or second:
        assert not args.previous_mid and not args.baseline and args.mid_profile
        assert not (args.passages and second)
        root=HERE/'build'/('second' if second else 'passages')
        orig=root
        if args.iteration:
            assert re.fullmatch('[a-z0-9_]+',args.iteration)
            orig=orig/args.iteration
            assert orig.resolve().is_relative_to(root)
        if args.packed:orig=orig/'packed'
        orig=orig/'cp_process_f12.bsp'
    elif args.previous_mid:
        # Read only the archived BSP. All QA commands stay in build/tf.
        assert args.mid_profile and not args.launcher
        assert re.fullmatch('[a-z0-9_-]+',args.previous_mid)
        prior=HERE/'build/mid/prior'
        orig=prior/args.previous_mid/'tf/maps/cp_process_f12.bsp'
        assert orig.resolve().is_relative_to(prior)
    else:
        orig=ORIG if args.baseline else HERE/('packsize' if args.packed else 'build')/'cp_process_f12.bsp'
    if not orig.exists():raise RuntimeError('Build missing')
    shutil.copyfile(orig,dst/'maps/cp_process_f12.bsp')
    log=dst/'console.log'
    if log.exists():log.replace(folder/'previous.log')
    vscript=dst/'scripts/vscripts/mapspawn.nut'
    commands=[]
    def act(t,cmd):
        commands.append((t,cmd))
    def frame(t,label):
        act(t-.06,'getpos')
        act(t,'startmovie shot'+args.name+'x'+label+'_ tga')
        # Give TF2 time to render the first complete frame when switching
        # from a scenery camera to the player's HUD and weapon.
        act(t+(.21 if label in ('supply','redstart') else .10),'endmovie')
    act(.02,'fps_max 98')
    act(.12,'engine_no_focus_sleep 0')
    act(.28,'path')
    for j,c in enumerate(('mat_antialias','mat_hdr_level','mat_picmip','mat_specular','mat_fullbright','mat_phong','cl_drawhud','mat_colorcorrection','mat_disable_bloom','fov_desired','sv_lan','bind F7','bind w','mp_timelimit','mat_queue_mode','r_drawstaticprops','mat_filterlightmaps')):
        act(.42+j*.05,c)
    frame(1.95,'play')
    act(2.42,'gl_photo')
    frame(3.18,'wideview')
    act(3.59,'gl_away')
    act(3.66,'gl_cleanview')
    frame(4.62,'mirror')
    end=5.1
    if args.route:
        # A click during a capture can fire a rocket into an otherwise
        # registered photo, even with camera mouse motion disabled. Keep
        # inputs local to the scripted walk in this throwaway profile.
        act(end-.37,'-attack')
        act(end-.33,'-attack2')
        act(end-.29,'unbind MOUSE1')
        act(end-.25,'unbind MOUSE2')
        act(end,'noclip 1')
        end+=.22
        for line in (HERE/'qa'/(args.route+'.txt')).read_text().splitlines():
            if not line.strip() or line.startswith('#'):continue
            label,cmd=line.split(':',1)
            assert re.fullmatch('[a-z0-9_]+',label)
            for i,c in enumerate(cmd.split(';')):
                act(end+i*.045,c.strip())
            end+=.82+i*.045
            if 'gl_hud' in cmd:end+=.65
            frame(end,label)
            end+=.32
    if args.exercise:
        act(end,'gl_home')
        act(end+.25,'+forward')
        act(end+1.05,'-forward')
        act(end+1.25,'+attack')
        act(end+1.4,'-attack')
        frame(end+1.8,'run')
        act(end+2.35,'join_class scout')
        frame(end+11.25,'scout')
        act(end+11.56,'gl_home')
        frame(end+12.23,'back')
        frame(end+13.79,'adapted')
        frame(end+15.2,'settled')
        end+=15.65
    act(end,'quit')
    info='    SendToConsole("exec gl_arrive")'
    src=vscript.read_text()
    assert info in src
    instructions='\n'.join(f'    ::GLCall(p,{t:.3f},"{cmd}")' for t,cmd in sorted(commands))
    vscript.write_text(src.replace(info,info+'\n'+instructions))
    w=args.width
    command=[str(TF/'tf_win64.exe'),'-game',str(dst),'-insecure','-noip','-nosound','-nojoy','-novid','-noborder','-windowed','-w',str(w),'-h',str(int(w*9/16)),'-x','0','-y','0','-nowriteconfig','-condebug','-nocrashdialog','+engine_no_focus_sleep','0','+sv_lan','1','+ip','127.0.0.1','+map','cp_process_f12']
    command[1:1]=['-nomouse']
    si=subprocess.STARTUPINFO()
    si.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow=subprocess.SW_HIDE
    print('Launching isolated TF2 test',args,flush=True)
    if args.launcher:
        assert not args.baseline and args.player=='soldier' and not args.blue
        check_launcher(dst,si,end)
    else:
        proc=launch(command,TF,dst,startupinfo=si)
        print('Automated step',proc.pid,flush=True)
        try: print('TF2 return code',proc.wait(timeout=end+120))
        except subprocess.TimeoutExpired:
            print('Closing timed-out hidden test PID',proc.pid)
            proc.terminate()
            proc.wait(timeout=10)
    if log.exists():shutil.copyfile(log,folder/'console.log')
    files={}
    for path in sorted(dst.glob('shot'+args.name+'x*.tga')):
        label=path.stem.split('x',1)[1].rsplit('_',1)[0].strip('_') if 'x' not in args.name else path.stem[len('shot'+args.name+'x'):].rsplit('_',1)[0].strip('_')
        files.setdefault(label,[]).append(path)
    for label,paths in files.items():
        p=paths[len(paths)//2]
        with Image.open(p) as raw:
            raw.convert('RGB').save(folder/(label+'.png'),compress_level=2)
        for t in paths:
            assert t.parent==dst
            t.unlink()
    print('Captured:',list(files))
    if not files:raise RuntimeError('No engine frames received, see private console.log')

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('name')
    source=a.add_mutually_exclusive_group()
    for flag in ('baseline','packed'):source.add_argument('--'+flag,action='store_true')
    source.add_argument('--previous-mid',metavar='BACKUP',help='Compare with a saved private build')
    for flag in ('blue','exercise','launcher','mid-profile','passages','second'):a.add_argument('--'+flag,action='store_true')
    a.add_argument('--player',default='soldier')
    a.add_argument('--width',type=int,default=1440)
    a.add_argument('--route')
    a.add_argument('--iteration',help='Use a staged folder below build/passages or build/second')
    test(a.parse_args())

