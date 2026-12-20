//! The only writes at runtime go into the portable launcher's own tf directory.
//! Game files, Steam settings, and the player's demo library are read-only.
use std::{
    env,
    ffi::OsString,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    mem::size_of,
    os::windows::{
        ffi::OsStringExt,
        fs::{MetadataExt, OpenOptionsExt},
    },
    path::{Component, Path, PathBuf},
    process::{Child, Command},
    ptr::null_mut,
    sync::mpsc::Sender,
    time::SystemTime,
};
use windows_sys::{
    core::w,
    Win32::{
        Foundation::{CloseHandle, INVALID_HANDLE_VALUE},
        System::{Diagnostics::ToolHelp::*, Registry::*},
    },
};

pub const CLASSES: [(&str, &str); 9] = [
    ("Soldier", "soldier"),
    ("Scout", "scout"),
    ("Demoman", "demoman"),
    ("Pyro", "pyro"),
    ("Heavy", "heavyweapons"),
    ("Engineer", "engineer"),
    ("Medic", "medic"),
    ("Sniper", "sniper"),
    ("Spy", "spy"),
];
pub const TEAMS: [&str; 2] = ["RED", "BLU"];
pub const VIEWS: [&str; 3] = ["Frag movie", "Full HUD", "Scenery only"];
const MAP: &str = "cp_process_f12";
pub type Size = (u32, u32);

#[derive(Clone, Debug)]
pub struct Demo {
    pub path: PathBuf,
    pub ticks: u32,
    pub seconds: u32,
}
impl Demo {
    pub fn name(&self) -> String {
        self.path
            .file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .into_owned()
    }
    pub fn duration(&self) -> String {
        format!("{}:{:02}", self.seconds / 60, self.seconds % 60)
    }
    pub fn scene_tick(&self) -> Option<u32> {
        match self.path.file_stem()?.to_str()? {
            "rec_2026-12-19_00-01-37" if cfg!(feature = "mid") => Some(12233),
            "rec_2026-10-04_21-21-39" if cfg!(feature = "mid") => Some(12797),
            "rec_2026-12-19_00-01-37" => Some(54230),
            "rec_2026-10-04_21-21-39" => Some(24150),
            _ => None,
        }
        .filter(|&t| t < self.ticks)
    }
}
pub fn read_demo(path: &Path) -> Option<Demo> {
    if !path.extension()?.eq_ignore_ascii_case("dem") {
        return None;
    }
    let mut hdr = [0u8; 1072];
    let mut file = File::open(path).ok()?;
    if !file.metadata().ok()?.is_file() {
        return None;
    }
    file.read_exact(&mut hdr).ok()?;
    let int = |ix: usize| u32::from_le_bytes(hdr[ix..ix + 4].try_into().unwrap());
    if &hdr[..8] != b"HL2DEMO\0" || int(8) != 3 {
        return None;
    }
    let map = hdr[536..796].split(|&c| c == 0).next()?;
    if !map.eq_ignore_ascii_case(MAP.as_bytes()) {
        return None;
    }
    let seconds = f32::from_bits(int(1056));
    let ticks = int(1060);
    if !(seconds > 0. && seconds < 86_400. && (1..6_000_000).contains(&ticks)) {
        return None;
    }
    Some(Demo {
        path: path.to_path_buf(),
        ticks,
        seconds: seconds.round() as u32,
    })
}
pub fn library(tf: &Path) -> Vec<Demo> {
    let mut files = vec![];
    for dir in [tf.join("tf/demos"), tf.join("tf")] {
        for f in fs::read_dir(dir).into_iter().flatten().flatten() {
            if !f.file_type().is_ok_and(|t| t.is_file()) {
                continue;
            }
            if let Some(d) = read_demo(&f.path()) {
                let modified = f
                    .metadata()
                    .and_then(|a| a.modified())
                    .unwrap_or(SystemTime::UNIX_EPOCH);
                files.push((modified, d));
            }
        }
    }
    files.sort_unstable_by_key(|(t, _)| std::cmp::Reverse(*t));
    files.into_iter().map(|(_, d)| d).collect()
}
pub fn resolutions(desktop: Size) -> Vec<Size> {
    let mut out = vec![desktop];
    for s in [
        (3840, 2160),
        (2560, 1440),
        (1920, 1080),
        (1600, 900),
        (1280, 720),
        (1024, 768),
    ] {
        if s != desktop && s.0 <= desktop.0 && s.1 <= desktop.1 {
            out.push(s)
        }
    }
    out
}
#[derive(Clone, Debug)]
pub enum Mode {
    Practice {
        team: usize,
        class: usize,
    },
    Playback {
        demo: Demo,
        tick: u32,
        view: usize,
        weapon: bool,
        pause: bool,
    },
}
#[derive(Clone, Debug)]
pub struct Plan {
    pub mode: Mode,
    pub desktop: Size,
    pub size: Size,
}
impl Plan {
    pub fn direct(desktop: Size) -> Self {
        Self {
            mode: Mode::Practice { team: 0, class: 0 },
            desktop,
            size: desktop,
        }
    }
    pub fn practice(&self) -> bool {
        matches!(self.mode, Mode::Practice { .. })
    }
}

fn steam_dir() -> Option<PathBuf> {
    let mut buf = [0u16; 2048];
    let mut bytes = size_of_val(&buf) as u32;
    let err = unsafe {
        RegGetValueW(
            HKEY_CURRENT_USER,
            w!("Software\\Valve\\Steam"),
            w!("SteamPath"),
            RRF_RT_REG_SZ,
            null_mut(),
            buf.as_mut_ptr().cast(),
            &mut bytes,
        )
    };
    if err != 0 {
        return None;
    }
    let path = PathBuf::from(OsString::from_wide(
        &buf[..buf.iter().position(|&x| x == 0)?],
    ));
    path.is_absolute().then_some(path)
}
pub fn locate_tf() -> Option<PathBuf> {
    let mut candidates = vec![PathBuf::from(
        r"T:\SteamLibrary\steamapps\common\Team Fortress 2",
    )];
    if let Some(root) = steam_dir() {
        candidates.push(root.join("steamapps/common/Team Fortress 2"));
        if let Ok(vdf) = fs::read_to_string(root.join("steamapps/libraryfolders.vdf")) {
            for line in vdf.lines() {
                let mut strings = line.split('"');
                if strings.nth(1) == Some("path") {
                    if let Some(p) = strings.nth(1) {
                        let dir = PathBuf::from(p.replace(r"\\", r"\"));
                        if dir.is_absolute() {
                            candidates.push(dir.join("steamapps/common/Team Fortress 2"))
                        }
                    }
                }
            }
        }
    }
    candidates
        .into_iter()
        .find(|p| p.join("tf_win64.exe").is_file() && p.join("tf").is_dir())
}
fn preflight() -> Result<(), String> {
    let mut steam = false;
    let mut game = false;
    unsafe {
        let snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snap == INVALID_HANDLE_VALUE {
            return Err("Unable to check whether TF2 is running.".into());
        }
        let mut entry = PROCESSENTRY32W {
            dwSize: size_of::<PROCESSENTRY32W>() as u32,
            ..Default::default()
        };
        let mut ok = Process32FirstW(snap, &mut entry);
        while ok != 0 {
            let len = entry
                .szExeFile
                .iter()
                .position(|&c| c == 0)
                .unwrap_or(entry.szExeFile.len());
            match String::from_utf16_lossy(&entry.szExeFile[..len])
                .to_ascii_lowercase()
                .as_str()
            {
                "steam.exe" => steam = true,
                "tf.exe" | "tf_win64.exe" | "hl2.exe" => game = true,
                _ => (),
            }
            ok = Process32NextW(snap, &mut entry);
        }
        CloseHandle(snap);
    }
    if game {
        return Err("Close the running TF2 or Source session before opening Greenline.".into());
    }
    if !steam {
        return Err("Open Steam and sign in before launching Greenline.".into());
    }
    Ok(())
}

#[derive(Debug)]
struct Profile {
    tf: PathBuf,
    dir: PathBuf,
    _lease: File,
}
fn linked(path: &Path) -> bool {
    const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x400;
    fs::symlink_metadata(path)
        .is_ok_and(|m| m.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0)
}
fn same_dir(a: &Path, b: &Path) -> bool {
    a == b || matches!((a.canonicalize(),b.canonicalize()),(Ok(x),Ok(y)) if x==y)
}
fn io_error(e: io::Error) -> String {
    format!("Can't prepare the Greenline profile. {e}")
}
impl Profile {
    fn open(tf: &Path, dir: &Path) -> Result<Self, String> {
        let local = dir
            .canonicalize()
            .map_err(|_| "Keep Greenline.exe beside its tf folder.".to_owned())?;
        let source = tf.canonicalize().map_err(io_error)?;
        if local.starts_with(&source) || source.starts_with(&local) || linked(dir) {
            return Err(
                "Greenline needs a separate game folder outside your Steam installation.".into(),
            );
        }
        for f in [
            "gameinfo.txt",
            "maps/cp_process_f12.bsp",
            "cfg/gl_practice.cfg",
            "scripts/vscripts/mapspawn.nut",
        ] {
            if !dir.join(f).is_file() {
                return Err(format!("The Greenline folder is missing tf/{f}."));
            }
        }
        let lock = dir.join("greenline.lock");
        if linked(&lock) {
            return Err("Unexpected link at the Greenline session lock.".into());
        }
        let lease = OpenOptions::new()
            .create(true)
            .truncate(false)
            .write(true)
            .share_mode(0)
            .open(lock)
            .map_err(|_| {
                "The Greenline folder is busy or read-only. Check for another session.".to_owned()
            })?;
        Ok(Self {
            tf: tf.into(),
            dir: dir.into(),
            _lease: lease,
        })
    }
    // Only fixed private files and validated, single-component demo names are accepted.
    // Atomic replacement avoids writing through an existing file or hard link.
    fn stage(
        &self,
        relative: &str,
        write: impl FnOnce(&mut File) -> io::Result<()>,
    ) -> Result<(), String> {
        let rel = Path::new(relative);
        if !rel.components().all(|c| matches!(c, Component::Normal(_))) {
            return Err("Invalid private profile path.".into());
        }
        let dest = self.dir.join(rel);
        let mut dir = self.dir.clone();
        for part in rel.parent().into_iter().flat_map(|p| p.components()) {
            dir.push(part);
            if linked(&dir) {
                return Err(
                    "Linked directories are not supported in the Greenline profile.".into(),
                );
            }
            if !dir.exists() {
                fs::create_dir(&dir).map_err(io_error)?
            }
        }
        if linked(&dest) {
            return Err("Unexpected link in the Greenline session files.".into());
        }
        let tmp = dir.join(format!(
            ".greenline-{}-{}.tmp",
            std::process::id(),
            SystemTime::now()
                .duration_since(SystemTime::UNIX_EPOCH)
                .unwrap_or_default()
                .as_nanos()
        ));
        let mut handle = File::create_new(&tmp).map_err(io_error)?;
        let result = write(&mut handle).and_then(|_| handle.flush());
        drop(handle);
        let result = result.and_then(|_| fs::rename(&tmp, &dest));
        if result.is_err() {
            let _ = fs::remove_file(tmp);
        }
        result.map_err(io_error)
    }
    fn text(&self, file: &str, src: &str) -> Result<(), String> {
        self.stage(file, |o| o.write_all(src.as_bytes()))
    }
    fn demo_alias(&self, src: &Path) -> Result<String, String> {
        if let Some(name) = safe_demo_name(src) {
            let path = src.parent().unwrap_or_else(|| Path::new(""));
            if same_dir(path, &self.tf.join("tf/demos")) {
                return Ok(format!("demos/{name}"));
            }
            if same_dir(path, &self.tf.join("tf")) {
                return Ok(name.to_owned());
            }
        }
        let alias = "demos/greenline/selected";
        let target = self.dir.join("demos/greenline/selected.dem");
        if !target.exists()
            || src.canonicalize().map_err(io_error)? != target.canonicalize().map_err(io_error)?
        {
            self.stage("demos/greenline/selected.dem", |file| {
                let mut input = File::open(src)?;
                io::copy(&mut input, file)?;
                Ok(())
            })?;
        }
        Ok(alias.to_owned())
    }
    fn configure(&self, mode: &Mode) -> Result<(), String> {
        match mode {
            Mode::Practice { team, class } => {
                let token = CLASSES.get(*class).ok_or("Choose a valid TF2 class.")?.1;
                if *team >= TEAMS.len() {
                    return Err("Choose RED or BLU.".into());
                }
                self.text(
                    "scripts/vscripts/gl_choice.nut",
                    &format!("::GLTeam <- {}\n::GLClass <- \"{token}\"\n", team + 2),
                )?;
                self.text("cfg/gl_mode.cfg", "exec gl_practice\n")
            }
            Mode::Playback {
                demo,
                tick,
                view,
                weapon,
                pause,
            } => {
                let current = read_demo(&demo.path)
                    .ok_or("Choose a finished, trusted Process F12 recording.")?;
                if *tick >= current.ticks {
                    return Err(format!(
                        "Choose a tick between 0 and {}.",
                        current.ticks - 1
                    ));
                }
                if *view >= VIEWS.len() {
                    return Err("Choose a camera mode.".into());
                }
                let name = self.demo_alias(&current.path)?;
                let actions = vdm(*tick, *pause, current.ticks);
                self.text(&format!("{name}.vdm"), &actions)?;
                self.text("cfg/gl_view.cfg", &view_cfg(*view, *weapon))?;
                self.text(
                    "cfg/gl_demo.cfg",
                    &format!("exec gl_view\nplaydemo {name}\n"),
                )?;
                self.text("cfg/gl_mode.cfg", "exec gl_view\n")
            }
        }
    }
}
fn safe_demo_name(path: &Path) -> Option<&str> {
    let name = path.file_stem()?.to_str()?;
    if !(1..=112).contains(&name.len())
        || !name.as_bytes()[0].is_ascii_alphanumeric()
        || name.contains("..")
        || name.ends_with('.')
        || !name
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"_.-".contains(&c))
    {
        return None;
    }
    let base = name.split('.').next()?.to_ascii_uppercase();
    if matches!(base.as_str(), "CON" | "PRN" | "AUX" | "NUL")
        || (base.len() == 4
            && (base.starts_with("COM") || base.starts_with("LPT"))
            && base.as_bytes()[3].is_ascii_digit())
    {
        return None;
    }
    Some(name)
}
fn view_cfg(view: usize, weapon: bool) -> String {
    format!(
        concat!(
            "con_enable 1\nsv_cheats 1\ncl_drawhud {}\nr_drawothermodels {}\nr_drawviewmodel {}\nr_shadows {}\n",
            "bind \"F5\" \"jpeg\"\nbind \"F6\" \"demoui\"\nbind \"F7\" \"demo_togglepause\"\n",
            "bind \"F8\" \"toggle cl_drawhud 0 1\"\nbind \"F9\" \"toggle r_drawviewmodel 0 1\"\n",
            "bind \"F10\" \"toggleconsole\"\n"
        ),
        (view == 1) as u8,
        (view != 2) as u8,
        (view != 2 && weapon) as u8,
        (view != 2) as u8
    )
}
fn vdm(tick: u32, pause: bool, ticks: u32) -> String {
    let mut out = String::from("demoactions\n{\n");
    let mut id = 0;
    let mut add = |kind: &str, when: u32, key: &str, v: &str| {
        id += 1;
        let when = when.min(ticks.saturating_sub(1));
        out.push_str(&format!(" {id}\n {{\n  factory \"{kind}\"\n  name \"Greenline{id}\"\n  starttick \"{when}\"\n  {key} \"{v}\"\n }}\n"));
    };
    let ready =
        "demo_timescale 1; exec gl_view; hideconsole; gameui_hide; echo GREENLINE_DEMO_READY";
    if tick >= 800 {
        add(
            "PlayCommands",
            15,
            "commands",
            "exec gl_view; demo_timescale 6",
        );
        add("SkipAhead", 65, "skiptotick", &(tick - 470).to_string());
        add("PlayCommands", tick - 165, "commands", ready);
    } else if tick >= 80 {
        add(
            "PlayCommands",
            15,
            "commands",
            "exec gl_view; demo_timescale 5",
        );
        add("PlayCommands", tick - 12, "commands", ready);
    } else {
        add("PlayCommands", 15, "commands", ready);
    }
    if pause {
        add(
            "PlayCommands",
            tick.max(25),
            "commands",
            "demo_pause; echo GREENLINE_DEMO_PAUSED",
        )
    }
    out.push_str("}\n");
    out
}

fn command(tf: &Path, dir: &Path, plan: &Plan) -> Result<Command, String> {
    let (w, h) = plan.size;
    let (mx, my) = plan.desktop;
    if !(640..=15_360).contains(&w) || !(480..=8640).contains(&h) || w > mx || h > my {
        return Err("Choose a resolution that fits your display.".into());
    }
    let mut cmd = Command::new(tf.join("tf_win64.exe"));
    cmd.current_dir(tf)
        .arg("-game")
        .arg(dir)
        .args([
            "-insecure",
            "-noip",
            "-nojoy",
            "-novid",
            "-nohltv",
            "-nosteamcontroller",
            "-windowed",
            "-noborder",
            "-nowriteconfig",
            "-noquicktime",
            "-no_texture_stream",
            "-noipx",
            "-condebug",
        ])
        .arg("-w")
        .arg(w.to_string())
        .arg("-h")
        .arg(h.to_string())
        .arg("-x")
        .arg(((mx - w) / 2).to_string())
        .arg("-y")
        .arg(((my - h) / 2).to_string())
        .args(["+sv_lan", "1"]);
    if plan.practice() {
        cmd.args(["+ip", "127.0.0.1", "+map", MAP]);
    } else {
        cmd.args(["+exec", "gl_demo"]);
    }
    Ok(cmd)
}

pub enum Status {
    Library(Vec<Demo>),
    Opened,
    Ready,
    Ended(Result<(), String>),
}
fn start(plan: &Plan) -> Result<(Profile, Child, u64), String> {
    preflight()?;
    let tf = locate_tf().ok_or("Install TF2 in a Steam library before starting Greenline.")?;
    let exe = env::current_exe().map_err(io_error)?;
    let dir = exe
        .parent()
        .ok_or("Greenline folder not found.")?
        .join("tf");
    let mut cmd = command(&tf, &dir, plan)?;
    let local = Profile::open(&tf, &dir)?;
    local.configure(&plan.mode)?;
    preflight()?;
    let log_offset = fs::metadata(dir.join("console.log"))
        .map(|m| m.len())
        .unwrap_or(0);
    let game = cmd
        .spawn()
        .map_err(|e| format!("Unable to open Team Fortress 2. {e}"))?;
    Ok((local, game, log_offset))
}

pub fn launch(plan: &Plan, watch: Option<&Sender<Status>>) -> Result<(), String> {
    let (profile, mut game, offset) = start(plan)?;
    if let Some(tx) = watch {
        let _ = tx.send(Status::Opened);
    }
    if plan.practice() {
        crate::welcome::advance(&mut game, &profile.dir.join("console.log"), offset);
    }
    if let Some(tx) = watch {
        let _ = tx.send(Status::Ready);
        let result = game
            .wait()
            .map_err(|e| format!("Unable to check the TF2 session. {e}"))?;
        if !matches!(result.code(), Some(0 | 1)) {
            return Err("TF2 closed unexpectedly. Check Steam before relaunching.".into());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    fn fixture(name: &str) -> (PathBuf, PathBuf) {
        let root = env::current_dir()
            .unwrap()
            .join("target/samples")
            .join(name);
        let tf = root.join("Steam/Team Fortress 2");
        let base = root.join("Greenline/tf");
        fs::create_dir_all(tf.join("tf/demos")).unwrap();
        for file in [
            "maps/cp_process_f12.bsp",
            "cfg/gl_practice.cfg",
            "gameinfo.txt",
            "scripts/vscripts/mapspawn.nut",
        ] {
            let path = base.join(file);
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(path, b"sample").unwrap();
        }
        (tf, base)
    }
    fn header(ticks: u32) -> [u8; 1072] {
        let mut h = [0; 1072];
        h[..8].copy_from_slice(b"HL2DEMO\0");
        h[8] = 3;
        h[536..536 + MAP.len()].copy_from_slice(MAP.as_bytes());
        h[1056..1060].copy_from_slice(&60f32.to_le_bytes());
        h[1060..1064].copy_from_slice(&ticks.to_le_bytes());
        h
    }
    #[test]
    fn demo_landmarks_and_scenery_controls() {
        let mut d = Demo {
            path: "rec_2026-10-04_21-21-39.dem".into(),
            ticks: 55000,
            seconds: 825,
        };
        assert_eq!(
            d.scene_tick(),
            Some(if cfg!(feature = "mid") { 12797 } else { 24150 })
        );
        d.ticks = 12000;
        assert_eq!(d.scene_tick(), None);
        d.path = "unrelated.dem".into();
        assert_eq!(d.scene_tick(), None);
        let clean = view_cfg(2, true);
        for item in [
            "cl_drawhud 0",
            "r_drawothermodels 0",
            "r_drawviewmodel 0",
            "r_shadows 0",
        ] {
            assert!(clean.lines().any(|v| v == item));
        }
        for mode in [0, 1] {
            assert!(view_cfg(mode, true).contains("r_shadows 1"));
        }
    }
    #[test]
    fn every_action_falls_inside_the_recording() {
        for ticks in [1, 2, 14, 15, 16, 24, 25, 26, 79, 80, 81, 800, 801, 5999999] {
            for tick in [0, ticks / 2, ticks - 1] {
                for pause in [false, true] {
                    let actions = vdm(tick, pause, ticks);
                    let mut last = 0;
                    for row in actions.lines() {
                        let s = row.trim();
                        if s.starts_with("starttick ") || s.starts_with("skiptotick ") {
                            let t = s.split('"').nth(1).unwrap().parse::<u32>().unwrap();
                            assert!(t < ticks);
                            assert!(t >= last);
                            last = t;
                        }
                    }
                    assert_eq!(actions.contains("demo_pause"), pause);
                    assert_eq!(actions.contains("SkipAhead"), tick >= 800);
                }
            }
        }
    }
    #[test]
    fn practice_all_teams_and_classes() {
        let (tf, dir) = fixture("classes");
        let profile = Profile::open(&tf, &dir).unwrap();
        assert!(Profile::open(&tf, &dir).is_err());
        for team in 0..TEAMS.len() {
            for (class, (_, token)) in CLASSES.iter().enumerate() {
                profile.configure(&Mode::Practice { team, class }).unwrap();
                assert_eq!(
                    fs::read_to_string(dir.join("scripts/vscripts/gl_choice.nut")).unwrap(),
                    format!("::GLTeam <- {}\n::GLClass <- \"{token}\"\n", team + 2)
                );
            }
        }
        assert_eq!(
            fs::read_to_string(dir.join("cfg/gl_mode.cfg")).unwrap(),
            "exec gl_practice\n"
        );
        assert!(!tf.join("tf/cfg").exists());
        assert!(profile.text("../oops.txt", "").is_err());
        assert!(Profile::open(&tf, &tf.join("tf")).is_err());
    }
    #[test]
    fn strict_demo_header() {
        let (tf, _) = fixture("strict");
        let dem = tf.join("tf/demos/test.dem");
        let mut data = header(100);
        fs::write(&dem, data).unwrap();
        assert_eq!(read_demo(&dem).unwrap().ticks, 100);
        assert_eq!(library(&tf).len(), 1);
        data[536] = b'b';
        fs::write(&dem, data).unwrap();
        assert!(read_demo(&dem).is_none());
        fs::write(&dem, header(0)).unwrap();
        assert!(read_demo(&dem).is_none());
        fs::write(&dem, b"HL2DEMO\0").unwrap();
        assert!(read_demo(&dem).is_none());
    }
    #[test]
    fn demo_cues_are_private() {
        let (tf, dir) = fixture("cue");
        let profile = Profile::open(&tf, &dir).unwrap();
        let demo = tf.join("tf/demos/rec_2026-12-19_00-01-37.dem");
        fs::write(&demo, header(56000)).unwrap();
        let picked = read_demo(&demo).unwrap();
        let mode = |tick| Mode::Playback {
            demo: picked.clone(),
            tick,
            view: 0,
            weapon: true,
            pause: true,
        };
        assert!(profile.configure(&mode(56000)).is_err());
        profile
            .configure(&mode(picked.scene_tick().unwrap()))
            .unwrap();
        assert_eq!(
            fs::read_to_string(dir.join("cfg/gl_demo.cfg")).unwrap(),
            "exec gl_view\nplaydemo demos/rec_2026-12-19_00-01-37\n"
        );
        let actions = fs::read_to_string(dir.join("demos/rec_2026-12-19_00-01-37.vdm")).unwrap();
        let expected = if cfg!(feature = "mid") { 12233 } else { 54230 };
        assert!(actions.contains(&format!("skiptotick \"{}\"", expected - 470)));
        assert!(actions.contains(&format!("starttick \"{expected}\"")));
        assert!(actions.contains("demo_pause"));
        assert!(!demo.with_extension("vdm").exists());
        assert_eq!(fs::read(demo).unwrap(), header(56000));
        assert_eq!(
            fs::read_to_string(dir.join("cfg/gl_mode.cfg")).unwrap(),
            "exec gl_view\n"
        );
    }
    #[test]
    fn private_alias_only_for_external_or_unsafe_names() {
        let (tf, dir) = fixture("alias");
        let profile = Profile::open(&tf, &dir).unwrap();
        for path in [
            tf.join("a new demo.dem"),
            tf.join("tf/demos/try;shutdown.dem"),
        ] {
            fs::write(&path, header(88)).unwrap();
            let demo = read_demo(&path).unwrap();
            profile
                .configure(&Mode::Playback {
                    demo,
                    tick: 0,
                    view: 2,
                    weapon: true,
                    pause: false,
                })
                .unwrap();
            assert_eq!(
                fs::read_to_string(dir.join("cfg/gl_demo.cfg")).unwrap(),
                "exec gl_view\nplaydemo demos/greenline/selected\n"
            );
            assert_eq!(
                fs::read(dir.join("demos/greenline/selected.dem")).unwrap(),
                header(88)
            );
            assert_eq!(fs::read(path).unwrap(), header(88));
        }
        for name in ["NUL.dem", "COM3.dem", "a..b.dem", ".no.dem", "a%home.dem"] {
            assert!(safe_demo_name(Path::new(name)).is_none());
        }
    }
    #[test]
    fn launcher_arguments_are_private_and_offline() {
        let (tf, dir) = fixture("arguments");
        let mut plan = Plan::direct((1920, 1080));
        plan.size = (1280, 720);
        let cmd = command(&tf, &dir, &plan).unwrap();
        let argv = cmd
            .get_args()
            .map(|s| s.to_str().unwrap())
            .collect::<Vec<_>>();
        assert_eq!(cmd.get_current_dir(), Some(tf.as_path()));
        assert_eq!(cmd.get_program(), tf.join("tf_win64.exe"));
        assert_eq!(argv[0], "-game");
        assert_eq!(argv[1], dir.to_str().unwrap());
        for s in [
            "-noip",
            "-insecure",
            "-nowriteconfig",
            "-condebug",
            "-novid",
            "-nojoy",
            "-noborder",
            "-windowed",
        ] {
            assert!(argv.contains(&s));
        }
        assert!(argv.ends_with(&[
            "-x",
            "320",
            "-y",
            "180",
            "+sv_lan",
            "1",
            "+ip",
            "127.0.0.1",
            "+map",
            MAP
        ]));
        plan.mode = Mode::Playback {
            demo: Demo {
                path: "test.dem".into(),
                ticks: 120,
                seconds: 2,
            },
            tick: 0,
            view: 1,
            weapon: false,
            pause: false,
        };
        let cmd = command(&tf, &dir, &plan).unwrap();
        let argv = cmd
            .get_args()
            .map(|s| s.to_str().unwrap())
            .collect::<Vec<_>>();
        assert!(argv.ends_with(&["+sv_lan", "1", "+exec", "gl_demo"]));
        assert!(!argv.contains(&"+map"));
        plan.size = (1921, 1080);
        assert!(command(&tf, &dir, &plan).is_err());
    }
}
