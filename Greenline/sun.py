"""Daylight and indirect-light baking for Process Last, written to native LDR/HDR luxels.
Coordinates are canonical. Shadow boundaries meet across surfaces and both teams use
the same physical treatment, including the direction of the skylight in local space.
"""
from room import *
from calibration.foreground import shade
from scipy.ndimage import map_coordinates, gaussian_filter
def decode(a):
    return np.ldexp(a[:,:3].astype('f'),a[:,3,None].view('i1'))
def encode(rgb):
    rgb=np.maximum(rgb,0.)
    e=np.frexp(rgb.max(axis=-1))[1]-8
    ans=np.empty((len(e),4),'u1')
    ans[:,:3]=np.clip(np.rint(np.ldexp(rgb,-e[:,None])),0,255).astype('u1')
    ans[:,3]=np.where(rgb.max(axis=-1)<1e-5,0,e).astype('i1').view('u1')
    ans[rgb.max(axis=-1)<1e-5]=0
    return ans
def step(x,w=1.):
    t=np.clip(x/(w*2.)+.5,0.,1.)
    return (3.-2.*t)*t*t
def within(x,a,b,w):
    return step(x-a,w)*step(b-x,w)
def bell(x):
    return np.exp(-x*x)
def mix(a,b,x):
    return a+(b-a)*x[:,None]
def color(t,vec):
    return t[:,None]*np.array(vec,np.float32)
def project(s,keys,tx):
    v=s.v;faces=v.faces.copy()
    old=decode(np.frombuffer(v.lumps[53],np.uint8).reshape(-1,4))
    records=[];xyz=[];previous=[];ids=[];offset=0
    for i,k in keys.items():
        of=v.faces[i];f=faces[i]
        assert int(of['lofs'])>=0 and list(of['style'])==[0,255,255,255]
        olduv=v.tinfo[of['tx'],8:16].astype('f').reshape(2,4)
        P=s.xyz[i]-s.pivot[i]
        # Non-displacement faces use the native 32-unit extent plus edge sample.
        lm=olduv.copy()
        goal={'floor':3.,'wall':4.,'ramp':2.,'grate':3.,'band':4.,'porcelain':4.,
              'lime':1.,'skirt':1.,'hidden':16.,'truss':8.,'ceiling':6.,'glassclear':8.}.get(k,6.)
        if s.ct[i,2]<455 or s.ct[i,2]>1262:goal=12.
        if k in ('lime','skirt') and s.ct[i,1]<1153:goal=.65
        if k=='ramp':goal=1.8
        if k=='floor' and s.ct[i,2]==480:goal=2.5
        R=P@olduv[:,:3].T
        span=np.ptp(R,axis=0)
        gains=np.minimum(31/np.maximum(span,.00001),1./np.maximum(np.linalg.norm(olduv[:,:3],axis=1)*goal,.0001))
        gains=np.minimum(gains,16.)
        lm[:,:3]*=gains[:,None];lm[:,3]=0.
        projected=P@lm[:,:3].T
        lo=np.floor(projected.min(0)).astype(int)
        hi=np.ceil(projected.max(0)).astype(int)
        w,h=hi-lo+1
        assert 1<w<=34 and 1<h<=34, (i,k,w,h)
        f['lmin']=lo;f['lsize']=hi-lo
        f['tx']=tx.tx(s,i,k,lm.ravel())
        eq=v.planes[f['planenum']]
        A=np.vstack([lm[:,:3],eq[None,:3]]).astype(float)
        grid=np.arange(w*h)
        uv=np.array([grid%w+lo[0],grid//w+lo[1],np.full(w*h,eq[3])])
        p=(np.linalg.inv(A)@uv).T
        # The old bake is a small crease term, never a hue or a direct light source.
        rows=(p@olduv[:,:3].T+olduv[:,3]-of['lmin']).T
        ow,oh=of['lsize']+1;base=int(of['lofs']//4)
        source=old[base:base+ow*oh].reshape(oh,ow,3).mean(axis=-1)
        source=np.minimum(1.,np.power(source*.0125,.43))
        prior=map_coordinates(source,rows[::-1],order=1,mode='nearest')
        records.append((i,offset,w*h))
        xyz.append(((p+s.pivot[i])*s.flip[i]).astype('f'))
        previous.append(prior)
        ids.append(np.full(w*h,i,'i'))
        offset+=w*h
    return faces,records,np.concatenate(xyz),np.concatenate(ids),np.concatenate(previous)
def roof(x,y,z):
    # The octagonal roof perimeter projects over the bowl, with contact-softened
    # mullions. A second diffuse pass carries the shafts onto the far side of the ramp.
    dz=1264.-z
    ax=x-3424-.146*dz
    ay=y-1280+.40*dz
    ax=ax+.058*(y-1000)
    d=np.minimum.reduce([360-abs(ax),360-abs(ay),.7071*(510-abs(ax)-abs(ay))])
    shape=step(d,6)
    u=x-.146*(480.-z)+.09*(y-1000)
    shade1=within(u,3209,3221,2.1)
    shade2=within(u,3303.5,3316.5,2.3)
    shade3=within(u,3597,3632,4.0)
    # Lamps, aperture ribs and the cross rails higher up on the roof.
    rib=within(y-.40*(z-480.)+.065*(x-3424),819,831,3.8)
    shape*=1.-.86*np.maximum.reduce([shade1,shade2,shade3,rib])
    far=within(x-.146*(480.-z),3180,3716,10)*within(y,999,1293,9)
    trans=y+.257*(x-3200.)-.14*(z-480.)
    bar=within(trans,1229,1251,3.)
    bar2=within(x,3274,3303,3.)
    far*=1.-.9*np.maximum(bar,bar2)
    detail=within(x,3390,3782,7)*within(y,1290,1520,13)
    detail*=1.-.74*within((y-.4*(x-3456))%154,66,92,4)
    shape=mix1(shape,np.maximum(far,detail*.70),step(y-1094,38))
    # Secondary beams crossing the left trench and the side platforms.
    edge=within(x-.45*(y-1280),2880,3300,11)*within(y,1150,1770,14)
    edge*=1.-.91*within((x+.48*y)%156,52,105,4.5)
    return np.maximum(shape,.88*edge)
def mix1(a,b,t):
    return a+(b-a)*t
def deck_weight(x,y):
    # The upper landing merges into two galleries. Hand back to their native
    # lightmap before reaching the outermost edges of the shared tile sheet.
    return step(3776.-x,47)*within(y,1072.,1472.,38.)
def fixtures(P,normal,base):
    # Analytic area approximation for the suspended fittings and cove strips.
    for name,p,axis,length in json.loads((BASE/'trim/lights.json').read_text()):
        p=np.array(p,'f'); axis=np.array(axis,'f')
        margin=165. if name=='cove' else 133.
        allowed=abs(axis)*(length*.5)+margin
        hit=np.flatnonzero((abs(P[:,0]-p[0])<allowed[0])&(abs(P[:,1]-p[1])<allowed[1])&(abs(P[:,2]-p[2])<allowed[2]))
        if not len(hit):continue
        rel=p-P[hit]
        delta=rel-np.clip((rel*axis).sum(1),-length*.5,length*.5)[:,None]*axis
        d=np.linalg.norm(delta,axis=1)
        orient=np.maximum(0,(delta*normal[hit]).sum(1)/np.maximum(.01,d))
        if name=='cove':
            amount=(.76*bell(d/37)+.24*bell(d/86))*(.48+.52*orient)
            base[hit]+=color(amount,(.25,.32,.045))
        else:
            amount=(.72*bell(d/41)+.28*bell(d/89))*(.42+.58*orient)
            base[hit]+=color(amount,(.37,.31,.16))
def lighting(s,keys,P,F,old,correction=None):
    mat=np.full(len(s.v.faces),'',dtype='<U13')
    for i,k in keys.items():mat[i]=k
    mat=mat[F]
    n=s.nrm[F].astype('f')
    x,y,z=P.T;nx,ny,nz=n.T
    left=np.minimum(y,2560.-y)
    cx=x-3424;cy=y-1280
    central=step(575.-abs(cx),130)*step(638.-abs(cy),145)
    high=step(z-902,180)
    sunlight=roof(x,y,z)
    up=(nz>.33)
    vertical=(abs(nz)<=.33)
    cove=np.maximum(step(x-3980,200),step(645.-left,190))
    booth=(x>=3810)&(x<=3970)&(left>1002)
    floor=up&(z<=620.)
    stage=within(x,3380,3770,10)*within(y,1105,1455,10)*within(z,575,580,3.)
    # Soft cool skylight mixed into the interior and a green bounce under the galleries.
    base=np.array([.88,.872,.868],'f') + color(high,(.017,.027,.039))
    base+=color(central,(.028,.028,.039))
    base+=color(cove,(-.108,-.079,-.149))
    base+=color(step(500-z,72),(-.029,-.035,-.028))
    # Roof and canopy shade.
    ceiling=nz<-.33
    t=bell((cx)/550)*bell(cy/560)
    base[ceiling]=(np.array([.686,.702,.644]) + color(t,(.22,.19,.175))
                   +color(high,(.065,.062,.060)))[ceiling]
    # Sun on the bowl floor. Much stronger light on the main capture plinth.
    base[floor]=(np.array([.765,.773,.807])+color(cove,(-.029,.008,-.099))
                +color(central,(.028,.027,.02))+color(stage,(.082,.071,.043)))[floor]
    # Reflect the neutral skylight on the actual walking surfaces. A white
    # landing should carry the same indirect fill as its adjoining slope.
    passage=up&(z>=530.)&(z<=790.)&((mat=='floor')|(mat=='ramp')|(mat=='white'))
    gallery=step(575.-left,110.)
    landing=step(z-622.,74.)
    weight=passage*np.maximum(gallery,landing)
    target=(np.array([.800,.806,.773],'f')+color(central,(.013,.013,.024))
            +color(landing,(.024,.021,.022)))
    base=mix(base,target,weight)
    light=sunlight*up*(z<975.)
    light*=1.-.8*step(abs(cy)-687,75)
    # Additional diagonal beam across both side ramps.
    side=within(x,3160,3750,12)*step(970-left,14)*step(left-616,18)
    cut=1.-.83*within((x-.48*y+.25*z)%238,42,76,5)
    light=np.maximum(light,side*cut*.85*up*(z<620.))
    # World-space highlights on the capture deck are too narrow for a 32x32
    # luxel patch. Keep the low-frequency fill, bounce and AO in the lightmap.
    deck=(mat=='floor')&(nz>.99)&(abs(z-576.)<.1)&(x>3370)&(x<=3840.)
    light[deck]=mix1(light[deck],.93,deck_weight(x[deck],y[deck]))
    # The east wall carries a high, warm projected band interrupted by three mullions.
    tower=vertical&booth
    along=y-.72*(z-960.)-.14*(x-3840)
    trans=within((along+26)%186,30,134,9)
    beam=within(y,1018,1555,19)*within(z,575,1252,28)*trans
    light=np.where(tower,beam,light)
    # Angled shadows on gallery fronts continue across beam work and wall joints.
    panel=vertical&(~booth)&(x>=3670)&(x<4190)
    u=y-.4*z
    swath=within((u+84)%417,34,297,12)*(1.-.83*within((u+84)%417,167,196,7))
    light=np.where(panel,swath*.95*step(4175-x,83),light)
    outer=vertical&(abs(ny)>.57)&(left>=526)&(abs(cy)>398)&(z>553.)
    q=x+.68*z+.16*(left-620)
    stripes=within((q+65)%364,58,208,10)*(1.-.87*within((q+65)%364,141,163,6))
    light=np.where(outer,stripes*(.66+.22*high),light)
    # The upper storage room is behind the opaque display back. Its side
    # windows admit diffuse daylight. Projecting the exterior mullions right
    # through that back wall made stair-stepped dark bars indoors.
    mid=s.ct[F]
    inset=np.minimum(mid[:,1],2560.-mid[:,1])
    interior=((s.low[F,2]>=767.9)&(s.high[F,2]<=1088.1)&
              (mid[:,0]>=3859.9)&(inset>=1035.9)&vertical&
              ((mid[:,0]>=3931.9)|(nx>0.)|(mid[:,0]==3860.)))
    diffuse=bell((left-1084.)/111.)*bell((z-865.)/93.)*bell((x-3894.)/173.)
    light=np.where(interior,.105+.38*diffuse,light)
    # Alternating shadows fall across the lower riser as well as the porcelain tile.
    foundation=vertical&(z<=576)&(z>456)&~((abs(x-3008)<.1)&(left>1150))
    light=np.where(foundation, sunlight*.61,light)
    if correction is not None:
        light=np.where(correction[F]>=0.,correction[F],light)
    # Interior reflected light behind the smoked lime glass.
    # The display light lives below the slab, behind the inner booth walls.
    # Keep it off the walkway, door reveals, stairs and upper room.
    inside=(s.low[F,2]<759.9)&(s.ct[F,0]>3815)&(np.minimum(s.ct[F,1],2560.-s.ct[F,1])>=1023.9)
    vitrine=step(x-3925,61.)*step(left-1072.,46.)*step(750.-z,25.)*inside
    base+=color(vitrine,(.084,.238,-.43))
    glow=bell((x-3828)/159)*bell((y-1280)/218)*bell((z-606)/135)
    base+=color(glow,(.028,.045,-.012))
    green=bell((x-3078)/118)*bell((y-1090)/154)*bell((z-490)/96)
    base+=color(green,(.027,.058,-.044))
    # Lamplight in the undercroft.
    low=step(447.-z,40.)
    base=mix(base,np.array([.74,.90,.392])+color(bell((y-945)/98)+bell((y-1615)/98),(.32,.33,.041)),low)
    base+=color(light,(.348,.279,.205))
    base+=color((mat=='white').astype('f'),(-.053,-.045,-.048))
    base+=color((mat=='trim').astype('f'),(.053,.051,.041))
    base+=color((mat=='truss').astype('f'),(.015,.017,.01))
    base+=color((mat=='ramp').astype('f'),(.016,.017,.017))
    base+=color((mat=='grate').astype('f'),(.33,.344,.212))
    base+=color((mat=='shutter').astype('f'),(-.009,-.010,-.023))
    base+=color((mat=='ceiling').astype('f'),(.036,.024,.016))
    # Light point bowls focused on each up-light at the platform foot.
    for i in [3384,3672]:
        for j in [1113,1447]:
            base+=color(bell((x-i)/48)*bell((y-j)/58)*bell((z-506)/86),(.26,.205,.104))
    fixtures(P,n,base)
    base*=1.-(.037*(1.-old[:,None]))
    base+=color(1.-low,(.018,.027,.063))
    base+=color(central*(1.-low)*vertical,(.005,.011,.036))
    # Lime corner: sample at high density so the foreground bamboo silhouettes
    # remain soft, with a different sheen on the steel jamb and the diagonal cladding.
    near=(mat=='lime')|(mat=='skirt')
    target=shade(x[near],left[near],z[near])
    albedo=np.broadcast_to(np.array([166.,213.,8.],'f'),target.shape).copy()
    skirt=(z[near]<536.)&(mat[near]=='skirt')
    albedo[skirt]=[227,227,223]
    target[skirt]=[180,181,170]
    base[near]=target/albedo
    return 222.*(np.clip(base,.16,1.85)**2.2)
def ambient(s,source,index):
    # Leaf ambient probes used by dynamic characters. Only the two last rooms.
    v=s.v
    data=np.frombuffer(v.lumps[source],np.uint8).reshape(-1,28).copy()
    ranges=np.frombuffer(v.lumps[index],'<u2').reshape(-1,2)
    idx=np.flatnonzero(ranges[:,0])
    rows=np.concatenate([np.arange(int(ranges[k,1]),int(ranges[k].sum())) for k in idx])
    blocks=np.repeat(idx,ranges[idx,0].astype(int))
    a=v.leaves['mins'][blocks].astype('f');b=v.leaves['maxs'][blocks].astype('f')
    position=a+(b-a)*data[rows,24:27]/255.
    x,y,z=position.T
    m=(x*y>0.)&(abs(x)>2687)&(abs(x)<4225)&(abs(y)>255)&(abs(y)<2305)&(z>=452)&(z<1264)
    rows=rows[m]
    rgb=decode(data[rows,:24].copy().reshape(-1,4))
    # Ambient cube samples are linear radiance, not lightmap byte intensities.
    # Retain variation on players and first-person arms in the bright atrium.
    rgb=rgb*.92+np.array([.112,.115,.104])
    data[rows,:24]=encode(rgb).reshape(-1,24)
    return data.tobytes()
def bake(s,keys,tx):
    v=s.v
    faces,records,P,F,old=project(s,keys,tx)
    print(f'Daylight on {len(P):,} points.',flush=True)
    colors=np.empty((len(P),3),'f')
    for start in range(0,len(P),200000):
        z=slice(start,start+200000)
        colors[z]=lighting(s,keys,P[z],F[z],old[z],tx.sunlight)
    from occlusion.trace import sample
    ao=sample(s,P,s.nrm[F],face_ids=F,props=True)
    colors *= np.array([1.422,1.411,1.455],'f')
    import coatings
    for i,j,cnt in records:
        key=keys[i]
        variant=coatings.select(s,i,key)
        if variant and variant!='deck':
            colors[j:j+cnt]=coatings.FINISH[variant][-1]
            if variant=='post':ao[j:j+cnt]*=.26
        elif key in ('glassclear','boothglass','grate'):colors[j:j+cnt]*=.74
    colors *= (1.-.52*np.minimum(ao,.82))[:,None]
    from stitch import stitch
    stitch(s,faces,tx,records,colors)
    assert np.isfinite(colors).all()
    result={}
    for n in (53,8):
        out=bytearray(v.lumps[n])
        rgb=colors if n==53 else colors*.91
        encoded=encode(rgb)
        averages=encode(np.stack([rgb[j:j+count].mean(axis=0) for i,j,count in records]))
        for r,(i,j,count) in enumerate(records):
            out.extend(averages[r].tobytes())
            faces[i]['lofs']=len(out)
            out.extend(encoded[j:j+count].tobytes())
        result[n]=out
    result.update({7:faces.tobytes(),58:faces.tobytes(),55:ambient(s,55,51),56:ambient(s,56,52)})
    return result
