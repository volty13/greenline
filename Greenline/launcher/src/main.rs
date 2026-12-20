#![cfg_attr(not(test), windows_subsystem = "windows")]

mod draw;
mod paint;
mod session;
mod ui;
mod welcome;
mod window;

use std::{env, ptr::null_mut};
use windows_sys::{
    core::w,
    Win32::{Foundation::HWND, UI::WindowsAndMessaging::*},
};

fn message(hwnd: HWND, s: &str) {
    let msg: Vec<_> = s.encode_utf16().chain([0]).collect();
    unsafe {
        MessageBoxW(
            hwnd,
            msg.as_ptr(),
            w!("Greenline / Process F12"),
            MB_OK | MB_ICONINFORMATION,
        );
    }
}
fn desktop() -> session::Size {
    unsafe {
        (
            GetSystemMetrics(SM_CXSCREEN) as u32,
            GetSystemMetrics(SM_CYSCREEN) as u32,
        )
    }
}
fn main() {
    let mut args = env::args_os().skip(1);
    let result = match (args.next(), args.next()) {
        (Some(a), None) if a == "--play" => {
            session::launch(&session::Plan::direct(desktop()), None)
        }
        (None, None) => window::run(),
        _ => Err("Open Greenline.exe or use --play to enter RED last directly.".into()),
    };
    if let Err(e) = result {
        message(null_mut(), &e)
    }
}
