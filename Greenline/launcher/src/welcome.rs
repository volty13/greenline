//! Advance Source's two local welcome panels only after the new private server
//! confirms a class and arrival. This code never changes focus or sends global input.
use std::{
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::Path,
    process::Child,
    ptr::null_mut,
    thread::sleep,
    time::{Duration, Instant},
};
use windows_sys::Win32::{
    Foundation::HWND,
    UI::{
        Input::KeyboardAndMouse::{MapVirtualKeyW, MAPVK_VK_TO_VSC, VK_RETURN},
        WindowsAndMessaging::*,
    },
};

struct Match {
    pid: u32,
    window: HWND,
    count: u32,
}
fn is_game_window(hwnd: HWND, pid: u32) -> bool {
    unsafe {
        let mut actual = 0;
        GetWindowThreadProcessId(hwnd, &mut actual);
        if actual != pid {
            return false;
        }
        let mut name = [0u16; 80];
        let len = GetClassNameW(hwnd, name.as_mut_ptr(), name.len() as i32);
        len > 0
            && name[..len as usize]
                .iter()
                .copied()
                .eq("Valve001".encode_utf16())
    }
}
unsafe extern "system" fn inspect(hwnd: HWND, data: isize) -> i32 {
    // EnumWindows calls us synchronously for the lifetime of the Match below.
    let m = &mut *(data as *mut Match);
    if is_game_window(hwnd, m.pid) {
        m.count += 1;
        m.window = hwnd
    }
    1
}
fn game_window(pid: u32) -> Option<HWND> {
    let mut m = Match {
        pid,
        window: null_mut(),
        count: 0,
    };
    let success = unsafe { EnumWindows(Some(inspect), (&mut m as *mut Match) as isize) };
    (success != 0 && m.count == 1).then_some(m.window)
}
fn proceed(child: &mut Child, hwnd: HWND) -> bool {
    let key = VK_RETURN as u32;
    let bits = 1 | (unsafe { MapVirtualKeyW(key, MAPVK_VK_TO_VSC) } << 16);
    for (msg, state) in [(WM_KEYDOWN, bits), (WM_KEYUP, bits | 0xc0000000)] {
        if !matches!(child.try_wait(), Ok(None))
            || !is_game_window(hwnd, child.id())
            || unsafe { PostMessageW(hwnd, msg, key as usize, state as isize) } == 0
        {
            return false;
        }
        if msg == WM_KEYDOWN {
            sleep(Duration::from_millis(75))
        }
    }
    true
}

struct Tail {
    pos: u64,
    region: Vec<u8>,
}
impl Tail {
    fn new(pos: u64) -> Self {
        Self {
            pos,
            region: Vec::new(),
        }
    }
    fn arrived(&mut self, log: &Path) -> bool {
        const LIMIT: u64 = 32 * 1024;
        let Ok(mut file) = File::open(log) else {
            return false;
        };
        let Ok(meta) = file.metadata() else {
            return false;
        };
        if meta.len() < self.pos {
            self.pos = 0;
            self.region.clear();
        }
        if meta.len() - self.pos > LIMIT {
            self.pos = meta.len() - LIMIT;
            self.region.clear();
        }
        if file.seek(SeekFrom::Start(self.pos)).is_err() {
            return false;
        }
        let before = self.region.len();
        let _ = file.take(LIMIT).read_to_end(&mut self.region);
        self.pos += (self.region.len() - before) as u64;
        if self.region.len() > LIMIT as usize {
            self.region.drain(..self.region.len() - LIMIT as usize);
        }
        let contains = |s: &[u8]| self.region.windows(s.len()).any(|x| x == s);
        contains(b"GL_CHARACTER team=") && contains(b"GREENLINE_IN_GAME")
    }
}

pub fn advance(child: &mut Child, log: &Path, offset: u64) {
    let mut tail = Tail::new(offset);
    let deadline = Instant::now() + Duration::from_secs(120);
    while Instant::now() < deadline && matches!(child.try_wait(), Ok(None)) {
        if tail.arrived(log) {
            if let Some(hwnd) = game_window(child.id()) {
                sleep(Duration::from_millis(220));
                if proceed(child, hwnd) {
                    sleep(Duration::from_millis(720));
                    proceed(child, hwnd);
                }
                return;
            }
        }
        sleep(Duration::from_millis(100));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, io::Write, os::windows::process::CommandExt, process::Command};
    use windows_sys::{core::w, Win32::System::LibraryLoader::GetModuleHandleW};
    #[test]
    fn ignores_old_and_partial_welcome_messages() {
        fs::create_dir_all("target/samples").unwrap();
        let file = Path::new("target/samples/console.log");
        fs::write(file, b"GL_CHARACTER team=2\nGREENLINE_IN_GAME\n").unwrap();
        let mut tail = Tail::new(file.metadata().unwrap().len());
        assert!(!tail.arrived(file));
        let mut out = fs::OpenOptions::new().append(true).open(file).unwrap();
        out.write_all(b"GL_CHARACTER team=3\nGREENLI").unwrap();
        assert!(!tail.arrived(file));
        out.write_all(b"NE_IN_GAME\n").unwrap();
        assert!(tail.arrived(file));
        drop(out);
        fs::write(file, b"GREENLINE_IN_GAME\n").unwrap();
        assert!(!tail.arrived(file));
    }

    #[test]
    fn hidden_child_receives_only_two_enter_pairs() {
        const MARKER: &str = "GREENLINE_TEST_CHILD";
        const FILE: &str = "target/samples/mock-arrival.log";
        if std::env::var_os(MARKER).is_some() {
            // This process owns one hidden synthetic window and exits after
            // receiving the expected messages or after its five-second timer.
            unsafe {
                let module = GetModuleHandleW(std::ptr::null());
                let cls = WNDCLASSW {
                    hInstance: module,
                    lpfnWndProc: Some(DefWindowProcW),
                    lpszClassName: w!("Valve001"),
                    ..Default::default()
                };
                assert_ne!(RegisterClassW(&cls), 0);
                let hwnd = CreateWindowExW(
                    0,
                    cls.lpszClassName,
                    w!("Greenline private test"),
                    WS_POPUP,
                    0,
                    0,
                    10,
                    10,
                    null_mut(),
                    null_mut(),
                    module,
                    std::ptr::null(),
                );
                assert!(!hwnd.is_null());
                assert_eq!(IsWindowVisible(hwnd), 0);
                assert!(!is_game_window(hwnd, 0));
                assert_eq!(game_window(std::process::id()), Some(hwnd));
                assert_ne!(SetTimer(hwnd, 1, 5000, None), 0);
                fs::OpenOptions::new()
                    .append(true)
                    .open(FILE)
                    .unwrap()
                    .write_all(b"GL_CHARACTER team=2\nGREENLINE_IN_GAME\n")
                    .unwrap();
                let mut got = vec![];
                let mut msg = MSG::default();
                while GetMessageW(&mut msg, hwnd, 0, 0) > 0 {
                    if msg.message == WM_TIMER {
                        break;
                    }
                    if matches!(msg.message, WM_KEYDOWN | WM_KEYUP) {
                        assert_eq!(msg.wParam, VK_RETURN as usize);
                        assert_eq!(
                            (msg.lParam as u32) >> 30,
                            if msg.message == WM_KEYUP { 3 } else { 0 }
                        );
                        got.push(msg.message);
                        if got.len() == 4 {
                            break;
                        }
                    }
                    DispatchMessageW(&msg);
                }
                assert_eq!(IsWindowVisible(hwnd), 0);
                DestroyWindow(hwnd);
                assert_eq!(got, [WM_KEYDOWN, WM_KEYUP, WM_KEYDOWN, WM_KEYUP]);
            }
            return;
        }
        fs::create_dir_all("target/samples").unwrap();
        let log = Path::new(FILE);
        fs::write(log, b"old session\n").unwrap();
        let offset = log.metadata().unwrap().len();
        let mut fixture = Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "welcome::tests::hidden_child_receives_only_two_enter_pairs",
            ])
            .env(MARKER, "1")
            .creation_flags(0x0800_0000)
            .spawn()
            .unwrap();
        advance(&mut fixture, log, offset);
        assert!(fixture.wait().unwrap().success());
    }
}
