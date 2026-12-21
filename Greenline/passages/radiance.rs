// Compiled after occlusion/trace.rs to share its exact scene, BVH and ray tests.
// Coordinate space is the original BSP, not a fold at X=0 (the stairs cross it).
fn direction(d: V) -> Ray {
    Ray { d, inv: d.map(|c| if c.abs()<1e-10 {1e10f32.copysign(c)} else {1./c}) }
}
fn integrate(scene:&Scene,p:V,n:V,lamps:&[[f32;9]],samples:&[[f32;3]],sky:&[Ray])->V {
    let o=add(p,mul(n,0.42));
    // Cosine-weighted sky visibility. A small remainder for distant white
    // walls carries a little outside fill into the mouths of the tunnels.
    let mut daylight=0.;
    let mut horizon=0.;
    for &ray in sky {
        let c=dot(ray.d,n);
        if c<=0. {continue;}
        let hit=scene.nearest(o,ray,2600.);
        daylight+=c*(if hit>=2600. {1.} else {0.09*(hit/510.).min(1.).powi(2)});
        horizon+=c*(hit/460.).min(1.);
    }
    let factor=2./sky.len() as f32;
    let mut electric=0.;
    // Each luminaire is a finite rectangular emitter. Cast to the actual
    // panel, stopping before its surface, to retain shadows behind the ducts.
    for light in lamps {
        let mid=[light[0],light[1],light[2]];
        let half=[light[3],light[4],light[5]];
        let delta=sub(mid,o);
        let reach=light[7];
        let r2=dot(delta,delta)/(reach*reach);
        if r2>=14.44 || delta[2]< -5.0 { continue; }
        let ln=dot(half,half).sqrt();
        // A wall diffuser is far slimmer than the overhead panels.
        // Sampling past its lip would put light inside the wall.
        let minor=if ln>0.2 {mul([-half[1],half[0],0.],light[8]/ln)} else {[0.,4.,0.]};
        let axis=if ln>0.2 {half} else {[4.,0.,0.]};
        if dot(n,delta)+dot(n,axis).abs()+dot(n,minor).abs()<0. {continue;}
        let mut sum=0.;
        let fade=((14.44-r2)/6.).clamp(0.,1.);
        for a in samples {
            let v=add(delta,add(mul(axis,a[0]),mul(minor,a[1])));
            let d2=dot(v,v).max(0.01);
            let d=d2.sqrt();
            let ray=direction(mul(v,1./d));
            let cos=dot(n,ray.d);
            if cos<=0. || d<0.7 {continue;}
            if scene.nearest(o,ray,d-0.64)<d-0.64 {continue;}
            let gain=1./(1.+d2/(reach*reach));
            let emission=0.28+0.72*ray.d[2].clamp(0.,1.);
            sum+=cos.sqrt()*emission*gain;
        }
        electric+=light[6]*sum*fade/samples.len() as f32;
    }
    [daylight*factor,horizon*factor,electric]
}

#[no_mangle]
pub unsafe extern "C" fn gp_irradiance(
    tri:*const Triangle, ntri:usize, pts:*const V, normals:*const V, n:usize,
    lights:*const [f32;9], count:usize, out:*mut V,
    sky_count:usize, ns:usize, threads:usize
)->i32 {
    if n==0 {return 0;}
    if tri.is_null() || pts.is_null() || normals.is_null() || lights.is_null() || out.is_null()
        || ntri==0 || count==0 || !(1..=512).contains(&sky_count) || !(1..=128).contains(&ns) {return 1;}
    let scene=Scene::new(std::slice::from_raw_parts(tri,ntri));
    let lamps=std::slice::from_raw_parts(lights,count);
    let points=std::slice::from_raw_parts(pts,n);
    let norm=std::slice::from_raw_parts(normals,n);
    let outputs=std::slice::from_raw_parts_mut(out,n);
    let sky:Vec<_>=(0..sky_count).map(|k|{
        let z=(k as f32+0.5)/sky_count as f32;
        let r=(1.-z*z).sqrt();
        let (s,c)=(k as f32*2.39996323+0.376).sin_cos();
        direction([r*c,r*s,z])
    }).collect();
    let samples:Vec<_>=(0..ns).map(|j|{
        let x=(j as f32+0.5)/ns as f32;
        let y=(j as f32*0.618034+0.387).fract();
        [x*2.-1.,y*2.-1.,0.]
    }).collect();
    let chunk=n.div_ceil(threads.clamp(1,8)).max(2048);
    thread::scope(|scope| {
        let scene=&scene;
        let sky=&sky;
        let samples=&samples;
        for ((pos,ns),result) in points.chunks(chunk).zip(norm.chunks(chunk)).zip(outputs.chunks_mut(chunk)) {
            scope.spawn(move|| {
                for ((&p,&n),out) in pos.iter().zip(ns).zip(result.iter_mut()){
                    *out=integrate(scene,p,n,lamps,samples,sky);
                }
            });
        }
    });
    0
}
