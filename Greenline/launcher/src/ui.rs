//! Interaction model and logical layout shared by the real client and off-screen tests.
use crate::{
    draw::{r, Rect},
    session::{self, Demo, Mode, Plan, Size, CLASSES, VIEWS},
};
use windows_sys::Win32::UI::Input::KeyboardAndMouse::*;

pub const WIDTH: i32 = 890;
pub const HEIGHT: i32 = 604;
pub const LEFT: i32 = 38;
pub const RIGHT: i32 = WIDTH - LEFT;
pub const ROW: i32 = 34;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Id {
    Min,
    Close,
    Local,
    Playback,
    Class,
    Team(usize),
    Resolution,
    Recording,
    Browse,
    Tick,
    Last,
    View,
    Weapon,
    Pause,
    Launch,
    Choice(usize),
    Up,
    Down,
}
use Id::*;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Action {
    None,
    Quit,
    Minimize,
    Browse,
    Launch,
    Scan,
}
#[derive(Clone, Copy, PartialEq)]
pub enum Session {
    Idle,
    Opening,
    Loading,
    Running,
}
#[derive(Clone, Copy)]
pub struct Menu {
    pub id: Id,
    pub area: Rect,
    pub mark: usize,
    pub first: usize,
    pub visible: usize,
    pub total: usize,
}
impl Menu {
    pub fn overflow(&self) -> bool {
        self.visible < self.total
    }
    pub fn row(&self, i: usize) -> Rect {
        let d = self.area;
        let y = d.y + 6 + if self.overflow() { 22 } else { 0 };
        r(d.x + 6, y + (i - self.first) as i32 * ROW, d.w - 12, ROW)
    }
    pub fn arrow(&self, top: bool) -> Rect {
        let d = self.area;
        r(
            d.x + 6,
            if top { d.y + 5 } else { d.y + d.h - 27 },
            d.w - 12,
            22,
        )
    }
    pub fn hit(&self, x: i32, y: i32) -> Option<Id> {
        if self.overflow() {
            if self.arrow(true).hit(x, y) && self.first > 0 {
                return Some(Up);
            }
            if self.arrow(false).hit(x, y) && self.first + self.visible < self.total {
                return Some(Down);
            }
        }
        (self.first..self.first + self.visible)
            .find(|&i| self.row(i).hit(x, y))
            .map(Choice)
    }
    pub fn move_mark(&mut self, delta: i32) {
        self.mark = (self.mark as i32 + delta).clamp(0, self.total as i32 - 1) as usize;
        if self.mark < self.first {
            self.first = self.mark
        }
        if self.mark >= self.first + self.visible {
            self.first = self.mark + 1 - self.visible
        }
    }
    fn scroll(&mut self, delta: i32) {
        self.first =
            (self.first as i32 + delta).clamp(0, (self.total - self.visible) as i32) as usize;
        self.mark = self.mark.clamp(self.first, self.first + self.visible - 1);
    }
}

pub struct Ui {
    pub demos: Vec<Demo>,
    pub recording: usize,
    pub scanned: bool,
    pub scanning: bool,
    pub demo: bool,
    pub class: usize,
    pub team: usize,
    pub sizes: Vec<Size>,
    pub resolution: usize,
    pub tick: String,
    pub view: usize,
    pub weapon: bool,
    pub pause: bool,
    pub menu: Option<Menu>,
    pub focus: Option<Id>,
    pub keyboard: bool,
    pub hover: Option<Id>,
    pub pressed: Option<Id>,
    pub cursor: usize,
    pub select_all: bool,
    pub blink: bool,
    pub state: Session,
}
impl Ui {
    pub fn new(desktop: Size) -> Self {
        Self {
            demos: vec![],
            recording: 0,
            scanned: false,
            scanning: false,
            demo: false,
            class: 0,
            team: 0,
            sizes: session::resolutions(desktop),
            resolution: 0,
            tick: "0".into(),
            view: 0,
            weapon: true,
            pause: false,
            menu: None,
            focus: None,
            keyboard: false,
            hover: None,
            pressed: None,
            cursor: 1,
            select_all: false,
            blink: true,
            state: Session::Idle,
        }
    }
    pub fn current(&self) -> Option<&Demo> {
        self.demos.get(self.recording)
    }
    pub fn preset(&self) -> Option<u32> {
        self.current()?.scene_tick()
    }
    pub fn set_demo(&mut self, index: usize) {
        self.recording = index;
        self.set_tick(self.preset().unwrap_or_default());
    }
    pub fn add_demo(&mut self, demo: Demo) {
        self.demos.retain(|d| d.path != demo.path);
        self.demos.insert(0, demo);
        self.menu = None;
        self.set_demo(0)
    }
    pub fn scanned(&mut self, mut demos: Vec<Demo>) {
        self.scanning = false;
        self.scanned = true;
        if self.demos.is_empty() {
            self.demos = demos;
            self.set_demo(0)
        } else {
            // A file can be chosen manually while the library is being read.
            demos.retain(|d| !self.demos.iter().any(|e| e.path == d.path));
            self.demos.extend(demos);
        }
    }
    pub fn set_tick(&mut self, value: u32) {
        self.tick = value.to_string();
        self.cursor = self.tick.len();
        self.blink = true;
        self.select_all = false;
    }
    pub fn tick_value(&self) -> Option<u32> {
        let max = self.current()?.ticks;
        let tick = if self.tick.is_empty() {
            0
        } else {
            self.tick.parse().ok()?
        };
        (tick < max).then_some(tick)
    }
    pub fn plan(&self) -> Result<Plan, String> {
        let mode = if !self.demo {
            Mode::Practice {
                team: self.team,
                class: self.class,
            }
        } else {
            let demo = self
                .current()
                .ok_or("Choose a Process F12 recording to play.")?
                .clone();
            let tick = self
                .tick_value()
                .ok_or_else(|| format!("Enter a tick from 0 to {}.", demo.ticks - 1))?;
            Mode::Playback {
                demo,
                tick,
                view: self.view,
                weapon: self.weapon,
                pause: self.pause,
            }
        };
        Ok(Plan {
            mode,
            desktop: self.sizes[0],
            size: self.sizes[self.resolution],
        })
    }
    pub fn hero(&self) -> i32 {
        if self.demo {
            202
        } else {
            292
        }
    }
    pub fn area(&self, id: Id) -> Rect {
        match id {
            Min => r(WIDTH - 98, 18, 34, 34),
            Close => r(WIDTH - 54, 18, 34, 34),
            Local => r(LEFT, self.hero(), 122, 66),
            Playback => r(194, self.hero(), 112, 66),
            Class => r(LEFT, 416, 251, 48),
            Team(i) => r(319 + 126 * i as i32, 416, 126, 48),
            Resolution if !self.demo => r(601, 416, 251, 48),
            Recording => r(LEFT, 313, 440, 44),
            Browse => r(490, 313, 126, 44),
            Tick => r(644, 313, 208, 44),
            Last => r(727, 281, 125, 30),
            View => r(LEFT, 408, 250, 44),
            Resolution => r(313, 408, 251, 44),
            Weapon => r(591, 382, 261, 40),
            Pause => r(591, 425, 261, 40),
            Launch => r(643, 524, 209, 54),
            _ => r(0, 0, 0, 0),
        }
    }
    pub fn enabled(&self, id: Id) -> bool {
        if matches!(id, Min | Close) {
            return true;
        }
        if self.state != Session::Idle {
            return false;
        }
        match id {
            Last => self.preset().is_some(),
            Tick | Recording => self.current().is_some(),
            Weapon => self.view != 2,
            Launch => !self.demo || self.current().is_some(),
            _ => true,
        }
    }
    fn fields(&self) -> Vec<Id> {
        let mut v = vec![Local, Playback];
        if self.demo {
            v.extend([
                Recording, Browse, Tick, Last, View, Resolution, Weapon, Pause,
            ]);
        } else {
            v.extend([Class, Team(0), Team(1), Resolution]);
        }
        v.extend([Launch, Min, Close]);
        v.retain(|&id| self.enabled(id));
        v
    }
    pub fn hit(&self, x: i32, y: i32) -> Option<Id> {
        if let Some(menu) = &self.menu {
            return menu.hit(x, y);
        }
        self.fields()
            .into_iter()
            .find(|&id| self.area(id).hit(x, y))
    }
    pub fn drag(&self, x: i32, y: i32) -> bool {
        self.menu.is_none() && y < self.hero() && self.hit(x, y).is_none()
    }
    pub fn index(&self, id: Id) -> usize {
        match id {
            Class => self.class,
            Resolution => self.resolution,
            Recording => self.recording,
            View => self.view,
            _ => 0,
        }
    }
    pub fn option(&self, id: Id, i: usize) -> String {
        match id {
            Class => CLASSES[i].0.into(),
            View => VIEWS[i].into(),
            Resolution => {
                let (w, h) = self.sizes[i];
                format!("{w} × {h}")
            }
            Recording => self.demos.get(i).map(Demo::name).unwrap_or_else(|| {
                if self.scanning {
                    "Looking for demos…"
                } else {
                    "Choose a Process F12 demo"
                }
                .to_owned()
            }),
            _ => String::new(),
        }
    }
    fn open(&mut self, id: Id) {
        let total = match id {
            Class => CLASSES.len(),
            Recording => self.demos.len(),
            Resolution => self.sizes.len(),
            View => VIEWS.len(),
            _ => return,
        };
        if total == 0 {
            return;
        }
        let a = self.area(id);
        let visible = total.min(if id == Recording { 7 } else { 9 });
        let h = visible as i32 * ROW + 12 + if total > visible { 44 } else { 0 };
        let y = if a.y + a.h + 8 + h < HEIGHT - 12 {
            a.y + a.h + 8
        } else {
            a.y - 8 - h
        };
        let w = if id == Recording { 578 } else { a.w };
        let mark = self.index(id);
        let first = mark.saturating_sub(visible / 2).min(total - visible);
        self.menu = Some(Menu {
            id,
            area: r(a.x, y, w, h),
            mark,
            first,
            visible,
            total,
        });
        self.hover = None;
    }
    pub fn scroll(&mut self, delta: i32) {
        if let Some(menu) = &mut self.menu {
            menu.scroll(delta);
            self.hover = None;
        }
    }
    pub fn blur(&mut self) {
        self.menu = None;
        self.pressed = None;
        self.hover = None;
        self.change_focus(None, false);
    }
    fn change_focus(&mut self, id: Option<Id>, keyboard: bool) {
        if self.focus == Some(Tick) && self.tick.is_empty() {
            self.set_tick(0)
        }
        self.focus = id;
        self.keyboard = keyboard;
        self.blink = true;
        self.select_all = id == Some(Tick);
        self.cursor = self.tick.len();
    }
    pub fn activate(&mut self, id: Option<Id>, keyboard: bool) -> Action {
        if let Some(menu) = self.menu {
            match id {
                Some(Choice(i)) if i < menu.total => match menu.id {
                    Class => self.class = i,
                    View => self.view = i,
                    Recording => self.set_demo(i),
                    Resolution => self.resolution = i,
                    _ => (),
                },
                Some(Up | Down) => {
                    self.scroll(if id == Some(Up) { -1 } else { 1 });
                    return Action::None;
                }
                _ => (),
            }
            self.menu = None;
            self.hover = None;
            return Action::None;
        }
        self.change_focus(id, keyboard);
        let Some(id) = id.filter(|&k| self.enabled(k)) else {
            return Action::None;
        };
        match id {
            Min => return Action::Minimize,
            Close => return Action::Quit,
            Local => self.demo = false,
            Playback => {
                self.demo = true;
                if !self.scanned && !self.scanning {
                    self.scanning = true;
                    return Action::Scan;
                }
            }
            Class | Recording | Resolution | View => self.open(id),
            Team(i) => self.team = i,
            Browse => return Action::Browse,
            Last => {
                let t = self.preset().unwrap_or(0);
                self.set_tick(if self.tick_value() == Some(t) { 0 } else { t })
            }
            Pause => self.pause = !self.pause,
            Weapon => self.weapon = !self.weapon,
            Launch => return Action::Launch,
            _ => (),
        }
        Action::None
    }
    pub fn press(&mut self, x: i32, y: i32) {
        self.pressed = self.hit(x, y)
    }
    pub fn release(&mut self, x: i32, y: i32) -> Action {
        let id = self.hit(x, y);
        if id == self.pressed.take() {
            if id == Some(Tick) && self.focus == Some(Tick) {
                self.select_all = false;
                self.blink = true;
                self.cursor = (((x - self.area(Tick).x - 13).max(0) as f32 / 9.3).round() as usize)
                    .min(self.tick.len());
                return Action::None;
            }
            self.activate(id, false)
        } else {
            Action::None
        }
    }
    pub fn char_typed(&mut self, c: char) {
        if self.focus != Some(Tick) || self.menu.is_some() || !c.is_ascii_digit() {
            return;
        }
        self.blink = true;
        if self.select_all {
            self.tick.clear();
            self.cursor = 0;
            self.select_all = false
        }
        if self.tick.len() < 7 {
            self.tick.insert(self.cursor, c);
            self.cursor += 1;
        }
    }
    pub fn key(&mut self, k: u16, shift: bool, ctrl: bool) -> Action {
        self.keyboard = true;
        self.hover = None;
        self.blink = true;
        if let Some(mut menu) = self.menu {
            match k {
                VK_ESCAPE => {
                    self.menu = None;
                    return Action::None;
                }
                VK_RETURN | VK_SPACE => return self.activate(Some(Choice(menu.mark)), true),
                VK_UP => menu.move_mark(-1),
                VK_DOWN => menu.move_mark(1),
                VK_PRIOR => menu.move_mark(-(menu.visible as i32)),
                VK_NEXT => menu.move_mark(menu.visible as i32),
                VK_HOME => menu.move_mark(-(menu.total as i32)),
                VK_END => menu.move_mark(menu.total as i32),
                VK_TAB => {
                    self.menu = None;
                    return self.key(k, shift, ctrl);
                }
                _ => (),
            }
            self.menu = Some(menu);
            return Action::None;
        }
        if k == VK_TAB {
            let list = self.fields();
            let index = self.focus.and_then(|id| list.iter().position(|&i| i == id));
            let next = if shift {
                (index.unwrap_or(0) + list.len() - 1) % list.len()
            } else {
                index.map_or(0, |i| (i + 1) % list.len())
            };
            self.change_focus(Some(list[next]), true);
            return Action::None;
        }
        if k == VK_ESCAPE {
            if self.focus.is_none() {
                return Action::Quit;
            }
            self.change_focus(None, false);
            return Action::None;
        }
        if self.focus == Some(Tick) {
            match k {
                VK_A if ctrl => self.select_all = true,
                VK_BACK | VK_DELETE if self.select_all => {
                    self.tick.clear();
                    self.cursor = 0;
                    self.select_all = false
                }
                VK_BACK if self.cursor > 0 => {
                    self.cursor -= 1;
                    self.tick.remove(self.cursor);
                }
                VK_DELETE if self.cursor < self.tick.len() => {
                    self.tick.remove(self.cursor);
                }
                VK_HOME | VK_END | VK_LEFT | VK_RIGHT => {
                    self.cursor = match k {
                        VK_HOME => 0,
                        VK_END => self.tick.len(),
                        VK_LEFT if self.select_all => 0,
                        VK_RIGHT if self.select_all => self.tick.len(),
                        VK_LEFT => self.cursor.saturating_sub(1),
                        _ => (self.cursor + 1).min(self.tick.len()),
                    };
                    self.select_all = false;
                }
                VK_UP | VK_DOWN => {
                    let step = if shift { 100 } else { 1 };
                    let t = self.tick_value().unwrap_or(0);
                    self.set_tick(if k == VK_UP {
                        (t + step).min(self.current().map_or(0, |d| d.ticks - 1))
                    } else {
                        t.saturating_sub(step)
                    })
                }
                VK_RETURN => self.change_focus(Some(Launch), true),
                _ => (),
            }
            return Action::None;
        }
        match (k, self.focus) {
            (VK_RETURN | VK_SPACE, Some(id)) => return self.activate(Some(id), true),
            (VK_RETURN, None) => return self.activate(Some(Launch), true),
            (VK_LEFT | VK_RIGHT, Some(Team(i))) => return self.activate(Some(Team(1 - i)), true),
            (VK_LEFT | VK_RIGHT, Some(Local | Playback)) => {
                return self.activate(Some(if self.demo { Local } else { Playback }), true)
            }
            (VK_DOWN | VK_UP, Some(id)) => self.open(id),
            _ => (),
        }
        Action::None
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn click(ui: &mut Ui, id: Id) -> Action {
        let d = ui.area(id);
        ui.press(d.cx(), d.cy());
        ui.release(d.cx(), d.cy())
    }
    fn demo_ui() -> Ui {
        let mut ui = Ui::new((2560, 1440));
        assert_eq!(click(&mut ui, Playback), Action::Scan);
        ui.scanned(
            (0..40)
                .map(|i| Demo {
                    path: format!("test-{i}.dem").into(),
                    ticks: 12345,
                    seconds: 190,
                })
                .collect(),
        );
        ui
    }
    #[test]
    fn mouse_and_keyboard_choices() {
        let mut ui = Ui::new((1920, 1080));
        assert!(matches!(
            ui.plan().unwrap().mode,
            Mode::Practice { team: 0, class: 0 }
        ));
        click(&mut ui, Class);
        let menu = ui.menu.unwrap();
        let d = menu.row(6);
        ui.press(d.cx(), d.cy());
        ui.release(d.cx(), d.cy());
        click(&mut ui, Team(1));
        assert!(matches!(
            ui.plan().unwrap().mode,
            Mode::Practice { team: 1, class: 6 }
        ));
        click(&mut ui, Resolution);
        ui.key(VK_DOWN, false, false);
        ui.key(VK_RETURN, false, false);
        assert_eq!(ui.plan().unwrap().size, (1600, 900));
        assert_eq!(click(&mut ui, Launch), Action::Launch);
    }
    #[test]
    fn numeric_entry_and_menu_bounds() {
        let mut ui = demo_ui();
        click(&mut ui, Recording);
        ui.key(VK_END, false, false);
        let m = ui.menu.unwrap();
        assert_eq!(m.first + m.visible, m.total);
        assert_eq!(m.mark, 39);
        assert!(m.area.y > 0);
        ui.key(VK_RETURN, false, false);
        assert_eq!(ui.recording, 39);
        click(&mut ui, Tick);
        for c in "12345;bad".chars() {
            ui.char_typed(c)
        }
        assert_eq!(&ui.tick, "12345");
        assert!(ui.plan().is_err());
        ui.key(VK_BACK, false, false);
        ui.key(VK_UP, true, false);
        assert_eq!(ui.tick_value(), Some(1334));
        ui.key(VK_A, false, true);
        ui.char_typed('8');
        click(&mut ui, Pause);
        assert!(matches!(
            ui.plan().unwrap().mode,
            Mode::Playback {
                tick: 8,
                pause: true,
                ..
            }
        ));
        click(&mut ui, View);
        ui.key(VK_END, false, false);
        ui.key(VK_RETURN, false, false);
        assert_eq!(ui.view, 2);
        assert!(!ui.enabled(Weapon));
        click(&mut ui, Local);
        click(&mut ui, Playback);
        assert_eq!(ui.tick_value(), Some(8));
    }
    #[test]
    fn no_recording_and_busy_states() {
        let mut ui = Ui::new((1366, 768));
        click(&mut ui, Playback);
        assert!(!ui.enabled(Launch));
        assert!(ui.plan().is_err());
        let preset = Demo {
            path: "rec_2026-10-04_21-21-39.dem".into(),
            ticks: 30000,
            seconds: 500,
        };
        ui.add_demo(preset.clone());
        ui.scanned(vec![preset]);
        assert_eq!(ui.demos.len(), 1);
        assert_eq!(
            ui.tick_value(),
            Some(if cfg!(feature = "mid") { 12797 } else { 24150 })
        );
        click(&mut ui, Last);
        assert_eq!(ui.tick_value(), Some(0));
        ui.state = Session::Opening;
        assert!(!ui.enabled(Launch));
        assert_eq!(ui.key(VK_RETURN, false, false), Action::None);
    }
}
