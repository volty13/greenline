//! Windows front end. All window state belongs to this thread. Filesystem scans
//! and startup run on workers so waiting for Steam never freezes the controls.
use crate::{
    draw::Runtime,
    paint::Art,
    session::{self, Demo, Status},
    ui::{Action, Id, Session, Ui, HEIGHT, WIDTH},
};
use std::{
    cell::RefCell,
    ffi::OsString,
    mem::size_of,
    os::windows::ffi::{OsStrExt, OsStringExt},
    path::PathBuf,
    ptr::{null, null_mut},
    sync::mpsc::{self, Receiver, Sender},
    thread,
};
use windows_sys::{
    core::w,
    Win32::{
        Foundation::{HWND, POINT, RECT},
        Graphics::{Dwm::*, Gdi::*},
        System::{Com::*, DataExchange::*, LibraryLoader::GetModuleHandleW, Memory::*},
        UI::{
            Controls::Dialogs::*, HiDpi::GetDpiForSystem, Input::KeyboardAndMouse::*,
            WindowsAndMessaging::*,
        },
    },
};

const POLL: usize = 1;
const BLINK: usize = 2;
const LEAVE: u32 = 0x02a3;
const CLASS: *const u16 = w!("Greenline.ProcessF12.Launcher");
const TITLE: *const u16 = w!("Greenline / Process F12");

struct App {
    ui: Ui,
    art: Art,
    scale: f32,
    tx: Sender<Status>,
    rx: Receiver<Status>,
    closing: bool,
}
impl App {
    fn new(scale: f32) -> Result<Self, String> {
        let (tx, rx) = mpsc::channel();
        Ok(Self {
            ui: Ui::new(crate::desktop()),
            art: Art::load()?,
            scale,
            tx,
            rx,
            closing: false,
        })
    }
    fn logical(&self, point: POINT) -> (i32, i32) {
        (
            (point.x as f32 / self.scale).floor() as i32,
            (point.y as f32 / self.scale).floor() as i32,
        )
    }
    fn active(&self) -> bool {
        self.ui.scanning || self.ui.state != Session::Idle
    }
}
thread_local! {static APP:RefCell<Option<App>>=const{RefCell::new(None)};}
fn app<T>(call: impl FnOnce(&mut App) -> T) -> Option<T> {
    APP.with(|a| a.try_borrow_mut().ok()?.as_mut().map(call))
}
fn point(lp: isize) -> POINT {
    POINT {
        x: lp as i16 as i32,
        y: (lp >> 16) as i16 as i32,
    }
}
fn dirty(hwnd: HWND) {
    unsafe {
        InvalidateRect(hwnd, null(), 0);
    }
}
fn client_pos(hwnd: HWND, mut pt: POINT) -> POINT {
    unsafe {
        ScreenToClient(hwnd, &mut pt);
    }
    pt
}
fn size(scale: f32) -> (i32, i32) {
    (
        (WIDTH as f32 * scale).round() as i32,
        (HEIGHT as f32 * scale).round() as i32,
    )
}
fn scale_for(area: &RECT, dpi: u32) -> f32 {
    (dpi as f32 / 96.)
        .min((area.right - area.left - 24) as f32 / WIDTH as f32)
        .min((area.bottom - area.top - 24) as f32 / HEIGHT as f32)
        .max(0.5)
}
fn primary_area() -> RECT {
    unsafe {
        let mut area = RECT::default();
        if SystemParametersInfoW(SPI_GETWORKAREA, 0, (&mut area as *mut RECT).cast(), 0) == 0 {
            let (w, h) = crate::desktop();
            area.right = w as i32;
            area.bottom = h as i32;
        }
        area
    }
}
fn monitor_area(bounds: &RECT) -> RECT {
    unsafe {
        let monitor = MonitorFromRect(bounds, MONITOR_DEFAULTTONEAREST);
        let mut info = MONITORINFO {
            cbSize: size_of::<MONITORINFO>() as u32,
            ..Default::default()
        };
        if GetMonitorInfoW(monitor, &mut info) != 0 {
            info.rcWork
        } else {
            primary_area()
        }
    }
}
fn reposition(hwnd: HWND, bounds: &RECT, dpi: u32) {
    let area = monitor_area(bounds);
    let scale = scale_for(&area, dpi);
    let (w, h) = size(scale);
    let x = bounds.left.min(area.right - w).max(area.left);
    let y = bounds.top.min(area.bottom - h).max(area.top);
    app(|a| a.scale = scale);
    unsafe {
        SetWindowPos(hwnd, null_mut(), x, y, w, h, SWP_NOACTIVATE | SWP_NOZORDER);
    }
    dirty(hwnd)
}

fn browse(hwnd: HWND) -> Result<Option<Demo>, String> {
    let mut path = vec![0u16; 32768];
    let start = session::locate_tf()
        .map(|p| p.join("tf/demos"))
        .filter(|p| p.is_dir())
        .map(|p| p.as_os_str().encode_wide().chain([0]).collect::<Vec<_>>());
    let mut dialog = OPENFILENAMEW {
        lStructSize: size_of::<OPENFILENAMEW>() as u32,
        hwndOwner: hwnd,
        lpstrTitle: w!("Choose a trusted Process F12 recording"),
        lpstrFilter: w!("TF2 demo (*.dem)\0*.dem\0"),
        nFilterIndex: 1,
        lpstrInitialDir: start.as_ref().map_or(null(), |s| s.as_ptr()),
        lpstrFile: path.as_mut_ptr(),
        nMaxFile: path.len() as u32,
        Flags: OFN_NOCHANGEDIR
            | OFN_DONTADDTORECENT
            | OFN_FILEMUSTEXIST
            | OFN_PATHMUSTEXIST
            | OFN_EXPLORER
            | OFN_HIDEREADONLY,
        ..Default::default()
    };
    if unsafe { GetOpenFileNameW(&mut dialog) } == 0 {
        return if unsafe { CommDlgExtendedError() } == 0 {
            Ok(None)
        } else {
            Err("Windows could not open the file picker.".into())
        };
    }
    let len = path.iter().position(|&x| x == 0).unwrap_or(path.len());
    let file = PathBuf::from(OsString::from_wide(&path[..len]));
    if !file.is_absolute() {
        return Err("Choose a local .dem file.".into());
    }
    session::read_demo(&file)
        .map(Some)
        .ok_or_else(|| "Choose a finished .dem recording made on cp_process_f12.".to_owned())
}

// The clipboard is only inspected on Ctrl+V in the numeric tick field.
fn paste_tick(hwnd: HWND) -> Option<u32> {
    if app(|a| a.ui.focus == Some(Id::Tick) && a.ui.menu.is_none()) != Some(true) {
        return None;
    }
    unsafe {
        const CF_UNICODETEXT: u32 = 13;
        if OpenClipboard(hwnd) == 0 {
            return None;
        }
        let mut result = None;
        let obj = GetClipboardData(CF_UNICODETEXT);
        if !obj.is_null() {
            let n = (GlobalSize(obj) / 2).min(16);
            let p = GlobalLock(obj).cast::<u16>();
            if !p.is_null() {
                let chars = std::slice::from_raw_parts(p, n);
                if let Some(len) = chars.iter().position(|&x| x == 0) {
                    let text = String::from_utf16_lossy(&chars[..len]);
                    let digits = text.trim();
                    if digits.len() <= 7 && digits.bytes().all(|b| b.is_ascii_digit()) {
                        result = digits.parse().ok()
                    }
                }
                GlobalUnlock(obj);
            }
        }
        CloseClipboard();
        result
    }
}
fn caret(hwnd: HWND) {
    let needs = app(|a| a.ui.focus == Some(Id::Tick) && a.ui.menu.is_none()).unwrap_or(false);
    unsafe {
        if needs {
            SetTimer(hwnd, BLINK, 530, None);
        } else {
            KillTimer(hwnd, BLINK);
        }
    }
}
fn request_close(hwnd: HWND) {
    // If the player closes this window during loading, allow the local welcome
    // helper to finish. Closing the launcher never closes the game.
    let pending = app(|a| {
        a.closing = true;
        matches!(a.ui.state, Session::Opening | Session::Loading)
    })
    .unwrap_or(false);
    unsafe {
        if pending {
            ShowWindow(hwnd, SW_HIDE);
        } else {
            DestroyWindow(hwnd);
        }
    }
}
fn action(hwnd: HWND, what: Action) {
    match what {
        Action::Quit => {
            request_close(hwnd);
            return;
        }
        Action::Minimize => unsafe {
            ShowWindow(hwnd, SW_MINIMIZE);
        },
        Action::Browse => match browse(hwnd) {
            Ok(Some(d)) => {
                app(|a| a.ui.add_demo(d));
            }
            Err(e) => crate::message(hwnd, &e),
            _ => (),
        },
        Action::Scan => {
            let Some(tx) = app(|a| a.tx.clone()) else {
                return;
            };
            let scan = thread::Builder::new()
                .name("Greenline library".into())
                .spawn(move || {
                    let demos = session::locate_tf()
                        .map(|root| session::library(&root))
                        .unwrap_or_default();
                    let _ = tx.send(Status::Library(demos));
                });
            if scan.is_err() {
                app(|a| a.ui.scanned(vec![]));
            } else {
                unsafe {
                    SetTimer(hwnd, POLL, 180, None);
                }
            }
        }
        Action::Launch => {
            let Some((tx, plan)) = app(|a| (a.tx.clone(), a.ui.plan())) else {
                return;
            };
            match plan {
                Err(e) => crate::message(hwnd, &e),
                Ok(plan) => {
                    app(|a| {
                        a.ui.blur();
                        a.ui.state = Session::Opening;
                    });
                    let worker = thread::Builder::new()
                        .name("Greenline session".into())
                        .spawn(move || {
                            let result = session::launch(&plan, Some(&tx));
                            let _ = tx.send(Status::Ended(result));
                        });
                    if worker.is_err() {
                        app(|a| a.ui.state = Session::Idle);
                        crate::message(hwnd, "Windows could not start the session.");
                    } else {
                        unsafe {
                            SetTimer(hwnd, POLL, 180, None);
                        }
                    }
                }
            }
        }
        Action::None => (),
    }
    caret(hwnd);
    dirty(hwnd)
}
fn poll(hwnd: HWND) {
    while let Some(Some(state)) = app(|a| a.rx.try_recv().ok()) {
        let closing = app(|a| a.closing).unwrap_or(false);
        match state {
            Status::Library(files) => {
                app(|a| a.ui.scanned(files));
            }
            Status::Opened => {
                app(|a| a.ui.state = Session::Loading);
                if !closing {
                    unsafe {
                        ShowWindow(hwnd, SW_SHOWMINNOACTIVE);
                    }
                }
            }
            Status::Ready => {
                app(|a| a.ui.state = Session::Running);
                if closing {
                    request_close(hwnd);
                    return;
                }
            }
            Status::Ended(result) => {
                app(|a| {
                    a.ui.state = Session::Idle;
                    a.ui.blur();
                });
                if closing {
                    request_close(hwnd);
                    return;
                }
                unsafe {
                    if IsIconic(hwnd) != 0 {
                        ShowWindow(hwnd, SW_RESTORE);
                    }
                }
                if let Err(e) = result {
                    crate::message(hwnd, &e)
                }
            }
        }
        dirty(hwnd);
    }
    if app(|a| a.active()) == Some(false) {
        unsafe {
            KillTimer(hwnd, POLL);
        }
    }
}
fn key(hwnd: HWND, vkey: u16, lp: isize) {
    if lp & (1 << 30) != 0 && matches!(vkey, VK_ESCAPE | VK_RETURN | VK_SPACE) {
        return;
    }
    let (shift, ctrl) = unsafe {
        (
            GetKeyState(VK_SHIFT as i32) < 0,
            GetKeyState(VK_CONTROL as i32) < 0,
        )
    };
    if ctrl && vkey == VK_V {
        if let Some(tick) = paste_tick(hwnd) {
            app(|a| a.ui.set_tick(tick));
            dirty(hwnd)
        }
        return;
    }
    if let Some(what) = app(|a| a.ui.key(vkey, shift, ctrl)) {
        action(hwnd, what)
    }
}
unsafe extern "system" fn window_proc(hwnd: HWND, msg: u32, wp: usize, lp: isize) -> isize {
    match msg {
        WM_CLOSE => request_close(hwnd),
        WM_DESTROY => PostQuitMessage(0),
        WM_ERASEBKGND => return 1,
        WM_PAINT => {
            let mut ps = PAINTSTRUCT::default();
            let dc = BeginPaint(hwnd, &mut ps);
            if !dc.is_null() && IsIconic(hwnd) == 0 {
                if let Some(Ok(frame)) = app(|a| a.art.frame(&a.ui, a.scale)) {
                    frame.show(dc)
                }
            }
            EndPaint(hwnd, &ps);
        }
        WM_DPICHANGED if lp != 0 => reposition(hwnd, &*(lp as *const RECT), wp as u16 as u32),
        WM_DISPLAYCHANGE => {
            let desktop = crate::desktop();
            app(|a| {
                let selected = a.ui.sizes[a.ui.resolution];
                a.ui.sizes = session::resolutions(desktop);
                a.ui.resolution = a.ui.sizes.iter().position(|&x| x == selected).unwrap_or(0);
                a.ui.blur();
            });
            let mut bounds = RECT::default();
            if IsIconic(hwnd) == 0 && GetWindowRect(hwnd, &mut bounds) != 0 {
                reposition(
                    hwnd,
                    &bounds,
                    windows_sys::Win32::UI::HiDpi::GetDpiForWindow(hwnd),
                );
            }
        }
        WM_NCHITTEST => {
            let pt = client_pos(hwnd, point(lp));
            if app(|a| {
                let (x, y) = a.logical(pt);
                a.ui.drag(x, y)
            }) == Some(true)
            {
                return HTCAPTION as isize;
            }
            return HTCLIENT as isize;
        }
        WM_NCLBUTTONDBLCLK if wp == HTCAPTION as usize => return 0,
        WM_SETCURSOR if lp as u16 == HTCLIENT as u16 => {
            let mut pt = POINT::default();
            GetCursorPos(&mut pt);
            pt = client_pos(hwnd, pt);
            let id = app(|a| {
                let (x, y) = a.logical(pt);
                a.ui.hit(x, y)
            })
            .flatten();
            let kind = match id {
                Some(Id::Tick) => IDC_IBEAM,
                Some(_) => IDC_HAND,
                None => IDC_ARROW,
            };
            SetCursor(LoadCursorW(null_mut(), kind));
            return 1;
        }
        WM_LBUTTONDOWN => {
            SetFocus(hwnd);
            SetCapture(hwnd);
            app(|a| {
                let (x, y) = a.logical(point(lp));
                a.ui.press(x, y)
            });
            dirty(hwnd)
        }
        WM_LBUTTONUP => {
            if GetCapture() == hwnd {
                let chosen = app(|a| {
                    let (x, y) = a.logical(point(lp));
                    a.ui.release(x, y)
                });
                ReleaseCapture();
                if let Some(what) = chosen {
                    action(hwnd, what)
                }
            }
        }
        WM_CAPTURECHANGED => {
            app(|a| a.ui.pressed = None);
            dirty(hwnd);
        }
        WM_MOUSEWHEEL => {
            let delta = -((wp >> 16) as i16 as i32) / 120;
            if app(|a| {
                a.ui.scroll(delta);
                a.ui.menu.is_some()
            }) == Some(true)
            {
                dirty(hwnd)
            }
        }
        WM_MOUSEMOVE => {
            let mut track = TRACKMOUSEEVENT {
                cbSize: size_of::<TRACKMOUSEEVENT>() as u32,
                dwFlags: TME_LEAVE,
                hwndTrack: hwnd,
                dwHoverTime: 0,
            };
            TrackMouseEvent(&mut track);
            if app(|a| {
                let (x, y) = a.logical(point(lp));
                let hover = a.ui.hit(x, y);
                let changed = hover != a.ui.hover;
                a.ui.hover = hover;
                changed
            }) == Some(true)
            {
                dirty(hwnd)
            }
        }
        LEAVE => {
            if app(|a| a.ui.hover.take()).flatten().is_some() {
                dirty(hwnd)
            }
        }
        WM_KILLFOCUS => {
            app(|a| a.ui.blur());
            KillTimer(hwnd, BLINK);
            dirty(hwnd)
        }
        WM_KEYDOWN => key(hwnd, wp as u16, lp),
        WM_CHAR if (48..=57).contains(&wp) => {
            app(|a| a.ui.char_typed(wp as u8 as char));
            caret(hwnd);
            dirty(hwnd)
        }
        WM_TIMER if wp == POLL => poll(hwnd),
        WM_TIMER if wp == BLINK => {
            if app(|a| {
                let active = a.ui.focus == Some(Id::Tick) && !a.ui.select_all;
                if active {
                    a.ui.blink = !a.ui.blink
                }
                active
            }) == Some(true)
            {
                dirty(hwnd)
            }
        }
        _ => return DefWindowProcW(hwnd, msg, wp, lp),
    }
    0
}

fn create_window(area: &RECT, scale: f32) -> Result<HWND, String> {
    unsafe {
        let instance = GetModuleHandleW(null());
        let icon = |size| {
            LoadImageW(
                instance,
                101usize as *const u16,
                IMAGE_ICON,
                size,
                size,
                LR_SHARED,
            )
        };
        let class = WNDCLASSEXW {
            cbSize: size_of::<WNDCLASSEXW>() as u32,
            style: CS_HREDRAW | CS_VREDRAW | CS_DROPSHADOW,
            lpfnWndProc: Some(window_proc),
            hInstance: instance,
            hIcon: icon(GetSystemMetrics(SM_CXICON)),
            hIconSm: icon(GetSystemMetrics(SM_CXSMICON)),
            hCursor: LoadCursorW(null_mut(), IDC_ARROW),
            lpszClassName: CLASS,
            ..Default::default()
        };
        if RegisterClassExW(&class) == 0 {
            return Err("Windows could not register Greenline.".into());
        }
        let (w, h) = size(scale);
        let x = area.left + (area.right - area.left - w) / 2;
        let y = area.top + (area.bottom - area.top - h) / 2;
        let hwnd = CreateWindowExW(
            WS_EX_APPWINDOW,
            CLASS,
            TITLE,
            WS_POPUP | WS_MINIMIZEBOX | WS_SYSMENU,
            x,
            y,
            w,
            h,
            null_mut(),
            null_mut(),
            instance,
            null(),
        );
        if hwnd.is_null() {
            return Err("Windows could not create the Greenline window.".into());
        }
        let rounded = DWMWCP_ROUND;
        DwmSetWindowAttribute(
            hwnd,
            DWMWA_WINDOW_CORNER_PREFERENCE as u32,
            (&rounded as *const i32).cast(),
            size_of::<i32>() as u32,
        );
        Ok(hwnd)
    }
}
fn pump(hwnd: HWND) -> Result<(), String> {
    unsafe {
        ShowWindow(hwnd, SW_SHOWNORMAL);
        UpdateWindow(hwnd);
        let mut msg = MSG::default();
        loop {
            match GetMessageW(&mut msg, null_mut(), 0, 0) {
                0 => return Ok(()),
                -1 => return Err("Windows could not read the next input event.".into()),
                _ => {
                    TranslateMessage(&msg);
                    DispatchMessageW(&msg);
                }
            }
        }
    }
}
pub fn run() -> Result<(), String> {
    let _runtime = Runtime::open()?;
    let area = primary_area();
    let scale = scale_for(&area, unsafe { GetDpiForSystem() });
    APP.set(Some(App::new(scale)?));
    let com = unsafe { CoInitializeEx(null(), COINIT_APARTMENTTHREADED as u32) };
    let result = create_window(&area, scale).and_then(pump);
    APP.take();
    if com >= 0 {
        unsafe {
            CoUninitialize();
        }
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn hidden_native_window_and_keyboard() {
        // Never show or focus the test window, access user demos, or start a game.
        let _runtime = Runtime::open().unwrap();
        let mut state = App::new(1.).unwrap();
        state.ui.scanned(vec![]);
        APP.set(Some(state));
        let hwnd = create_window(&primary_area(), 1.).unwrap();
        unsafe {
            assert_eq!(IsWindowVisible(hwnd), 0);
            let mut bounds = RECT::default();
            assert_ne!(GetClientRect(hwnd, &mut bounds), 0);
            assert_eq!((bounds.right, bounds.bottom), (WIDTH, HEIGHT));
            let key = |k: u16| SendMessageW(hwnd, WM_KEYDOWN, k as usize, 0);
            // SendMessageW supplies a virtual key but inherits the thread's
            // real modifier state. A held Shift legitimately tabs backwards.
            let reverse = GetKeyState(VK_SHIFT as i32) < 0;
            key(VK_TAB);
            if reverse {
                assert_eq!(app(|a| a.ui.focus), Some(Some(Id::Close)));
                app(|a| a.ui.key(VK_TAB, false, false));
            }
            assert_eq!(app(|a| a.ui.focus), Some(Some(Id::Local)));
            key(VK_RIGHT);
            assert_eq!(app(|a| a.ui.demo), Some(true));
            key(VK_LEFT);
            assert_eq!(app(|a| a.ui.demo), Some(false));
            SendMessageW(hwnd, WM_PAINT, 0, 0);
            assert_eq!(IsWindowVisible(hwnd), 0);
            DestroyWindow(hwnd);
        }
        APP.take();
    }
}
