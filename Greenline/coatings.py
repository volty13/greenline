"""Material-space supplement for cast shadows finer than Source's 32-luxel face limit.
All masks are procedural functions of the map geometry. No rendered images are used.
"""
from room import *
from calibration.foreground import shade
from sun import step,within,roof,bell,deck_weight
import textiles,hashlib
from penumbra import side_sun
ROOT_ART=BASE/'build/finishes'
def slab(n,span,offset=0):
    return (np.arange(n,dtype='f')+.5)*(span/n)+offset
def coat_mask(u,c):
    return np.asarray(u)[...,None]*np.asarray(c,dtype='f')
def edge(x,width,soft):
    return step(width-np.abs(x),soft)
def center(x,w):
    return (x+w*.5)%w-w*.5
# The lower reveal stops at the vertical seam on the diagonal leaf. Carrying
# it across the narrow return forms a chevron from the opposite ramp.
LOWER=644.+.22935*88.-.26622*304.
def jamb():
    # Nine unwrap islands for each of the flange, web and chamfer planes.
    # joints pass through the same planes even where there is an actual depth step.
    W,H=2048,4096
    U=slab(W,512)[None,:];Z=1280.-slab(H,1024)[:,None]
    x=2944.+(U-418.)*.70710678;y=1088.+x-2944.
    for yu,b in ((1048,2),(1052,54),(1084,106),(1088,158)):
        mask=(U>=b-2)&(U<b+50)
        x[mask]=2896.+U[mask]-b;y[mask]=yu
    for xu,b,o,w in ((2904,210,1024,64),(2944,278,1024,64),(2908,346,1052,32),(2940,382,1052,32)):
        mask=(U>=b-2)&(U<b+w+2)
        x[mask]=xu;y[mask]=o+U[mask]-b
    upper=644.-.61248*(x-2920.)+.44365*(y-848.)
    lower=644.+.22935*(x-2920.)-.26622*(y-848.)
    data=np.zeros((H,W,3),'u1')
    rng=np.random.default_rng(311)
    for r in range(0,H,128):
        h=Z[r:r+128]
        sky=shade(x,y,h).reshape(h.shape[0],W,3)
        skirt=(h<536.)
        sky=np.where(skirt[:,:,None],np.array([184,186,173],'f'),sky)
        # One narrow reflected line separates the two face angles of the casing.
        vertical=edge(x-2955.7,.28,.18)*(U>416)
        cut=np.where((U>=418.)&(x>=2955.7),
                     np.minimum(abs(h-upper),abs(h-lower)),abs(h-upper))
        cut=np.minimum(cut,np.where(h>upper+55,abs(center(h-upper,141.71944)),999.))
        border=np.maximum(vertical,edge(cut,np.where(U<54,.285,.387),.19))
        border=np.maximum(border,edge(h-536,.30,.15))
        lowlight=np.maximum(edge(cut-.47,.35,.37),vertical*.32)
        sky*=1.-.112*lowlight[:,:,None]
        sky=sky*(1.-border[...,None])+coat_mask(border,(244.,245.,226.))
        sky+=rng.normal(0,.51,sky.shape[:2]).astype('f')[...,None]
        data[r:r+128]=np.clip(np.rint(sky),0,255)
    return data
def texture(src):
    buf=(BASE/'shell/tf/materials/greenline'/('gl_'+src+'.vtf')).read_bytes()
    w,h=st.unpack_from('<HH',buf,16)
    assert w==h and u32(buf,52)==2
    return np.frombuffer(buf,np.uint8)[-3*w*h:].reshape(h,w,3)
def tile(key,X,Y,repeat):
    ref=texture(key)
    med=np.array({'floor':[227,225,221],'ramp':[225,223,219],'wall':[227,227,223]}[key],'f')
    u=(X*len(ref)/repeat).astype('i')%len(ref)
    v=(Y*len(ref)/repeat).astype('i')%len(ref)
    return ref[v,u].astype('f')/med
def cast_bowl():
    W,H=2048,4096
    x=slab(W,1024,2816)[None,:];Y=slab(H,2048,256)[:,None]
    data=np.empty((H,W,3),'u1')
    rng=np.random.default_rng(922)
    for r in range(0,H,128):
        y=Y[r:r+128]
        # At eye level these are the two slim diagonal frame shadows falling
        # through the main pool. Extend the return bay across the opposite floor.
        sun=roof(np.broadcast_to(x,(len(y),W)),np.broadcast_to(y,(len(y),W)),480.)
        a=x-.37*(y-1070.)
        local=np.maximum.reduce([within(a,3011,3026,2.),within(a,3038,3058,1.8),
                      within(a,3081,3113,2.4),within(a,3134,3145,1.8)])
        local*=within(x,2986,3111,2.5)*within(y,863,1232,6)
        local*=1.-.88*within(x+.04*(y-1000),3067,3095,1.8)
        sun=np.maximum(sun,local)
        sun=side_sun(sun,x,y,480.)
        light=coat_mask(1.-sun,[172,172,184])+coat_mask(sun,[259,242,231])
        # Glossy reflections have a broad low-contrast wash underneath the
        # view-dependent envmap. Keep seam darkening present even in the sunlight.
        bounce=bell((y-975)/46)*bell((x-3157)/129)
        light+=coat_mask(bounce,(9.,12.,-7.))
        light+=coat_mask(bell((x-3024)/61.)*bell((y-1128)/149.),(3.,6.,-4.))
        light+=coat_mask(bell((x-3082)/190)*bell((y-1532)/151),(4.5,8.,-6.))
        for x0,y0 in ((3012,1110),(3012,1450),(3400,1117),(3400,1440),(3704,834),(3704,1726)):
            light+=coat_mask(bell((x-x0)/24)*bell((y-y0)/26),(28,22,10))
        light*=tile('floor',x,y,256)
        # High-frequency engraved joints, constant pitch on all 37 faces.
        groove=np.minimum(abs(center(x,128)),abs(center(y,128)))
        light*=1.-.087*edge(groove,.28,.24)[...,None]
        light+=rng.normal(0,.46,light.shape[:2]).astype('f')[...,None]
        data[r:r+128]=np.clip(np.rint(light*.957),0,255)
    return data
def cast_ramp():
    W=1024;H=1024
    x=slab(W,256,3168)[None,:];y=slab(H,256,1152)[:,None]
    z=480+(x-3200.)*.5
    k=y+.257*(x-3200.)
    bar=within(k,1228,1250,2.1)*step(x-3263,2.1)
    edgebar=within(x-.103*(y-1200.),3273,3302,2.2)*step(k-1234,2.)
    wash=step(1293-y,3.8)*step(x-3194,4.2)
    wash*=1.-.85*np.maximum(bar,edgebar)
    light=coat_mask(1.-wash,[181,182,188])+coat_mask(wash,[254,239,224])
    light*=tile('ramp',x,y,128)
    return np.clip(np.rint(light*.956),0,255).astype('u1')
def cast_deck():
    # One continuous, four texels per unit sheet covers the octagonal top,
    # its thin edge plates and both halves of the adjoining walkway.
    W=2048
    x=slab(W,512.,3328.)[None,:]
    ys=slab(W,512.,1024.)[:,None]
    data=np.empty((W,W,3),'u1')
    for r in range(0,W,128):
        y=ys[r:r+128]
        X,Y=np.broadcast_arrays(x,y)
        mask=deck_weight(x,y)
        wet=roof(X,Y,576.)
        # Match the ramp shadow exactly at the fold before opening out across
        # the flat plate. Its diagonal follows the same skylight rail.
        bar=within(y+.257*(x-3200.),1228.,1250.,2.2)
        ramp=step(1293-y,3.)*(1.-.85*bar)
        arrival=step(3416.-x,24.)*within(y,1168.,1392.,11.)
        target=wet+(ramp-wet)*arrival
        sun=np.array([.348,.279,.205],'f')
        sky=np.array([.89,.90,.96],'f')
        ratio=(sky+coat_mask(target,sun))/(sky+coat_mask(wet+(.93-wet)*mask,sun))
        pigment=tile('floor',x,y,256)*np.array([227.,225.,221.],'f')
        data[r:r+128]=np.clip(np.rint(pigment*ratio),0,255).astype('u1')
    return data
def lintel():
    # White porcelain fascia around the high portrait window.
    y=slab(2048,512,1024)[None,:];z=1216.-slab(1024,256)[:,None]
    u=y-.72*(z-960.)
    a=within((u+26)%186,30,134,3.7)
    a*=1.-.38*within(u,1252,1263,1.9)
    rgb=coat_mask(1.-a,[206,205,216])+coat_mask(a,[258,245,237])
    rgb*=tile('wall',y,1024.-z,256)
    # The projecting rail covers the reveal. Recess just below the rail.
    rgb*=1.-.075*edge(z-1076.,1.4,1.15)[...,None]
    return np.clip(np.rint(rgb*.965),0,255).astype('u1')
# id -> generator, output width,height, texel density, reflection factor, uniform irradiance
FINISH={
 'post':(jamb,2048,4096,4.,.0004,458.),
 'bowl':(cast_bowl,2048,4096,2.,.028,396.),
 'deck':(cast_deck,2048,2048,4.,.010725,None),
 'slope':(cast_ramp,1024,1024,4.,.006,464.),
 'brow':(lintel,2048,1024,4.,.004,469.),
}
def select(s,i,k):
    x,y,z=s.ct[i]; nx,ny,nz=s.nrm[i]
    if k in ('lime','skirt'):return 'post'
    if k=='floor' and abs(z-480.)<.1 and nz>.995:return 'bowl'
    if k=='floor' and abs(z-576.)<.1 and nz>.995 and 3380<x<3840 and 1024<=y<=1520:
        assert s.low[i,0]>=3328 and s.high[i,0]<=3840 and s.low[i,1]>=1024 and s.high[i,1]<=1536
        return 'deck'
    if k=='ramp' and nx<-.35 and 3200<x<3400 and 1160<y<1400:return 'slope'
    if k=='wall' and abs(x-3840.)<.05 and 1107<=y<=1453 and z>975 and nx<-.95:return 'brow'
def wrap(s,i,name):
    x,y,z=s.ct[i];nx,ny,nz=s.nrm[i]
    a=np.zeros((2,4),'f')
    if name in ('bowl','slope','deck'):
        a[0,0]=1;a[1,1]=1
        a[:,3]={'bowl':[-2816.,-256.],'slope':[-3168.,-1152.],'deck':[-3328.,-1024.]}[name]
    elif name=='brow':
        a[0,1]=1;a[0,3]=-1024.
        a[1,2]=-1.;a[1,3]=1216.
    else:
        if abs(ny)>.94:
            b={1048:2,1052:54,1084:106,1088:158}[round(min(y,2560-y))]
            a[0,0]=1.;a[0,3]=b-2896.
        elif abs(nx)>.36 and abs(ny)>.36:
            a[0,0]=math.sqrt(2);a[0,3]=418.-2944.*math.sqrt(2)
        else:
            b,o={2904:(210,1024),2944:(278,1024),2908:(346,1052),2940:(382,1052)}[round(x)]
            a[0,1]=1 if y<1280 else -1
            a[0,3]=b-o+(2560 if y>1280 else 0)
        a[1,2]=-1.;a[1,3]=1280.
    a[:,:3]*=s.flip[i]
    a[:,3]+=a[:,:3]@s.pivot[i]
    return a*FINISH[name][3]
def materials():
    out={}
    textiles.MATROOT=ROOT_ART
    ROOT_ART.mkdir(exist_ok=True,parents=True)
    import inspect
    for name,(generator,w,h,d,t,lum) in FINISH.items():
        key='greenline/gl_'+name
        stamp=ROOT_ART/(name+'.sha')
        source=inspect.getsource(generator)+'\n'+inspect.getsource(roof)+'\n'+inspect.getsource(shade)
        if name=='post':source+=str(LOWER)
        if name=='deck':source+=inspect.getsource(deck_weight)
        if name=='bowl':source+=inspect.getsource(side_sun)
        sha=hashlib.sha256(source.encode()).hexdigest()
        src=ROOT_ART/(key+'.vtf')
        if not (stamp.is_file() and src.is_file() and stamp.read_text()==sha):
            pixels=generator()
            assert pixels.shape==(h,w,3)
            textiles.vtf(key,pixels)
            stamp.write_text(sha)
        out['materials/'+key+'.vtf']=src.read_bytes()
        tint=' '.join(f'{v:.5f}' for v in (t,t,t*.94))
        out['materials/'+key+'.vmt']=('"LightmappedGeneric"\n{\n "$basetexture" "'+key+'"\n "$surfaceprop" "tile"\n "$envmap" "greenline/gl_atrium"\n "$envmaptint" "['+tint+']"\n}\n').encode()
    floor='materials/greenline/gl_bowl'
    base=out[floor+'.vmt']
    for suffix in ('','_b'):
        out[floor+suffix+'.vmt']=base.replace(b'gl_atrium',b'gl_reflection'+suffix.encode('ascii'))
    return out
