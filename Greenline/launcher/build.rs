use std::{env, fs, path::PathBuf, process::Command};
fn u16v(b: &mut Vec<u8>, n: u16) {
    b.extend(n.to_le_bytes());
}
fn u32v(b: &mut Vec<u8>, n: u32) {
    b.extend(n.to_le_bytes());
}

// The three blades are the same silhouettes used in the title bar.
fn sprite(n: u32) -> Vec<u8> {
    let mut b = Vec::new();
    u32v(&mut b, 40);
    u32v(&mut b, n);
    u32v(&mut b, n * 2);
    u16v(&mut b, 1);
    u16v(&mut b, 32);
    for _ in 0..6 {
        u32v(&mut b, 0)
    }
    let color = |x: f32, y: f32| -> Option<[usize; 3]> {
        let dx = (x - 0.5).abs() - 0.27;
        let dy = (y - 0.5).abs() - 0.27;
        if dx.max(0.).hypot(dy.max(0.)) > 0.23 {
            return None;
        }
        let u = x - (0.755 - y) * 0.27;
        for (i, &height) in [0.285f32, 0.455, 0.55].iter().enumerate() {
            let start = 0.15 + 0.192 * i as f32;
            if u >= start && u < start + 0.14 && y < 0.755 && y >= 0.755 - height {
                return Some([[114, 220, 165], [164, 235, 117], [207, 250, 88]][i]);
            }
        }
        Some([13, 49, 42])
    };
    for row in (0..n).rev() {
        for col in 0..n {
            let mut rgb = [0usize; 3];
            let mut a = 0usize;
            for y in 0..4 {
                for x in 0..4 {
                    let norm = |u| ((u as f32) + 0.5) / (4 * n) as f32;
                    if let Some(p) = color(norm(col * 4 + x), norm(row * 4 + y)) {
                        a += 1;
                        for k in 0..3 {
                            rgb[k] += p[k]
                        }
                    }
                }
            }
            for k in [2, 1, 0] {
                b.push((rgb[k] / a.max(1)) as u8)
            }
            b.push(((a * 255 + 8) / 16) as u8)
        }
    }
    b.resize(b.len() + (n * n.div_ceil(32) * 4) as usize, 0);
    b
}
fn icon() -> Vec<u8> {
    let sizes = [16u32, 20, 24, 32, 40, 48, 64, 96, 128, 256];
    let mut b = vec![0, 0, 1, 0, sizes.len() as u8, 0];
    let mut off = 6 + sizes.len() as u32 * 16;
    let mut pix = Vec::new();
    for n in sizes {
        let img = sprite(n);
        b.extend([n as u8, n as u8, 0, 0]);
        u16v(&mut b, 1);
        u16v(&mut b, 32);
        u32v(&mut b, img.len() as u32);
        u32v(&mut b, off);
        off += img.len() as u32;
        pix.extend(img);
    }
    b.extend(pix);
    b
}
fn main() {
    for file in ["Greenline.manifest", "Greenline.rc", "cover.png"] {
        println!("cargo:rerun-if-changed=assets/{file}");
    }
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-env-changed=RC");
    let dir = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let res = dir.join("Greenline.res");
    fs::write(dir.join("Greenline.ico"), icon()).unwrap();
    for file in ["Greenline.manifest", "Greenline.rc"] {
        fs::copy(PathBuf::from("assets").join(file), dir.join(file)).unwrap();
    }
    let rc = env::var_os("RC").map(PathBuf::from).unwrap_or_else(|| {
        let sdk = PathBuf::from(env::var_os("ProgramFiles(x86)").expect("Windows SDK"))
            .join(r"Windows Kits\10\bin");
        let mut bins: Vec<_> = fs::read_dir(sdk)
            .expect("Windows SDK not found")
            .flatten()
            .map(|x| x.path().join(r"x64\rc.exe"))
            .filter(|x| x.is_file())
            .collect();
        bins.sort();
        bins.pop()
            .expect("Windows SDK resource compiler not found; set RC")
    });
    let result = Command::new(rc)
        .current_dir(&dir)
        .args(["/nologo", "/fo", "Greenline.res", "Greenline.rc"])
        .status()
        .unwrap();
    assert!(result.success(), "Building Greenline resources failed");
    println!("cargo:rustc-link-arg=/MANIFEST:NO");
    println!("cargo:rustc-link-arg={}", res.display());
}
