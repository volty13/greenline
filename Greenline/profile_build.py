from pathlib import Path
import re, shutil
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

def install(dst,team=2,player='soldier'):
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
    (dst/'maps').mkdir(exist_ok=True)
    return dst


