// Finite openings. Solid geometry outside the room should still stop the
// outdoor sun, while the sky visible in a lightwell ends inside its frame.
struct Window {
    center:V,
    radius:V,
    axis:usize,
    sun:V,
    depth:f32,
    power:f32,
    tint:f32,
    ambient:f32,
    warm:f32,
    area:f32,
    samples:Vec<V>,
    disk:Vec<Ray>,
}

pub struct Garden {
    scene:Scene,
    windows:Vec<Window>,
}

impl Window {
    fn new(raw:&[f32;14])->Window {
        let c=[raw[0],raw[1],raw[2]];
        let r=[raw[3],raw[4],raw[5]];
        let d=unit([raw[6],raw[7],raw[8]]);
        let k=if r[0]==0. {0} else if r[1]==0. {1} else {2};
        let u=(k+1)%3;
        let v=(k+2)%3;
        let a=unit(cross(d,[0.,0.,1.]));
        let b=unit(cross(a,d));
        let disk=(0..64).map(|i|{
            // Scrambled irrational increments retain coverage even when
            // evaluating only the first few samples in a draft.
            let (s,t)=(i as f32 *2.39996323+0.41).sin_cos();
            let radius=(0.5+i as f32*0.691918).fract().sqrt();
            let width=if k==2 {0.0058} else {0.0071};
            direction(unit(add(d,mul(add(mul(a,s),mul(b,t)),radius*width))))
        }).collect();
        let samples=(0..64).map(|i|{
            let mut p=c;
            p[u]+=r[u]*(2.*(0.52+i as f32*0.75487766).fract()-1.);
            p[v]+=r[v]*(2.*(0.73+i as f32*0.56984029).fract()-1.);
            p
        }).collect();
        Window{center:c,radius:r,axis:k,sun:d,depth:raw[9],power:raw[10],
            ambient:raw[11],tint:raw[12],warm:raw[13],area:4.*r[u]*r[v],samples,disk}
    }

    fn contribution(&self,scene:&Scene,p:V,n:V,ns:usize,na:usize,result:&mut [f32;4]){
        let k=self.axis;
        let delta=sub(self.center,p);
        let rise=delta[k];
        let t=rise/self.sun[k];
        if t<0.05 || t>1250. {return;}
        let u=(k+1)%3;
        let v=(k+2)%3;
        let cosine=dot(self.sun,n);
        if self.power>0. && cosine>0.015{
            let margin=t*0.018+0.2;
            if (t*self.sun[u]-delta[u]).abs()<self.radius[u]+margin &&
               (t*self.sun[v]-delta[v]).abs()<self.radius[v]+margin {
                let mut hits=0;
                for &ray in &self.disk[..ns]{
                    let dist=rise/ray.d[k];
                    if (dist*ray.d[u]-delta[u]).abs()>self.radius[u] ||
                       (dist*ray.d[v]-delta[v]).abs()>self.radius[v] {continue;}
                    // Include rails, bamboo, and crossbars behind the glazing.
                    let end=dist+self.depth/ray.d[k].abs();
                    if scene.nearest(p,ray,end)>=end {hits+=1;}
                }
                result[2]=f32::max(result[2],cosine.sqrt()*self.power*hits as f32/ns as f32);
            }
        }
        if na==0 || dot(delta,delta)>790.*790. || dot(delta,n)+
            (self.radius[u]*n[u]).abs()+(self.radius[v]*n[v]).abs()<0. {return;}
        // Integrate the projected solid angle with finite, occluded samples.
        let mut sky=0.;
        let pad=0.098*self.area;
        for &s in &self.samples[..na] {
            let path=sub(s,p);
            let d2=dot(path,path).max(0.0001);
            let len=d2.sqrt();
            let ray=direction(mul(path,1./len));
            let cos=dot(n,ray.d);
            if cos<=0. {continue;}
            if scene.nearest(p,ray,len-0.6)<len-0.6 {continue;}
            sky+=(0.12+0.88*cos)*ray.d[k].abs()/(d2+pad);
        }
        let flux=sky*self.area/(na as f32);
        result[0]+=flux*self.ambient;
        result[1]+=flux*self.ambient*self.tint;
        result[3]+=flux*self.warm;
    }
}

#[no_mangle]
pub unsafe extern "C" fn gp_openings(tri:*const Triangle, ntri:usize, ports:*const [f32;14], nw:usize)->*mut Garden {
    let scene=Scene::new(std::slice::from_raw_parts(tri,ntri));
    let windows=std::slice::from_raw_parts(ports,nw).iter().map(Window::new).collect();
    Box::into_raw(Box::new(Garden{scene,windows}))
}

#[no_mangle]
pub unsafe extern "C" fn gp_release(garden:*mut Garden) {
    if !garden.is_null(){drop(Box::from_raw(garden));}
}

#[no_mangle]
pub unsafe extern "C" fn gp_through(
    garden:*const Garden, pts:*const V, normals:*const V, n:usize,
    out:*mut f32, ns:usize, na:usize, threads:usize)->i32 {
    if n==0 {return 0;}
    if garden.is_null() || pts.is_null() || normals.is_null() || out.is_null()
        || ns==0 || ns>64 || na>64 {return 1;}
    let model=&*garden;
    let points=std::slice::from_raw_parts(pts,n);
    let slice=if na==0 {1} else {4};
    let normals=std::slice::from_raw_parts(normals,if na==0 {1} else {n});
    let results=std::slice::from_raw_parts_mut(out,n*slice);
    let chunk=n.div_ceil(threads.clamp(1,8)).max(4096);
    thread::scope(|scope| {
        for (index,(src,dst)) in points.chunks(chunk).zip(results.chunks_mut(chunk*slice)).enumerate(){
            scope.spawn(move|| {
                for (j,(&p,r)) in src.iter().zip(dst.chunks_mut(slice)).enumerate() {
                    let normal=normals[if na==0 {0} else {index*chunk+j}];
                    let eye=add(p,mul(normal,0.29));
                    let mut value=[0.;4];
                    for window in &model.windows {
                        window.contribution(&model.scene,eye,normal,ns,na,&mut value);
                    }
                    if na==0 {r[0]=value[2];}
                    else {r.copy_from_slice(&value);}
                }
            });
        }
    });
    0
}
