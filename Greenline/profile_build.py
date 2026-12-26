from pathlib import Path
import argparse, hashlib, re, shutil, sys, tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent/'kit'))
from source_map import TF
HERE=Path(__file__).parent.resolve()
def preferences(tf):
    # Import numeric preferences and basic movement only. Leave custom commands alone.
    f=tf/'tf/cfg/config.cfg'
    if not f.is_file():return ''
    src=f.read_text(encoding='utf-8',errors='replace')
    values=['sensitivity','m_pitch','m_yaw','zoom_sensitivity_ratio','volume','viewmodel_fov','cl_crosshair_scale','cl_crosshair_red','cl_crosshair_green','cl_crosshair_blue','cl_crosshair_alpha','hud_fastswitch','tf_use_min_viewmodels','m_rawinput']
    out=[]
    for name in values:
        m=re.search(r'^'+name+r'\s+"?(-?(?:[0-9]+\.?[0-9]*|\.[0-9]+))"?\s*$',src,re.M)
        if m:out.append(name+' '+m[1])
    for key,cmd in re.findall(r'^bind "([A-Za-z0-9_.-]{1,14})" "(\+(?:jump|duck|attack[23]?|moveleft|moveright|forward|back|reload))"\s*$',src,re.M):
        if key.upper() not in ('F6','F7','F8','F9','F10'):out.append(f'bind "{key}" "{cmd}"')
    return '\n'.join(out)+'\n'

def install(dst,team=2,player='soldier',*,mid=False):
    assert team in (2,3) and player in ('scout','soldier','pyro','demoman','heavyweapons','heavy','engineer','medic','sniper','spy')
    dst=dst.resolve()
    assert dst.is_relative_to(HERE.parent) and dst.name=='tf'
    # Keep Valve's two keyboard-accessible welcome screens in this profile.
    skip=('mapinfomenu.res','intromenu.res','textwindow.res')
    shutil.copytree(HERE/'config/tf', dst, dirs_exist_ok=True,ignore=shutil.ignore_patterns(*skip))
    for r in skip:
        path=dst/'custom/lighthud/resource/ui'/r
        if path.exists() and path.read_bytes()==(HERE/'config/tf/custom/lighthud/resource/ui'/r).read_bytes(): path.unlink()
    def cfg(name,s):
        (dst/'cfg'/(name+'.cfg')).write_text(s.strip()+'\n',encoding='ascii')
    cfg('config','exec config_default.cfg')
    cfg('app/autoexec','// Greenline')
    cfg('gl_mode','exec gl_practice')
    cfg('gl_red','alias gl_home "gl_a"\nalias gl_away "gl_b"')
    cfg('gl_blue','alias gl_home "gl_b"\nalias gl_away "gl_a"')
    cfg('gl_input',preferences(TF))
    (dst/'scripts/vscripts/gl_choice.nut').write_text(f'::GLTeam <- {team}\n::GLClass <- "{player}"\n',encoding='ascii')
    if mid:
        # Keep the original last-point package and its camera bindings usable.
        # This second profile starts with both feet on the courtyard landing.
        cfg('gl_red','alias gl_home "gl_court_a"\nalias gl_away "gl_a"')
        cfg('gl_blue','alias gl_home "gl_court_b"\nalias gl_away "gl_b"')
        with (dst/'cfg/gl_practice.cfg').open('a',encoding='ascii') as f:
            f.write("""
alias gl_hud "script ::GLWalk(); cl_drawhud 1; r_drawviewmodel 1; r_drawothermodels 1; r_shadows 1; crosshair 1"
alias gl_cleanview "cl_drawhud 0; r_drawviewmodel 0; r_drawothermodels 0; r_shadows 0; crosshair 0"
alias gl_court_a "gl_hud; setpos_exact -710 88 576.03; setang 1 -10 0"
alias gl_court_b "gl_hud; setpos_exact 710 -88 576.03; setang 1 170 0"
alias gl_mid_camera "gl_cleanview; setpos_exact -970.57 376.59 792.32; setang 6.31 -17.179 0"
alias gl_photo "script ::GLMidPhoto()"
""")
        with (dst/'scripts/vscripts/mapspawn.nut').open('a',encoding='ascii') as f:
            f.write("""
::GLMidPhoto <- function() {
    local p=GetListenServerHost()
    if (p==null) return
    if (p.GetMoveType()!=8) SendToConsole("noclip")
    ::GLCall(p,0.10,"gl_mid_camera")
}
""")
    (dst/'maps').mkdir(exist_ok=True)
    return dst


# The public release contains just the BSP. Prepare a fresh local profile
# without the development capture folders required by ship_mid.py.
RELEASES={
    'c3c3e06b07b04523b94d7d93dba4c9c2fa2eeb523f5981d1de7fba323cae5ffc':'v2.0.2',
    '09d12ca9f59597dcb9ba3ad2a0074a248562c58a74721fd9e2c7e8ee88a1f680':'v2.0.1',
    'd8028969cf507852362c8324c7581d760758380e8a45a5ba7bd40b60579beabe':'v2.0.0',
    '2fa98c2218232af7ab3186bf1c5015f57a7376d71fdadd1a323993352a8b4303':'v1.3.0',
    'fc3ca654d8429f828a75793e8820960d276312930a396dd72d57abadfedde914':'v1.2.0',
    '7a1c2c7bb31163e6096de8112796c30cc05b13b4c94471cabd8fb9a3cc5ffc04':'v1.1.0',
}

def release_profile(bsp,launcher):
    def digest(path):
        with path.open('rb') as f:
            return hashlib.file_digest(f,'sha256').hexdigest()
    checksum=digest(bsp)
    if checksum not in RELEASES:
        raise ValueError('Choose a Greenline mid or later release BSP listed in this checkout.')
    if not launcher.is_file():
        raise FileNotFoundError('Build the release launcher with --features mid first.')
    if not (HERE/'config/tf/custom/lighthud/resource/ui').is_dir():
        raise FileNotFoundError('Run prepare.ps1 -WithProfile first.')
    folder=HERE/'build'/('Greenline-'+RELEASES[checksum])
    if folder.exists():
        raise FileExistsError(f'Existing profile left untouched at {folder}')
    folder.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        stage=Path(tmp)/'profile'
        tf=install(stage/'tf',mid=True)
        dest=tf/'maps/cp_process_f12.bsp'
        shutil.copyfile(bsp,dest)
        shutil.copyfile(launcher,stage/'Greenline.exe')
        if digest(dest)!=checksum or digest(stage/'Greenline.exe')!=digest(launcher):
            raise OSError('Release file verification failed.')
        if not (tf/'custom/mastercomfig-base.vpk').is_file() or not (tf/'gameinfo.txt').is_file():
            raise FileNotFoundError('Profile resources are incomplete.')
        if len([p for p in (tf/'custom/lighthud').rglob('*') if p.is_file()])!=233:
            raise ValueError('Run prepare.ps1 -WithProfile to restore the pinned HUD.')
        stage.rename(folder)
    return folder

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Create a separate local profile for a published BSP.')
    parser.add_argument('bsp',type=Path)
    parser.add_argument('--launcher',type=Path,default=HERE/'launcher/target/release/Greenline.exe')
    args=parser.parse_args()
    print(release_profile(args.bsp,args.launcher)/'Greenline.exe')
