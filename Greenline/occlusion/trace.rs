//! Greenline light bake. Deterministic short-range cosine-weighted ray tracing.
//! The caller supplies triangle soup and world-space surface samples, in Hammer units.
//! A threaded BVH skips entire occluder subtrees on each ray miss.
use std::thread;

type V = [f32; 3];
type Triangle = [V; 3];

#[inline(always)]
fn dot(a: V, b: V) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
#[inline(always)]
fn cross(a: V, b: V) -> V {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
#[inline(always)]
fn mul(a: V, s: f32) -> V {
    [a[0] * s, a[1] * s, a[2] * s]
}
#[inline(always)]
fn add(a: V, b: V) -> V {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}
#[inline(always)]
fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
#[inline(always)]
fn unit(a: V) -> V {
    mul(a, 1. / dot(a, a).sqrt())
}

#[derive(Clone, Copy)]
struct Box3 {
    lo: V,
    hi: V,
}

impl Box3 {
    fn empty() -> Self {
        Self {
            lo: [f32::INFINITY; 3],
            hi: [f32::NEG_INFINITY; 3],
        }
    }
    fn join(&self, b: Self) -> Self {
        let mut a = *self;
        for i in 0..3 {
            a.lo[i] = a.lo[i].min(b.lo[i]);
            a.hi[i] = a.hi[i].max(b.hi[i]);
        }
        a
    }
    fn area(&self) -> f32 {
        let d = sub(self.hi, self.lo);
        d[0] * d[1] + d[0] * d[2] + d[1] * d[2]
    }
    fn padded(&self, r: f32) -> Self {
        Self {
            lo: sub(self.lo, [r; 3]),
            hi: add(self.hi, [r; 3]),
        }
    }
    #[inline(always)]
    fn intersects(&self, origin: V, ray: Ray, nearest: f32) -> bool {
        let mut a = 0.;
        let mut b = nearest;
        for j in 0..3 {
            let enter = (self.lo[j] - origin[j]) * ray.inv[j];
            let exit = (self.hi[j] - origin[j]) * ray.inv[j];
            a = f32::max(a, enter.min(exit));
            b = f32::min(b, enter.max(exit));
        }
        a <= b
    }
}

struct Face {
    a: V,
    normal: V,
    du: V,
    dv: V,
    bounds: Box3,
    center: V,
}
impl Face {
    fn make([a, b, c]: Triangle) -> Option<Self> {
        let e = sub(b, a);
        let f = sub(c, a);
        let normal = cross(e, f);
        let sq = dot(normal, normal);
        if sq < 1e-8 {
            return None;
        }
        let du = mul(cross(f, normal), 1. / sq);
        let dv = mul(cross(normal, e), 1. / sq);
        let mut bounds = Box3::empty();
        for p in [a, b, c] {
            bounds = bounds.join(Box3 { lo: p, hi: p });
        }
        Some(Self {
            a,
            normal: unit(normal),
            du,
            dv,
            bounds,
            center: mul(add(bounds.lo, bounds.hi), 0.5),
        })
    }

    // Geometric two-sided sheets: a ray outside the wall may see a one-sided trim
    // face. Cull neither side. Bias the receiver in its own normal direction.
    #[inline(always)]
    fn nearest(&self, o: V, ray: Ray, near: f32) -> f32 {
        let rel = sub(o, self.a);
        let nd = dot(self.normal, ray.d);
        let t = -dot(self.normal, rel) / nd;
        if t > 0.015 && t < near {
            let p = add(rel, mul(ray.d, t));
            let (u, v) = (dot(p, self.du), dot(p, self.dv));
            if (u >= -0.00002) & (v >= -0.00002) & (u + v <= 1.00002) {
                return t;
            }
        }
        near
    }
}

struct Node {
    bounds: Box3,
    skip: u32,
    start: u32,
    count: u32,
}
struct Scene {
    nodes: Vec<Node>,
    faces: Vec<Face>,
}
impl Scene {
    fn new(vertices: &[Triangle]) -> Self {
        let mut faces: Vec<Face> = vertices.iter().copied().filter_map(Face::make).collect();
        let mut nodes = Vec::with_capacity(faces.len() * 2);
        if !faces.is_empty() {
            Self::build(&mut nodes, &mut faces, 0, 0);
        }
        Self { nodes, faces }
    }
    fn build(nodes: &mut Vec<Node>, faces: &mut [Face], offset: usize, depth: usize) {
        let mut bounds = Box3::empty();
        for f in faces.iter() {
            bounds = bounds.join(f.bounds);
        }
        let index = nodes.len();
        let len = faces.len();
        nodes.push(Node {
            bounds: bounds.padded(0.005),
            skip: (index + 1) as u32,
            start: offset as u32,
            count: len as u32,
        });
        if len <= 2 || depth > 50 {
            return;
        }
        // Surface area heuristic. Use full sweeps for the handful of large rooms.
        let mut best = (bounds.area() * (len as f32 - 0.95), 0, 0);
        let mut suffix = vec![0.; len];
        for axis in 0..3 {
            faces.sort_unstable_by(|a, b| a.center[axis].total_cmp(&b.center[axis]));
            let mut extent = Box3::empty();
            for j in (1..len).rev() {
                extent = extent.join(faces[j].bounds);
                suffix[j] = extent.area() * (len - j) as f32;
            }
            extent = Box3::empty();
            for j in 1..len {
                extent = extent.join(faces[j - 1].bounds);
                let cost = extent.area() * j as f32 + suffix[j];
                if cost < best.0 {
                    best = (cost, axis, j);
                }
            }
        }
        let (_, axis, k) = best;
        if k == 0 {
            return;
        }
        faces.sort_unstable_by(|a, b| a.center[axis].total_cmp(&b.center[axis]));
        let (lo, hi) = faces.split_at_mut(k);
        Self::build(nodes, lo, offset, depth + 1);
        Self::build(nodes, hi, offset + k, depth + 1);
        nodes[index].count = 0;
        nodes[index].skip = nodes.len() as u32;
    }

    #[inline(always)]
    fn nearest(&self, o: V, ray: Ray, radius: f32) -> f32 {
        let mut near = radius;
        let mut k = 0;
        while k < self.nodes.len() {
            let node = &self.nodes[k];
            if node.bounds.intersects(o, ray, near) {
                if node.count != 0 {
                    for f in &self.faces[node.start as usize..(node.start + node.count) as usize] {
                        near = f.nearest(o, ray, near);
                    }
                }
                k += 1;
            } else {
                k = node.skip as usize;
            }
        }
        near
    }

    fn sample(
        &self,
        points: &[V],
        normals: &[V],
        out: &mut [f32],
        radius: f32,
        bias: f32,
        rays: usize,
    ) {
        let mut prev = [0.; 3];
        let mut directions = vec![
            Ray {
                d: [0.; 3],
                inv: [0.; 3]
            };
            rays
        ];
        let recip = 1. / radius;
        // Project a low-discrepancy disk onto the unit hemisphere. A common pattern
        // on coplanar receivers avoids spatial noise and seams at shared vertices.
        let disk: Vec<V> = (0..rays)
            .map(|k| {
                let r2 = (k as f32 + 0.5) / rays as f32;
                let a = std::f64::consts::TAU * (k as f64 * 0.6180339887498949 + 0.2321);
                let (s, c) = a.sin_cos();
                [
                    r2.sqrt() * (c as f32),
                    r2.sqrt() * (s as f32),
                    (1. - r2).sqrt(),
                ]
            })
            .collect();
        for ((&p, &n), out) in points.iter().zip(normals).zip(out) {
            if n != prev {
                prev = n;
                let b = if n[2].abs() > 0.93 {
                    [1., 0., 0.]
                } else {
                    [0., 0., 1.]
                };
                let x = unit(cross(b, n));
                let y = cross(n, x);
                for (ray, q) in directions.iter_mut().zip(&disk) {
                    let d = add(add(mul(x, q[0]), mul(y, q[1])), mul(n, q[2]));
                    *ray = Ray {
                        d,
                        inv: d.map(|c| {
                            if c.abs() < 1e-10 {
                                1e10f32.copysign(c)
                            } else {
                                1. / c
                            }
                        }),
                    };
                }
            }
            let o = add(p, mul(n, bias));
            let mut integral = 0.;
            for &ray in &directions {
                let t = self.nearest(o, ray, radius);
                if t < radius {
                    let u = t * recip;
                    integral += (1. - u) * (1. - u) / (1. + 2. * u);
                }
            }
            *out = integral / rays as f32;
        }
    }
}

#[derive(Clone, Copy)]
struct Ray {
    d: V,
    inv: V,
}

/// Arrays are contiguous C order float32, shapes [ntri,3,3] [n,3] [n,3] [n].
/// Input memory must be valid until all chunks have joined.
#[no_mangle]
pub unsafe extern "C" fn gl_occlude(
    verts: *const Triangle,
    ntri: usize,
    xyz: *const V,
    normals: *const V,
    n: usize,
    out: *mut f32,
    radius: f32,
    bias: f32,
    rays: usize,
    workers: usize,
) -> i32 {
    if n == 0 {
        return 0;
    }
    if verts.is_null()
        || xyz.is_null()
        || normals.is_null()
        || out.is_null()
        || !(radius > 0. && bias >= 0.)
        || !(1..=4096).contains(&rays)
    {
        return 1;
    }
    let scene = Scene::new(std::slice::from_raw_parts(verts, ntri));
    let points = std::slice::from_raw_parts(xyz, n);
    let normals = std::slice::from_raw_parts(normals, n);
    let out = std::slice::from_raw_parts_mut(out, n);
    let slots = workers.clamp(1, 32);
    let chunk = n.div_ceil(slots).max(8192);
    thread::scope(|scope| {
        let scene = &scene;
        for ((points, normals), out) in points
            .chunks(chunk)
            .zip(normals.chunks(chunk))
            .zip(out.chunks_mut(chunk))
        {
            scope.spawn(move || scene.sample(points, normals, out, radius, bias, rays));
        }
    });
    0
}

// Average visibility of an area light at infinity. A fixed sequence keeps the
// penumbra smooth across adjacent brushes even when their sample grids differ.
#[no_mangle]
pub unsafe extern "C" fn gl_sun(
    verts: *const Triangle, ntri: usize, xyz: *const V, normals: *const V,
    n: usize, out: *mut f32, directions: *const V, count: usize, workers: usize,
) -> i32 {
    if n == 0 { return 0; }
    if verts.is_null() || xyz.is_null() || normals.is_null() || out.is_null()
        || directions.is_null() || !(1..=512).contains(&count) { return 1; }
    let scene = Scene::new(std::slice::from_raw_parts(verts, ntri));
    let points = std::slice::from_raw_parts(xyz, n);
    let normals = std::slice::from_raw_parts(normals, n);
    let out = std::slice::from_raw_parts_mut(out, n);
    let rays:Vec<Ray> = std::slice::from_raw_parts(directions,count).iter()
        .map(|&d| Ray { d, inv: d.map(|c| if c.abs()<1e-10 {1e10f32.copysign(c)} else { 1. / c }) })
        .collect();
    let chunk = n.div_ceil(workers.clamp(1,32)).max(4096);
    thread::scope(|scope| {
        let scene = &scene;
        let rays = rays.as_slice();
        for ((points, normals), out) in points.chunks(chunk).zip(normals.chunks(chunk))
            .zip(out.chunks_mut(chunk)) {
            scope.spawn(move || {
                for ((&p, &normal), value) in points.iter().zip(normals).zip(out) {
                    if dot(normal,rays[0].d) < -0.07 { *value=0.; continue; }
                    let eye=add(p,mul(normal,0.42));
                    let mut visible=0;
                    for &ray in rays {
                        if scene.nearest(eye,ray,3400.) >= 3400. { visible+=1; }
                    }
                    *value=visible as f32 / rays.len() as f32;
                }
            });
        }
    });
    0
}
