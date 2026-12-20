//! The whole window lives in logical pixels, scaled for per-monitor DPI by draw.
use crate::{
    draw::{r, Align::*, Canvas, Face::*, Image, Rect},
    session::TEAMS,
    ui::{Id::*, *},
};

const PAPER: u32 = 0xfff8f9f5;
const WHITE: u32 = 0xffffffff;
const INK: u32 = 0xff102f28;
const TONE: u32 = 0xff485c55;
const SECONDARY: u32 = 0xff62756e;
const LINE: u32 = 0xffdce2da;
const FIELD: u32 = 0xffcbd6cc;
const PALE: u32 = 0xffe6f3e7;
const PINE: u32 = 0xff104537;
const LEAF: u32 = 0xff187453;
const LIME: u32 = 0xffd0fa58;
const MUTED: u32 = 0xff8c9c96;
const ACTIVE: u32 = 0xff168059;

pub struct Art {
    cover: Image,
    cache: Option<(i32, f32, Image)>,
}
impl Art {
    pub fn load() -> Result<Self, String> {
        Ok(Self {
            cover: Image::cover()?,
            cache: None,
        })
    }
    pub fn frame(&mut self, ui: &Ui, scale: f32) -> Result<Image, String> {
        let h = ui.hero();
        if !matches!(&self.cache,Some((ht,s,_)) if *ht==h && *s==scale) {
            let base = Image::paint(WIDTH, h, scale, |p| hero(p, &self.cover, h))?;
            self.cache = Some((h, scale, base));
        }
        let (_, _, cover) = self.cache.as_ref().unwrap();
        Image::paint(WIDTH, HEIGHT, scale, |p| {
            p.clear(PAPER);
            p.layer(cover, r(0, 0, WIDTH, h));
            controls(p, ui);
            tabs(p, ui);
            if ui.demo {
                demo(p, ui)
            } else {
                practice(p, ui)
            }
            footer(p, ui);
            if ui.keyboard && ui.menu.is_none() {
                if let Some(id) = ui.focus.filter(|&id| id != Tick) {
                    let d = ui.area(id);
                    let d = if matches!(id, Local | Playback) {
                        r(d.x - 5, d.y + 10, d.w + 10, d.h - 20)
                    } else {
                        d.grow(4)
                    };
                    p.boxx(
                        d,
                        11,
                        0,
                        if matches!(id, Close | Min) {
                            LIME
                        } else {
                            ACTIVE
                        },
                        1.6,
                    );
                }
            }
            if let Some(m) = ui.menu {
                popup(p, ui, m)
            }
        })
    }
}
fn hero(p: &Canvas, image: &Image, h: i32) {
    let area = r(0, 0, WIDTH, h);
    p.clear(PINE);
    let vertical = if cfg!(feature = "mid") {
        if h < 240 {
            0.21
        } else {
            0.24
        }
    } else {
        0.46
    };
    p.background(image, area, vertical);
    p.shade(
        area,
        &[
            (0., 0xe608291f),
            (0.16, 0xc509281f),
            (0.34, 0x82042219),
            (0.55, 0x0006251c),
            (1., 0x0006251c),
        ],
        false,
    );
    p.shade(
        area,
        &[(0., 0x16052116), (0.38, 0x0004231c), (1., 0x22091a16)],
        true,
    );
    let mark = |x: i32, y: i32, height: i32, color: u32| {
        p.polygon(
            &[
                (x, y),
                (x + 7, y),
                (x + 7 + height / 4, y - height),
                (x + height / 4, y - height),
            ],
            color,
        )
    };
    mark(LEFT, 51, 14, 0xff72dca5);
    mark(LEFT + 10, 51, 23, 0xffa4eb75);
    mark(LEFT + 20, 51, 28, LIME);
    p.label(
        r(LEFT + 44, 22, 195, 32),
        "T E A M   F O R T R E S S   2",
        12,
        Semi,
        WHITE,
        Left,
    );
    p.label(
        r(LEFT - 10, h - 137, 390, 87),
        "Greenline",
        61,
        Bold,
        WHITE,
        Left,
    );
    p.label(
        r(LEFT - 1, h - 64, 110, 30),
        "Process F12",
        17,
        Semi,
        WHITE,
        Left,
    );
    p.line(&[(149, h - 43), (154, h - 56)], 0x99d3e6cf, 1.3);
    p.label(
        r(166, h - 64, 185, 30),
        if cfg!(feature = "mid") {
            "Mid + Last"
        } else {
            "Last point"
        },
        17,
        Regular,
        0xffecf3ec,
        Left,
    );
}
fn controls(p: &Canvas, ui: &Ui) {
    for id in [Min, Close] {
        let d = ui.area(id);
        let x = d.cx();
        let y = d.cy();
        let col = match (ui.hover == Some(id), id) {
            (true, Close) => 0xffc24335,
            (true, _) => 0xe30b3029,
            _ => 0x9109231c,
        };
        p.circle(x, y, 17, col, 0, 0.);
        if id == Close {
            p.line(&[(x - 5, y - 5), (x + 5, y + 5)], WHITE, 1.6);
            p.line(&[(x - 5, y + 5), (x + 5, y - 5)], WHITE, 1.6);
        } else {
            p.line(&[(x - 6, y + 1), (x + 6, y + 1)], WHITE, 1.6);
        }
    }
}
fn tabs(p: &Canvas, ui: &Ui) {
    let y = ui.hero();
    p.fill(r(0, y + 65, WIDTH, 1), LINE);
    for id in [Local, Playback] {
        let d = ui.area(id);
        let active = ui.demo == (id == Playback);
        let color = if active {
            PINE
        } else if ui.hover == Some(id) {
            LEAF
        } else {
            SECONDARY
        };
        let (x, m) = (d.x + 10, d.cy() + 1);
        let name = if id == Local {
            p.circle(x, m - 5, 4, 0, color, 1.7);
            p.line(
                &[
                    (x - 8, m + 8),
                    (x - 8, m + 5),
                    (x - 6, m + 3),
                    (x - 3, m + 2),
                    (x + 3, m + 2),
                    (x + 6, m + 3),
                    (x + 8, m + 5),
                    (x + 8, m + 8),
                ],
                color,
                1.7,
            );
            "Local play"
        } else {
            p.boxx(r(x - 9, m - 7, 18, 14), 3, 0, color, 1.7);
            p.polygon(&[(x - 2, m - 4), (x + 4, m), (x - 2, m + 4)], color);
            "Demos"
        };
        p.label(r(d.x + 26, d.y, d.w - 20, d.h), name, 17, Semi, color, Left);
        if active {
            p.fill(
                r(
                    d.x - 1,
                    d.y + d.h - 3,
                    if id == Local { 111 } else { 86 },
                    3,
                ),
                ACTIVE,
            );
        }
    }
    let ymid = y + 33;
    p.circle(630, ymid + 1, 4, 0xff36a16b, 0, 0.);
    p.label(
        r(640, y + 1, 150, 65),
        "mastercomfig Ultra",
        14,
        Regular,
        TONE,
        Left,
    );
    p.circle(776, ymid + 1, 1, SECONDARY, 0, 0.);
    p.label(r(768, y + 1, 88, 65), "LightHUD", 14, Regular, TONE, Right);
}
fn title(p: &Canvas, d: Rect, label: &str) {
    p.label(r(d.x - 2, d.y - 32, d.w, 25), label, 14, Semi, TONE, Left);
}
fn chevron(p: &Canvas, x: i32, y: i32, up: bool, color: u32) {
    let s = if up { -2 } else { 2 };
    p.line(&[(x - 5, y - s), (x, y + s), (x + 5, y - s)], color, 1.7);
}
fn dropdown(p: &Canvas, ui: &Ui, id: Id, label: &str) {
    let d = ui.area(id);
    title(p, d, label);
    let enabled = ui.enabled(id);
    let open = ui.menu.is_some_and(|menu| menu.id == id);
    let hover = ui.hover == Some(id);
    let border = if open {
        ACTIVE
    } else if hover {
        0xff7c9f8c
    } else {
        FIELD
    };
    let text = if enabled { INK } else { MUTED };
    p.boxx(d, 9, WHITE, border, if open { 1.7 } else { 1. });
    let value = ui.option(id, ui.index(id));
    let extra = if id == Recording {
        ui.current().map(|d| d.duration())
    } else if id == Resolution && ui.resolution == 0 {
        Some("Native".into())
    } else {
        None
    };
    p.label(
        r(
            d.x + 12,
            d.y - 1,
            d.w - if extra.is_some() { 114 } else { 51 },
            d.h,
        ),
        &value,
        if id == Recording { 15 } else { 16 },
        Semi,
        text,
        Left,
    );
    if let Some(s) = extra {
        p.label(
            r(d.x + d.w - 104, d.y, 63, d.h),
            &s,
            13,
            Regular,
            SECONDARY,
            Right,
        );
    }
    chevron(
        p,
        d.x + d.w - 22,
        d.cy(),
        open,
        if enabled { TONE } else { MUTED },
    );
}
fn practice(p: &Canvas, ui: &Ui) {
    dropdown(p, ui, Class, "Class");
    dropdown(p, ui, Resolution, "Resolution");
    let a = ui.area(Team(0));
    title(p, a, "Team");
    p.boxx(r(a.x, a.y, a.w * 2, a.h), 9, WHITE, FIELD, 1.);
    for (i, &name) in TEAMS.iter().enumerate() {
        let d = ui.area(Team(i));
        let (x, y) = (d.cx(), d.cy());
        let chosen = ui.team == i;
        let (bg, edge, dot, fg) = if i == 0 {
            (0xfffdf0eb, 0xffdf8f82, 0xffd85c4a, 0xffa43e2d)
        } else {
            (0xffeaf4fb, 0xff81b1cf, 0xff418bbc, 0xff22678f)
        };
        if chosen {
            p.boxx(d, 9, bg, edge, 1.3);
        } else if ui.hover == Some(Team(i)) {
            p.rounded(d.grow(-3), 7, 0xfff0f3ee);
        }
        p.circle(
            x - 21,
            y + 1,
            5,
            if chosen {
                dot
            } else {
                (dot & 0xffffff) | 0x99000000
            },
            0,
            0.,
        );
        p.label(
            r(x - 11, d.y - 1, 59, d.h),
            name,
            15,
            Semi,
            if chosen { fg } else { TONE },
            Left,
        );
    }
}
fn demo(p: &Canvas, ui: &Ui) {
    dropdown(p, ui, Recording, "Recording");
    let d = ui.area(Browse);
    let x = d.x + 20;
    let y = d.cy();
    p.boxx(
        d,
        9,
        if ui.hover == Some(Browse) {
            PALE
        } else {
            PAPER
        },
        FIELD,
        1.,
    );
    p.line(
        &[
            (x, y + 6),
            (x, y - 6),
            (x + 6, y - 6),
            (x + 8, y - 4),
            (x + 16, y - 4),
            (x + 16, y + 6),
            (x, y + 6),
        ],
        PINE,
        1.5,
    );
    p.line(&[(x, y - 1), (x + 16, y - 1)], PINE, 1.5);
    p.label(r(x + 23, d.y - 1, 85, d.h), "Browse", 15, Semi, PINE, Left);
    let d = ui.area(Tick);
    title(p, d, "Start tick");
    if ui.preset().is_some() {
        let label = if ui.preset() == ui.tick_value() {
            "From start"
        } else if cfg!(feature = "mid") {
            "Jump to mid"
        } else {
            "Jump to last"
        };
        p.label(
            ui.area(Last).move_by(2, -3),
            label,
            13,
            Semi,
            if ui.hover == Some(Last) { PINE } else { LEAF },
            Right,
        );
    }
    let focus = ui.focus == Some(Tick);
    let bad = ui.current().is_some() && ui.tick_value().is_none();
    p.boxx(
        d,
        9,
        WHITE,
        if bad {
            0xffbf5341
        } else if focus {
            ACTIVE
        } else {
            FIELD
        },
        if focus { 1.7 } else { 1. },
    );
    let tx = d.x + 15;
    if focus && ui.select_all && !ui.tick.is_empty() {
        p.rounded(
            r(tx - 2, d.y + 10, ui.tick.len() as i32 * 9 + 5, 24),
            3,
            0xffc7edd6,
        );
    }
    p.label(r(d.x + 12, d.y, 91, d.h), &ui.tick, 17, Mono, INK, Left);
    if focus && !ui.select_all && ui.blink {
        let x = tx + (ui.cursor as f32 * 9.3).round() as i32;
        p.line(&[(x, d.y + 12), (x, d.y + 32)], INK, 1.);
    }
    if let Some(demo) = ui.current() {
        p.label(
            r(d.x + 95, d.y, 99, d.h),
            &format!("of {}", demo.ticks - 1),
            13,
            Regular,
            if bad { 0xffa43e2d } else { SECONDARY },
            Right,
        );
    }
    dropdown(p, ui, View, "View");
    dropdown(p, ui, Resolution, "Resolution");
    for (id, label, on) in [
        (Weapon, "Show weapon", ui.weapon && ui.view != 2),
        (Pause, "Pause at tick", ui.pause),
    ] {
        let d = ui.area(id);
        let fg = if ui.enabled(id) { INK } else { MUTED };
        p.label(r(d.x, d.y - 1, 196, d.h), label, 15, Semi, fg, Left);
        let x = d.x + d.w - 39;
        let y = d.cy();
        let bg = match (on, ui.hover == Some(id)) {
            (true, false) => ACTIVE,
            (true, true) => PINE,
            (false, true) => MUTED,
            _ => 0xffc9d3ca,
        };
        p.rounded(r(x, y - 11, 39, 22), 11, bg);
        p.circle(x + if on { 28 } else { 11 }, y, 8, WHITE, 0, 0.);
    }
}
fn footer(p: &Canvas, ui: &Ui) {
    p.fill(r(LEFT, 497, RIGHT - LEFT, 1), LINE);
    let keys = if ui.demo {
        ["Controls", "Pause", "HUD", "Weapon"]
    } else if cfg!(feature = "mid") {
        ["Fly", "Photo mode", "Go to last", "Mid"]
    } else {
        ["Fly", "Photo mode", "Other last", "Reset"]
    };
    let xs = if ui.demo {
        [LEFT, 178, 294, 398]
    } else {
        [LEFT, 134, 310, 458]
    };
    for (i, x) in xs.into_iter().enumerate() {
        p.boxx(r(x, 539, 32, 24), 5, 0xffeef1eb, 0xffd8e0d7, 1.);
        p.label(
            r(x, 539, 32, 24),
            &format!("F{}", i + 6),
            13,
            Mono,
            TONE,
            Middle,
        );
        p.label(r(x + 38, 537, 133, 28), keys[i], 14, Regular, TONE, Left);
    }
    let mut d = ui.area(Launch);
    let on = ui.enabled(Launch);
    let hover = ui.hover == Some(Launch);
    if on && hover && ui.pressed == Some(Launch) {
        d = d.move_by(0, 1)
    }
    let color = if !on {
        0xffd9e3da
    } else if hover {
        0xff18604a
    } else {
        PINE
    };
    let text = match ui.state {
        Session::Idle => {
            if ui.demo {
                "Play demo"
            } else {
                "Launch map"
            }
        }
        Session::Opening => "Preparing…",
        Session::Loading => "Loading…",
        Session::Running => "In game",
    };
    if on {
        p.rounded(d.move_by(0, 2), 11, 0x18042119);
    }
    p.rounded(d, 11, color);
    if on {
        let x = d.x + if ui.demo { 45 } else { 37 };
        let y = d.cy();
        p.polygon(&[(x, y - 8), (x + 13, y), (x, y + 8)], LIME);
    }
    p.label(
        d.move_by(if on { 14 } else { 0 }, -1),
        text,
        18,
        Semi,
        if on { WHITE } else { TONE },
        Middle,
    );
}
fn popup(p: &Canvas, ui: &Ui, menu: Menu) {
    let d = menu.area;
    for i in (0..10).rev() {
        p.rounded(d.grow(i * 2).move_by(0, i / 2 + 3), 11 + i * 2, 0x04001a13);
    }
    p.boxx(d, 12, WHITE, FIELD, 1.);
    let hovered = if let Some(Choice(i)) = ui.hover {
        Some(i)
    } else {
        None
    };
    for i in menu.first..menu.first + menu.visible {
        let row = menu.row(i);
        let chosen = ui.index(menu.id) == i;
        let selecting = hovered.unwrap_or(menu.mark) == i;
        if selecting {
            p.rounded(row, 7, PALE);
        }
        p.label(
            r(row.x + 9, row.y - 1, row.w - 78, row.h),
            &ui.option(menu.id, i),
            15,
            if chosen { Semi } else { Regular },
            if chosen { LEAF } else { INK },
            Left,
        );
        let x = row.x + row.w - 21;
        let y = row.cy();
        if chosen {
            p.line(&[(x - 5, y), (x - 1, y + 4), (x + 6, y - 4)], ACTIVE, 2.);
        }
        let extra = if menu.id == Recording {
            Some(ui.demos[i].duration())
        } else if menu.id == Resolution && i == 0 {
            Some("Native".into())
        } else {
            None
        };
        if let Some(s) = extra {
            p.label(
                r(row.x + row.w - 109, row.y, 67, row.h),
                &s,
                13,
                Regular,
                SECONDARY,
                Right,
            );
        }
    }
    if menu.overflow() {
        for top in [true, false] {
            let area = menu.arrow(top);
            let enabled = if top {
                menu.first > 0
            } else {
                menu.first + menu.visible < menu.total
            };
            if ui.hover == Some(if top { Up } else { Down }) {
                p.rounded(area, 6, PALE)
            }
            chevron(
                p,
                area.cx(),
                area.cy(),
                top,
                if enabled { INK } else { FIELD },
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{draw::Runtime, session::Demo};
    #[test]
    fn previews() {
        let _runtime = Runtime::open().unwrap();
        let mut art = Art::load().unwrap();
        let mut ui = Ui::new((1920, 1080));
        std::fs::create_dir_all("target/previews").unwrap();
        let mut save = |name: &str, ui: &Ui, scale: f32| {
            art.frame(ui, scale)
                .unwrap()
                .save_png(&format!("target/previews/{name}.png"))
        };
        save("local", &ui, 1.);
        save("local150", &ui, 1.5);
        ui.activate(Some(Class), false);
        save("class", &ui, 1.);
        ui.blur();
        ui.activate(Some(Playback), false);
        save("loading", &ui, 1.);
        ui.scanned(
            (0..19)
                .map(|i| Demo {
                    path: format!("rec_2026-12-19_00-01-{:02}.dem", i + 37).into(),
                    ticks: 74_956,
                    seconds: 1132,
                })
                .collect(),
        );
        save("demos", &ui, 1.);
        ui.activate(Some(Recording), false);
        save("list", &ui, 1.);
    }
}
