"""A local reflection for the polished floor of Greenline Last.

Run with the kit Python. This is a standalone generator. No map or texture
is read. Lights are placed from the local trim stage's layout manifest.
"""
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


ROOT = Path(__file__).resolve().parent
ORIGIN = np.array((3100., 1030., 480.), 'f')
KEY = 'greenline/gl_reflection'
LIGHTS = json.loads((ROOT.parent/'trim/lights.json').read_text())


def color(a):
    return np.asarray(a, dtype='f')


def mix(a, b, q):
    return color(a) + (color(b)-color(a))*q[..., None]


def tint(q, c):
    return q[..., None]*color(c)


def fall(a):
    return np.exp(-a*a)


def smooth(a, b, q):
    t = np.clip((q-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def strip(q, a, b, f):
    return smooth(a-f, a+f, q)*smooth(b+f, b-f, q)


def delta(q, pitch):
    return (q+pitch*.5) % pitch - pitch*.5


def bamboo(u, z):
    """Broken jade and olive behind the five panes of the folded lightwell."""
    green = .48 + .42*fall((u-131.)/85.) + .42*fall((u-263.)/86.)
    green += .16*fall((u-.24*z+67.)/29.) - .35*fall((z-630.)/38.)
    plants = np.zeros_like(u)
    for stem, tilt, tall, branch in ((66,-.053,865,1),(82,.012,917,-1),(119,-.028,884,1),
                                    (147,.093,896,1),(167,-.036,930,-1),(201,.015,889,1),
                                    (229,.115,851,-1),(275,-.073,927,1)):
        lane = stem+(z-686.)*tilt
        plants += .51*fall((u-lane)/3.)*smooth(tall,tall-19.,z)
        for j in range(3):
            leaf = tall-37.*j
            a = (u-lane)*branch*((-1.)**j)
            plants += .33*fall((a-14.)/21.)*fall((z-leaf-a*.42)/9.)
            plants += .34*fall((a-21.)/17.)*fall((z-leaf+7.+a*.22)/5.)
    green *= 1.-np.minimum(.75, plants)
    rgb = tint(green, (118.,155.,11.))
    # Reflected luminous rail behind the front pane.
    rgb += tint(fall((z-947.)/3.2)*strip(u,17.,332.,8.),(60.,73.,22.))
    rgb += tint(fall((u-.112*z+33.)/10.),(46.,50.,32.))
    rgb += tint(fall((u-319.)/3.9),(59.,67.,42.))
    q = delta(u,68.8)
    rgb = mix(rgb,(11.,15.,7.),strip(q,-3.9,3.8,1.8))
    rgb += tint(fall((q-4.1)/1.9),(39.,46.,26.))
    for h in (625.,702.65,974.1):
        rgb = mix(rgb,(19.,19.,14.),strip(z,h-3.1,h+3.1,1.1))
        rgb += tint(fall((z-h-3.7)/1.4),(111.,114.,98.))
    return rgb


def tower(s, z, endcap=False):
    # Short angled wings have inset side windows at two distinct heights.
    w = 130. if endcap else 344.
    shade = .27 + .48*strip(s-.56*(z-704.),-78.,89.,9.)
    shade += .19*strip(s-.56*(z-704.),169.,230.,9.)
    rgb = tint(shade,(154.,147.,139.)) + color((8.,10.,15.))
    light = strip(z,623.,976.,1.4)
    if endcap:
        light = strip(z,624.,705.,1.5)
        light += strip(z,801.,926.,1.8)*strip(s,19.,113.,2.)
    green = bamboo(s,z)
    rgb = mix(rgb,green,light)
    rim = np.minimum(s,w-s)
    rgb = mix(rgb,(158.,158.,148.),strip(rim,-.1,3.2,1.5))
    rgb += tint(fall((rim-10.)/6.)*smooth(608.,639.,z),(30.,29.,26.))
    rgb += tint(fall((z-609.)/3.4),(72.,78.,56.))
    return rgb


def portal(s,z):
    """The paired white fins in the lateral gallery and their broad sun shaft."""
    a = s-3456.
    warmth = strip(a+.41*(z-752.),-36.,34.,7.)*strip(z,580.,891.,9.)
    base = tint(warmth,(95.,83.,66.)) + color((34.,35.,38.))
    edge = abs(a)-128.
    base = mix(base,(113.,116.,111.),strip(edge,-16.,16.,2.))
    base += tint(fall((edge+12.)/3.6),(93.,91.,89.))
    base += tint(fall((edge-10.)/3.1),(26.,27.,24.))
    base += tint(fall((z-847.)/3.9)*strip(a,-108.,108.,4.),(50.,52.,44.))
    base *= 1.-.33*strip(z,852.,906.,2.)[...,None]*strip(a,-106.,106.,2.)[...,None]
    return base


def gallery(s,z):
    lane = .28+.27*fall((s-3310.)/118.)+.25*fall((s-3895.)/141.)
    rgb = tint(lane,(120.,119.,112.))
    sun = strip(s-.45*(z-762.),3050.,3158.,14.)
    sun += strip(s-.45*(z-762.),3720.,3762.,10.)
    rgb += tint(sun,(70.,68.,61.))
    panel = mix((44.,57.,7.),(98.,128.,7.),fall((z-879.)/48.))
    panel += tint(fall((z-893.)/2.5),(129.,121.,18.))
    rgb = mix(rgb,panel,strip(z,768.,896.,2.2))
    rgb = mix(rgb,(59.,78.,3.),strip(z,604.,672.,2.5))
    rgb += tint(fall((z-759.)/3.)+fall((z-744.)/3.),(47.,48.,40.))
    return rgb


def top(s,z):
    light = strip(s+.27*z,3550.,3651.,18.)
    rgb = tint(.54+.5*light,(106.,105.,102.))
    lime = mix((50.,68.,3.),(130.,148.,14.),light)
    rgb = mix(rgb,lime,strip(z,1024.,1152.,2.))
    rgb += tint(fall((z-970.)/4.)+fall((z-1157.)/3.5),(103.,101.,94.))
    return rgb


def skylight(x,y):
    a,b = abs(x-3424.),abs(y-1280.)
    octagon = np.maximum(np.maximum(a,b)-360.,(a+b-510.)*.7071)
    opal = mix((113.,156.,178.),(171.,189.,209.),fall((x-y-2210.)/232.))
    brace = np.maximum(np.maximum(fall(a/6.4),fall(b/6.4)),fall((a-b)/9.))
    opal *= 1.-.41*brace[...,None]
    roof = mix((53.,54.,54.),opal,smooth(1.,-5.,octagon))
    roof += tint(fall((octagon-15.)/11.),(117.,111.,105.))
    return roof


def cast(x,y,z):
    """Intersect a simplified room envelope, bevels and suspended luminaires."""
    x0,y0,z0=ORIGIN
    depth = np.full(x.shape,1e6,'f')
    rgb = np.broadcast_to(color((12.,14.,14.)),(*x.shape,3)).copy()

    def facade(a,b,zmin,zmax,paint):
        # Solve the 2-D intersection in the horizontal plane. Use height for
        # bounds, and the distance along the segment for the elevation shader.
        dx,dy=b[0]-a[0],b[1]-a[1]
        det=x*dy-y*dx
        det=np.where(abs(det)<1e-5,1e-5,det)
        t=((a[0]-x0)*dy-(a[1]-y0)*dx)/det
        s=(y*(a[0]-x0)-x*(a[1]-y0))/det
        zz=z0+z*t
        q=(t>0.) & (t<depth) & (s>=0.) & (s<=1.) & (zz>=zmin) & (zz<=zmax)
        if not q.any():
            return
        depth[q] = t[q]
        rgb[q] = paint((s[q]*np.hypot(dx,dy)).astype('f'),zz[q])

    # Full height of the camera-facing bamboo panes, then both mitred returns.
    facade((3828,1108),(3828,1452),576,1216,tower)
    for a,d in ((1108,-1),(1452,1)):
        facade((3828,a),(3920,a+92*d),576,1216,lambda u,h:tower(u,h,True))
        facade((3920,a+92*d),(4040,a+92*d),576,1216,lambda u,h:top(u+3110.,h))
    for a,b in ((640,256),(1920,2304)):
        facade((3308,a),(3604,a),576,960,lambda u,h:portal(u+3308.,h))
        facade((2944,a),(4040,a),960,1216,lambda u,h:top(u+2944.,h))
        facade((2688,b),(4224,b),468,960,lambda u,h:gallery(u+2688.,h))
    for a,b in ((2904,2688),(4040,4224)):
        facade((a,640),(a,1920),960,1216,lambda u,h:top(u+2590.,h))
        facade((b,256),(b,2304),468,960,lambda u,h:gallery(u+2420.,h))
    for a,b in ((1088,1152),(1472,1408)):
        facade((2944,a),(3008,b),536,1216,
               lambda u,h:mix((49.,66.,3.),(121.,145.,4.),strip(u-.37*(h-627.),20.,44.,5.)))
    facade((3008,1152),(3008,1408),576,1216,lambda u,h:portal(u+3328.,h))

    # Distinct point and line glints are intentionally sparse in this polish.
    t=(1216.-z0)/np.maximum(z,1e-5)
    a,b=x0+x*t,y0+y*t
    q=(z>0)&(t<depth)
    if q.any():
        rgb[q]=skylight(a[q],b[q])
        depth[q]=t[q]
    for name,p,axis,span in LIGHTS:
        if name=='cove':
            continue
        # All six drop lights and gallery pendants run parallel to Y.
        slope = axis[2]/axis[1]
        t=(p[2]-z0+(y0-p[1])*slope)/np.maximum(z-y*slope,1.e-5)
        a = abs(x0+t*x-p[0])
        b = abs(y0+t*y-p[1])-span*.5
        q=(a<46.)&(b<42.)&(t<depth+12.)
        if q.any():
            band = strip(a[q],-50.,7.3,1.6)*smooth(2.,-2.,b[q])
            halo = fall(a[q]/23.)*fall(np.maximum(b[q],0.)/17.)
            rgb[q] += tint(band,(165.,157.,137.))+tint(halo,(37.,34.,24.))

    # Fade out the floor grazing angle instead of leaving a pale horizon.
    elev=z/np.sqrt(x*x+y*y+z*z)
    rgb *= smooth(-.05,.16,elev)[...,None]
    # Protect the white paint and put the peak glints under code value 227.
    rgb=np.maximum(rgb-12.,0.)*.94
    return np.minimum(rgb,153.) + 74.*np.tanh(np.maximum(rgb-153.,0.)/74.)


def cube(n=512, mirror=False):
    # Overscan by 32 texels to keep the rough reflection continuous at seams.
    border = n//16
    p = (np.arange(-border,n+border,dtype='f')+.5)*2./n-1.
    u,v=np.meshgrid(p,p)
    h=np.ones_like(u)
    r2=u*u+v*v
    w=np.sqrt(np.maximum(0.,1.-r2))
    directions=[(h,-v,-u),(-h,-v,u),(u,h,v),(u,-h,-v),(u,-v,h),(-u,-v,-h),
                (2*u*w,2*v*w,1.-2*r2)]
    faces=[]
    for x,y,z in directions:
        if mirror:
            x,y=-x,-y
        rgb=cast(x,y,z)
        sharp=gaussian_filter(rgb,(n*.0018,n*.0018,0.))
        soft=gaussian_filter(rgb,(n*.0115,n*.0115,0.))
        rgb=(.63*sharp+.37*soft)[border:-border,border:-border,:]
        faces.append(Image.fromarray(np.uint8(np.clip(np.rint(rgb),0,255))))
    return faces


def vtf(faces):
    """Return one Source 7.2 RGB888 cubemap, including the legacy sphere."""
    n=faces[0].width
    levels=[]
    avg=np.mean((np.array(faces[:6],'f')/255.)**2.2,axis=(0,1,2))
    while True:
        levels.append(b''.join(im.tobytes() for im in faces))
        if faces[0].width==1:
            break
        s=faces[0].width//2
        faces=[im.resize((s,s),Image.Resampling.BOX) for im in faces]
    header=bytearray(80)
    struct.pack_into('<4sIIIHHIHH',header,0,b'VTF\0',7,2,80,n,n,0x400c,1,0)
    struct.pack_into('<3f',header,32,*avg)
    struct.pack_into('<fIBIBBH',header,48,1.,2,len(levels),13,0,0,1)
    return bytes(header)+b''.join(reversed(levels))


if __name__=='__main__':
    for suffix, mirror in (('', False), ('_b', True)):
        dest=ROOT/'tf/materials'/(KEY+suffix+'.vtf')
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(vtf(cube(mirror=mirror)))
        print(dest, dest.stat().st_size)
