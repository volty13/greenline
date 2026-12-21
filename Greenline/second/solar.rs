// Compiled after occlusion/trace.rs. Keep the immutable acceleration tree
// across chart batches. For direct light any hit is sufficient.
#[no_mangle]
pub unsafe extern "C" fn sy_open(vertices: *const Triangle, count: usize) -> *mut std::ffi::c_void {
    if vertices.is_null() || count == 0 {
        return std::ptr::null_mut();
    }
    Box::into_raw(Box::new(Scene::new(std::slice::from_raw_parts(
        vertices, count,
    ))))
    .cast()
}

#[no_mangle]
pub unsafe extern "C" fn sy_close(ptr: *mut std::ffi::c_void) {
    if !ptr.is_null() {
        drop(Box::from_raw(ptr.cast::<Scene>()));
    }
}

impl Scene {
    #[inline(always)]
    fn sunlit(&self, eye: V, ray: Ray) -> bool {
        let mut i = 0;
        while i < self.nodes.len() {
            let node = &self.nodes[i];
            if !node.bounds.intersects(eye, ray, 3400.) {
                i = node.skip as usize;
                continue;
            }
            if node.count != 0 {
                for f in &self.faces[node.start as usize..(node.start + node.count) as usize] {
                    if f.nearest(eye, ray, 3400.) < 3400. {
                        return false;
                    }
                }
            }
            i += 1;
        }
        true
    }
}

#[no_mangle]
pub unsafe extern "C" fn sy_disk(
    ptr: *const std::ffi::c_void,
    xyz: *const V,
    normals: *const V,
    n: usize,
    out: *mut f32,
    directions: *const V,
    count: usize,
    workers: usize,
) -> i32 {
    if n == 0 {
        return 0;
    }
    if ptr.is_null()
        || xyz.is_null()
        || normals.is_null()
        || out.is_null()
        || directions.is_null()
        || !(1..=512).contains(&count)
    {
        return 1;
    }
    let scene = &*ptr.cast::<Scene>();
    let points = std::slice::from_raw_parts(xyz, n);
    let normals = std::slice::from_raw_parts(normals, n);
    let out = std::slice::from_raw_parts_mut(out, n);
    let rays: Vec<Ray> = std::slice::from_raw_parts(directions, count)
        .iter()
        .map(|&d| Ray {
            d,
            inv: d.map(|c| {
                if c.abs() < 1e-10 {
                    1e10f32.copysign(c)
                } else {
                    1. / c
                }
            }),
        })
        .collect();
    let chunk = n.div_ceil(workers.clamp(1, 32)).max(4096);
    thread::scope(|scope| {
        let rays = rays.as_slice();
        for ((points, normals), out) in points
            .chunks(chunk)
            .zip(normals.chunks(chunk))
            .zip(out.chunks_mut(chunk))
        {
            scope.spawn(move || {
                for ((&p, &normal), value) in points.iter().zip(normals).zip(out) {
                    if dot(normal, rays[0].d) < -0.07 {
                        *value = 0.;
                        continue;
                    }
                    let eye = add(p, mul(normal, 0.42));
                    let mut visible = 0;
                    for &ray in rays {
                        visible += scene.sunlit(eye, ray) as usize;
                    }
                    *value = visible as f32 / count as f32;
                }
            });
        }
    });
    0
}
