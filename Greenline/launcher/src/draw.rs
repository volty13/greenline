//! Small, device-independent GDI+ painter. Every frame is assembled off-screen,
//! including the screenshots used by the layout tests.
use std::{
    ffi::c_void,
    ptr::{null, null_mut},
    result::Result::Ok,
};
use windows_sys::{
    core::{w, IUnknown_Vtbl},
    Win32::{
        Graphics::{Gdi::HDC, GdiPlus::*},
        UI::Shell::SHCreateMemStream,
    },
};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Rect {
    pub x: i32,
    pub y: i32,
    pub w: i32,
    pub h: i32,
}
pub const fn r(x: i32, y: i32, w: i32, h: i32) -> Rect {
    Rect { x, y, w, h }
}
impl Rect {
    pub fn hit(self, x: i32, y: i32) -> bool {
        x >= self.x && x < self.x + self.w && y >= self.y && y < self.y + self.h
    }
    pub fn grow(self, n: i32) -> Self {
        r(self.x - n, self.y - n, self.w + 2 * n, self.h + 2 * n)
    }
    pub fn move_by(self, x: i32, y: i32) -> Self {
        r(self.x + x, self.y + y, self.w, self.h)
    }
    pub fn cx(self) -> i32 {
        self.x + self.w / 2
    }
    pub fn cy(self) -> i32 {
        self.y + self.h / 2
    }
    fn native(self) -> RectF {
        RectF {
            X: self.x as f32,
            Y: self.y as f32,
            Width: self.w as f32,
            Height: self.h as f32,
        }
    }
}

pub enum Face {
    Regular,
    Semi,
    Bold,
    Mono,
}
pub enum Align {
    Left,
    Middle,
    Right,
}

pub struct Runtime(usize);
impl Runtime {
    pub fn open() -> Result<Self, String> {
        let mut token = 0;
        let init = GdiplusStartupInput {
            GdiplusVersion: 1,
            SuppressExternalCodecs: 1,
            ..Default::default()
        };
        if unsafe { GdiplusStartup(&mut token, &init, null_mut()) } != 0 {
            return Err("Windows could not start the graphics library.".into());
        }
        Ok(Self(token))
    }
}
impl Drop for Runtime {
    fn drop(&mut self) {
        unsafe { GdiplusShutdown(self.0) }
    }
}

pub struct Image {
    raw: *mut GpImage,
    stream: *mut c_void,
    width: i32,
    height: i32,
}
impl Image {
    pub fn cover() -> Result<Self, String> {
        #[cfg(feature = "mid")]
        let bytes = include_bytes!("../assets/mid.png");
        #[cfg(not(feature = "mid"))]
        let bytes = include_bytes!("../assets/cover.png");
        unsafe {
            let stream = SHCreateMemStream(bytes.as_ptr(), bytes.len() as u32);
            let mut out = Self {
                raw: null_mut(),
                stream,
                width: 0,
                height: 0,
            };
            if stream.is_null() || GdipLoadImageFromStream(stream, &mut out.raw) != 0 {
                return Err("Unable to read the embedded level preview.".into());
            }
            let (mut width, mut height) = (0, 0);
            GdipGetImageWidth(out.raw, &mut width);
            GdipGetImageHeight(out.raw, &mut height);
            out.width = width as i32;
            out.height = height as i32;
            Ok(out)
        }
    }
    pub fn paint(w: i32, h: i32, scale: f32, render: impl FnOnce(&Canvas)) -> Result<Self, String> {
        let width = (w as f32 * scale).round() as i32;
        let height = (h as f32 * scale).round() as i32;
        unsafe {
            const PARGB32: i32 = 0xE200B;
            let mut bmp = null_mut();
            if GdipCreateBitmapFromScan0(width, height, 0, PARGB32, null(), &mut bmp) != 0 {
                return Err("Windows could not allocate a drawing surface.".into());
            }
            let out = Self {
                raw: bmp.cast(),
                stream: null_mut(),
                width,
                height,
            };
            let mut g = null_mut();
            if GdipGetImageGraphicsContext(out.raw, &mut g) != 0 {
                return Err("Windows could not start the drawing surface.".into());
            }
            let c = Canvas(g);
            GdipSetPageUnit(g, UnitPixel);
            GdipScaleWorldTransform(g, scale, scale, MatrixOrderAppend);
            GdipSetSmoothingMode(g, SmoothingModeAntiAlias8x8);
            GdipSetTextRenderingHint(g, TextRenderingHintAntiAliasGridFit);
            render(&c);
            drop(c);
            Ok(out)
        }
    }
    pub fn show(&self, dc: HDC) {
        unsafe {
            let mut g = null_mut();
            if GdipCreateFromHDC(dc, &mut g) == 0 {
                GdipSetPageUnit(g, UnitPixel);
                GdipDrawImageRectI(g, self.raw, 0, 0, self.width, self.height);
                GdipDeleteGraphics(g);
            }
        }
    }
    #[cfg(test)]
    pub fn save_png(&self, path: &str) {
        let wide: Vec<_> = path.encode_utf16().chain([0]).collect();
        let encoder = windows_sys::core::GUID::from_u128(0x557cf4061a0411d39a730000f81ef32e);
        assert_eq!(
            unsafe { GdipSaveImageToFile(self.raw, wide.as_ptr(), &encoder, null()) },
            0
        );
    }
}
impl Drop for Image {
    fn drop(&mut self) {
        unsafe {
            if !self.raw.is_null() {
                GdipDisposeImage(self.raw);
            }
            if !self.stream.is_null() {
                // The decoder retains its IStream until GdipDisposeImage.
                let table = *self.stream.cast::<*const IUnknown_Vtbl>();
                ((*table).Release)(self.stream);
            }
        }
    }
}

struct Brush(*mut GpBrush);
impl Brush {
    fn create(color: u32) -> Self {
        let mut b = null_mut();
        unsafe {
            GdipCreateSolidFill(color, &mut b);
        }
        Self(b.cast())
    }
}
impl Drop for Brush {
    fn drop(&mut self) {
        unsafe {
            GdipDeleteBrush(self.0);
        }
    }
}
struct Pen(*mut GpPen);
impl Pen {
    fn create(color: u32, width: f32) -> Self {
        let mut pen = null_mut();
        unsafe {
            GdipCreatePen1(color, width, UnitWorld, &mut pen);
            GdipSetPenLineCap197819(pen, LineCapRound, LineCapRound, DashCapRound);
            GdipSetPenLineJoin(pen, LineJoinRound);
        }
        Self(pen)
    }
}
impl Drop for Pen {
    fn drop(&mut self) {
        unsafe {
            GdipDeletePen(self.0);
        }
    }
}

pub struct Canvas(*mut GpGraphics);
impl Drop for Canvas {
    fn drop(&mut self) {
        unsafe {
            GdipDeleteGraphics(self.0);
        }
    }
}
impl Canvas {
    pub fn clear(&self, color: u32) {
        unsafe {
            GdipGraphicsClear(self.0, color);
        }
    }
    pub fn background(&self, im: &Image, area: Rect, y_position: f32) {
        let d = area.native();
        let iw = im.width as f32;
        let ih = im.height as f32;
        let factor = (iw / d.Width).min(ih / d.Height);
        let width = d.Width * factor;
        let height = d.Height * factor;
        unsafe {
            GdipSetPixelOffsetMode(self.0, PixelOffsetModeHalf);
            GdipSetInterpolationMode(self.0, InterpolationModeHighQualityBicubic);
            GdipDrawImageRectRect(
                self.0,
                im.raw,
                d.X,
                d.Y,
                d.Width,
                d.Height,
                (iw - width) * 0.5,
                (ih - height) * y_position,
                width,
                height,
                UnitPixel,
                null(),
                0,
                null_mut(),
            );
            GdipSetPixelOffsetMode(self.0, PixelOffsetModeDefault);
        }
    }
    pub fn layer(&self, im: &Image, area: Rect) {
        // The cover cache already has the correct pixel dimensions.
        unsafe {
            GdipDrawImageRectI(self.0, im.raw, area.x, area.y, area.w, area.h);
        }
    }
    pub fn shade(&self, rect: Rect, stops: &[(f32, u32)], vertical: bool) {
        let d = rect.native();
        let mut gradient = null_mut();
        let (positions, colors): (Vec<_>, Vec<_>) = stops.iter().copied().unzip();
        let mode = if vertical {
            LinearGradientModeVertical
        } else {
            LinearGradientModeHorizontal
        };
        unsafe {
            if GdipCreateLineBrushFromRect(
                &d,
                colors[0],
                colors[colors.len() - 1],
                mode,
                WrapModeTileFlipXY,
                &mut gradient,
            ) == 0
            {
                GdipSetLinePresetBlend(
                    gradient,
                    colors.as_ptr(),
                    positions.as_ptr(),
                    colors.len() as i32,
                );
                let brush = Brush(gradient.cast());
                GdipFillRectangle(self.0, brush.0, d.X, d.Y, d.Width, d.Height);
            }
        }
    }
    pub fn fill(&self, rect: Rect, color: u32) {
        let d = rect.native();
        let b = Brush::create(color);
        unsafe {
            GdipFillRectangle(self.0, b.0, d.X, d.Y, d.Width, d.Height);
        }
    }
    pub fn boxx(&self, rect: Rect, radius: i32, fill: u32, stroke: u32, width: f32) {
        let d = rect.native();
        let len = (2 * radius).min(rect.w).min(rect.h) as f32;
        let right = d.X + d.Width - len;
        let bottom = d.Y + d.Height - len;
        unsafe {
            let mut p = null_mut();
            GdipCreatePath(FillModeWinding, &mut p);
            GdipAddPathArc(p, d.X, d.Y, len, len, 180., 90.);
            GdipAddPathArc(p, right, d.Y, len, len, 270., 90.);
            GdipAddPathArc(p, right, bottom, len, len, 0., 90.);
            GdipAddPathArc(p, d.X, bottom, len, len, 90., 90.);
            GdipClosePathFigure(p);
            if fill != 0 {
                let b = Brush::create(fill);
                GdipFillPath(self.0, b.0, p);
            }
            if stroke != 0 {
                let pen = Pen::create(stroke, width);
                GdipDrawPath(self.0, pen.0, p);
            }
            GdipDeletePath(p);
        }
    }
    pub fn rounded(&self, rect: Rect, radius: i32, color: u32) {
        self.boxx(rect, radius, color, 0, 0.);
    }
    pub fn circle(&self, x: i32, y: i32, rad: i32, fill: u32, stroke: u32, width: f32) {
        let (left, top, size) = ((x - rad) as f32, (y - rad) as f32, (2 * rad) as f32);
        unsafe {
            if fill != 0 {
                let b = Brush::create(fill);
                GdipFillEllipse(self.0, b.0, left, top, size, size);
            }
            if stroke != 0 {
                let p = Pen::create(stroke, width);
                GdipDrawEllipse(self.0, p.0, left, top, size, size);
            }
        }
    }
    pub fn line(&self, xy: &[(i32, i32)], color: u32, width: f32) {
        let pts = points(xy);
        let p = Pen::create(color, width);
        unsafe {
            GdipDrawLines(self.0, p.0, pts.as_ptr(), pts.len() as i32);
        }
    }
    pub fn polygon(&self, xy: &[(i32, i32)], color: u32) {
        let pts = points(xy);
        let b = Brush::create(color);
        unsafe {
            GdipFillPolygon(self.0, b.0, pts.as_ptr(), pts.len() as i32, FillModeWinding);
        }
    }
    pub fn label(&self, rect: Rect, text: &str, size: i32, face: Face, color: u32, align: Align) {
        if text.is_empty() {
            return;
        }
        let chars: Vec<_> = text.encode_utf16().collect();
        let (name, style) = match face {
            Face::Regular => (w!("Segoe UI"), FontStyleRegular),
            Face::Semi => (w!("Segoe UI Semibold"), FontStyleRegular),
            Face::Bold => (w!("Segoe UI"), FontStyleBold),
            Face::Mono => (w!("Consolas"), FontStyleRegular),
        };
        let alignment = match align {
            Align::Left => StringAlignmentNear,
            Align::Middle => StringAlignmentCenter,
            Align::Right => StringAlignmentFar,
        };
        unsafe {
            let (mut family, mut font, mut format) = (null_mut(), null_mut(), null_mut());
            if GdipCreateFontFamilyFromName(name, null_mut(), &mut family) != 0
                && GdipCreateFontFamilyFromName(w!("Segoe UI"), null_mut(), &mut family) != 0
            {
                return;
            }
            if GdipCreateFont(family, size as f32, style, UnitPixel, &mut font) == 0 {
                if GdipCreateStringFormat(StringFormatFlagsNoWrap, 0, &mut format) == 0 {
                    GdipSetStringFormatAlign(format, alignment);
                    GdipSetStringFormatLineAlign(format, StringAlignmentCenter);
                    GdipSetStringFormatTrimming(format, StringTrimmingEllipsisCharacter);
                    let b = Brush::create(color);
                    GdipDrawString(
                        self.0,
                        chars.as_ptr(),
                        chars.len() as i32,
                        font,
                        &rect.native(),
                        format,
                        b.0,
                    );
                    GdipDeleteStringFormat(format);
                }
                GdipDeleteFont(font);
            }
            GdipDeleteFontFamily(family);
        }
    }
}
fn points(xy: &[(i32, i32)]) -> Vec<PointF> {
    xy.iter()
        .map(|&(x, y)| PointF {
            X: x as f32,
            Y: y as f32,
        })
        .collect()
}
