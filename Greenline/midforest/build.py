"""Broadleaf trees for the fenced limestone gardens around Process mid."""
from pathlib import Path
import math,sys,os,shutil,random,json,struct
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw
import numpy as np
from scipy import ndimage as ndi

HERE=Path(__file__).resolve().parent
os.chdir(HERE)
sys.path[:0]=[str(HERE.parent/'kit')]
from mesh import Mesh,BASE,compile_one,U,unit,horiz
from textiles import write_model_texture,uv,fbm,mix
from props import prop_leaves,VMap

SUN=unit(np.array([-.45,.62,1.]))
# Tree foot, crown height above foot, broad spread, seed. The two sectors
# are independently lit. Stems terminate inside the planted ridge or turf.
GROUPS=[
    ((1316,-1235,868),431,183,35),
    ((1162,-1466,824),365,166,44),
    ((1367,-1550,1036),332,188,77),
    ((952,-1890,1007),302,181,54),
    ((703,-1890,950),285,119,38),
    ((552,-1893,805),332,113,41),
    ((887,-1414,545),312,147,37),
    ((599,-1640,538),257,112,59),
    ((1084,-1195,554),153,97,96),
    ((1023,-1280,569),116,92,139),
    ((694,-1477,534),88,71,150),
]
STOCK=(*range(1239,1245),1248,1249,1251,1252,1253,1254)

def palette():
    """Anisotropic almond leaves growing along short curved twigs.
    Every swatch gets a different branching pattern and a separate highlight.
    """
    span=384
    tex=Image.new('RGBA',(span*4,span*4))
    rng=random.Random(44)
    r=rng.uniform
    def rgb(t):
        t=np.clip(t,0.,1.)
        ramp=np.array([[25,63,52],[37,93,55],[69,123,45],[117,153,39],[168,192,42],[216,227,75]])
        ix=min(4,int(5*t))
        return tuple(np.rint(ramp[ix]+(5*t-ix)*(ramp[ix+1]-ramp[ix])).astype(int))+(255,)
    for layer in range(4):
        for kind in range(4):
            art=Image.new('RGBA',(span,span))
            dr=ImageDraw.Draw(art)
            center=np.array([.5,.57])
            base=[.18,.36,.56,.77][layer]
            tips=[]
            for j in range(48):
                a=j*2.39996+r(-.32,.32)
                v=np.array([math.cos(a),math.sin(a)])
                d=.395*math.sqrt((j+.5)/48.)*r(.88,1.07)
                tip=center+v*[.94,.83]*d-[0,.045]
                mid=.52*center+.48*tip+[r(-.033,.033),r(-.033,.033)]
                dr.line([tuple(center*span),tuple(mid*span),tuple(tip*span)],fill=rgb(base*.39),width=3)
                tips.append((tip,a))
            rng.shuffle(tips)
            for tip,a in tips:
                tint=base+(.46-tip[1])*.34+r(-.13,.14)
                for k in range(24):
                    angle=a+r(-1.85,1.85)
                    v=np.array([math.cos(angle),math.sin(angle)])
                    n=np.array([-v[1],v[0]])
                    p=tip+v*r(-.077,.042)+n*r(-.044,.044)
                    length=r(.029,.073)
                    if min(*p,* (1-p)) < length+.012:continue
                    p*=span;v*=span*length;n*=span*length*r(.15,.36)
                    tip2=p+v
                    v1=tuple(p+v*.45+n);v2=tuple(p+v*.53-n)
                    grade=tint+r(-.105,.106)
                    dr.polygon([tuple(p),v1,tuple(tip2),v2],fill=rgb(grade))
                    if k%3==0:dr.polygon([tuple(p),v1,tuple(tip2)],fill=rgb(grade+.075))
            arr=np.array(art)
            alpha=arr[:,:,3]
            # Extend edge colours underneath transparent texels to avoid the
            # dark fringe from Source's filtered alpha tests at a distance.
            nearest=ndi.distance_transform_edt(alpha==0,return_distances=False,return_indices=True)
            arr[:,:,:3]=arr[nearest[0],nearest[1],:3]
            tex.paste(Image.fromarray(arr),(kind*span,layer*span))
    data=tex.resize((1024,1024),Image.Resampling.LANCZOS)
    px=np.array(data);a=px[:,:,3]
    ni=ndi.distance_transform_edt(a==0,return_distances=False,return_indices=True)
    px[:,:,:3]=px[ni[0],ni[1],:3]
    write_model_texture('mf_crown',px,alpha=True,plus={'$alphatestreference':.32,'$color2':'[1.15 1.15 1.09]'},clamp=True)
    x,y=uv(256,256)
    grain=fbm(x,y,27,3,seed=409)*.088+fbm(x,y,54,4,seed=308)*.05
    write_model_texture('mf_wood',mix([62,56,51],[144,135,116],np.clip(.46+grain-.28*np.cos(x*6.28),0.,1.)))

def tree(idx,side):
    location,H,R,seed=GROUPS[idx]
    pos=np.array(location)*[side,side,1]
    if side<0:pos[1]+=33
    m=Mesh('mf_%02d%s'%(idx,('a' if side>0 else 'b')),seed)
    r=m.r.uniform
    def vec(a):return horiz(a)*side
    def bark(chain,rads,n):
        m.tube('mf_wood',chain,rads,n=n,s=.041)
    def plume(center,diam,exposure):
        # Elliptical leaf masses made of overlapping bent sprays. Mirrored
        # and tilted rows give the crown volume when viewed from above.
        for j in range(20):
            a=2.39996*j+r(-.28,.28)
            u=r(-.91,.96)
            unitxy=math.sqrt(1.-u*u)*vec(a)
            normal=unit(unitxy+U*u)
            at=center+(unitxy+U*(u*.63))*diam*r(.17,.39)
            illumination=exposure+np.dot(normal,SUN)*.28+r(-.14,.11)
            tone=int(np.clip(np.floor(illumination*4),0,3))
            pat=m.r.randrange(4)
            xvec=vec(a+math.pi*.5)
            vvec=unit(U*r(.57,1.3)+vec(a)*r(-.9,.85))
            w=diam*r(.32,.54)
            h=w*r(.58,.93)
            if j%6==0:vvec=unit(vec(a)+U*.19)
            rows=[];uvs=[]
            for t in (0.,1.):
                row=[];uv=[]
                for b in (0.,.5,1.):
                    p=at+xvec*(2*b-1)*w+(1.-2*t)*vvec*h
                    if b==.5:p+=normal*.16*w
                    row.append(p)
                    uv.append(((pat+.01+b*.98)*.25,(tone+.01+t*.98)*.25))
                rows.append(row);uvs.append(uv)
            m.grid('mf_crown',rows,uvs)
    if idx<6 and idx!=4:
        # A low skirt of dark waxy leaves roots each tree into the rock.
        height=[39,106,95,64,28,47][idx]
        if side<0:height+=[24,43,8,18,3,95][idx]
        for j in range(13):
            a=j*2.39996; rad=r(.05,.46)*R
            c=vec(a)*rad+U*(height+r(-26.,11.))
            plume(c,r(43.,95.),r(.12,.49))
    origin=np.zeros(3)
    d=vec(r(0.,6.28))
    width=H*r(.021,.031)
    trunk=[origin-U*H*.113,origin+d*H*.013+U*H*.08,origin+d*H*.036+U*H*.245,
           origin+d*H*.028+U*H*.364,origin-d*H*.004+U*H*.53,
           origin-d*H*.038+U*H*.72,origin+U*H*.86]
    bark(trunk,np.array([2.15,1.18,1.,.82,.57,.33,.13])*width,9)
    for i in range(6):
        a=i*math.pi/3+r(-.24,.24)
        bark([trunk[1],vec(a)*.053*H,vec(a)*.11*H-U*.052*H],width*np.array([.67,.43,.12]),5)
    def sprig(j):
        a=2.39996*j+r(-.41,.2)
        b=j/10.
        p=trunk[2+int(3.2*b)]
        shift=vec(a)
        end=shift*(.82-.55*b)*R*r(.82,1.17)+U*H*(.545+b*.395+r(-.06,.026))
        elbow=.59*p+.41*end+vec(a+1.57)*R*r(-.096,.091)+U*r(-.042,.059)*H
        shoulder=elbow*.55+end*.45-U*.034*H
        bark([p,elbow,shoulder,end],width*(1-b*.53)*np.array([.68,.46,.32,.092]),6)
        for k in (-1,0,1):
            c=end if not k else end+vec(a+k*1.63)*r(.185,.347)*R-U*H*r(.003,.084)
            if k:bark([shoulder,.52*shoulder+.48*c+U*.037*H,c],width*np.array([.24,.11,.041]),4)
            exposure=.265+.33*b+.32*np.dot(shift,SUN)+r(-.08,.12)
            plume(c,R*r(.47,.725),exposure)
    for j in range(10):sprig(j)
    plume(trunk[-1]+U*.042*H,R*.725,.72)
    meta=m.finish()
    return [m.name,pos.tolist(),[0,-90,0],np.floor(np.minimum(meta['lo'],0)-.5).tolist(),np.ceil(np.maximum(meta['hi'],0)+.5).tolist()]

def main():
    BASE.mkdir(exist_ok=True)
    shutil.copyfile(HERE.parent/'kit/gameinfo.txt',BASE/'gameinfo.txt')
    palette()
    v=VMap()
    ids,names,sub,count,records=v.parse_props()
    for i in STOCK:
        assert 'tree_pine' in names[struct.unpack_from('<H',records,72*i+24)[0]] and not records[72*i+30]
    props=[];casters=[]
    for side in [1,-1]:
        for idx in range(len(GROUPS)):
            entry=tree(idx,side);name,p,ang,lo,hi=entry
            assert prop_leaves(v,np.array(lo)+p,np.array(hi)+p),entry
            props.append(entry)
            _,H,R,seed=GROUPS[idx]
            apex=np.array(p)+U*H*.97
            low=np.array(p)+U*H*.41
            pts=[np.array(p)+U*.719*H+horiz(i*math.pi/4.)*R*.75 for i in range(8)]
            for a,b in zip(pts,pts[1:]+pts[:1]):
                casters.extend([[apex,a,b],[low,a,b]])
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name in pool.map(compile_one,[it[0] for it in props]):print(name,'compiled',flush=True)
    np.save('casters.npy',np.array(casters,'f'))
    Path('unique.json').write_text(json.dumps(props,indent=2)+'\n')
    Path('replacements.json').write_text(json.dumps(dict.fromkeys(STOCK,'hide'),indent=2)+'\n')

if __name__=='__main__':main()
