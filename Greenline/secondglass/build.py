"""Recessed second-yard dayrooms, Process F12.

Run kit/python-portable/python.exe -B secondglass/build.py from Greenline.
Only private StudioMDL files, textures and placement manifests are written.
All dimensions use a local axis into the recess with the origin on its sill.
"""
import os
import sys
from pathlib import Path
import shutil
import subprocess
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
sys.path.insert(0,str(Path(__file__).parent.resolve()))
from survey import HERE,ROOT,TEMP,ROOMS,cuts
from props import prop_leaves
from room import TF
from validation.assets import check_mdl,check_vtf
from occlusion.fittings import model,place

# Delay imports of the model and texture writers until the private workspace
# has been established. Both evaluate their target directory at import time.
TEMP.mkdir(parents=True,exist_ok=True)
os.chdir(TEMP)
from mesh import Mesh,SRC
from textiles import uv,sm,gauss,mix,fbm,sat,write_model_texture,MATROOT
from passglass.build import panel,solid,rim,planting,CASE_STEMS
assert MATROOT==TEMP/'tf/materials' and SRC==TEMP/'stems'

class Insert(Mesh):
    def __init__(self,r,glass=False):
        super().__init__('yg_'+r.name+('_pane' if glass else ''))
        self.r=r
        self.cast=[]
    def grid(self,mat,points,tex,**kw):
        if mat=='pg_satin':
            mat='yg_alloy'
        pos=np.asarray(points)+[-self.r.w*.5,4.,-self.r.h*.5]
        super().grid(mat,pos,tex,**kw)

def materials():
    x,y=uv(256,64)
    paint=x[...,None]*np.ones(3)*255+(y[...,None]-.5)*[30.,6.,-52.]
    write_model_texture('yg_alloy',paint,clamp=True,plus={'$color2':'[1.14 1.14 1.14]'})
    for label,alpha in (('yg_crystal',26.),('yg_seaglass',65.)):
        u,v=uv(256,256)
        edge=np.minimum.reduce([u,1.-u,v,1.-v])
        seal=gauss(edge/.052)
        glint=gauss((edge-.016)/.009)
        tint=mix((174.,226.,142.),(62.,157.,157.),sat(.32+.54*(1.-v)+.42*seal))
        # A low contrast sky gradient. Structural reflections come from the
        # same environment map as the other transparent rooms in Process.
        tint=mix(tint,(191.,229.,250.),gauss(v/.27)*.73)
        tint=mix(tint,(244.,253.,225.),.63*glint)
        a=alpha+14.*(1.-v)+49.*seal+46.*glint
        write_model_texture(label,np.dstack((tint,a)),clamp=True,plus={
            '$translucent':1,'$envmap':'greenline/gl_atrium','$envmaptint':'[.094 .115 .099]'})
    u,v=uv(256,64)
    edge=np.minimum(np.minimum(u,1.-u)*4.,np.minimum(v,1.-v))
    diffuser=mix((231.,226.,188.),(255.,255.,244.),sm(.0,.21,edge))
    write_model_texture('yg_opal',diffuser,clamp=True,plus={'$color2':'[1.82 1.78 1.61]'})
    grain=fbm(u,v,8,44,3,p=.61,seed=316)
    wood=mix((153.,113.,66.),(230.,189.,126.),sat(.65+.13*grain))
    wood*=(1.-.19*gauss((v-.97)/.08))[...,None]
    write_model_texture('yg_ash',wood,clamp=True,plus={'$color2':'[1.18 1.16 1.14]'})
    u,v=uv(256,128)
    gravel=fbm(u,v,46,22,3,p=.67,seed=29)
    bed=mix((45.,52.,39.),(148.,158.,105.),sat(.52+.28*gravel))
    bed*=(1.-.42*gauss((u-.5)/.27)*gauss((v-.5)/.29))[...,None]
    write_model_texture('yg_soil',bed,clamp=True)

def glazing(m,pane):
    r=m.r
    wide=r.name=='trio'
    finish='yg_crystal' if wide else 'yg_seaglass'
    border=3.45 if wide else 2.67
    for a,b,n in r.slots:
        class At:
            def grid(self,mat,p,tex):
                m.grid(mat,np.asarray(p)+[a,0.,0.],tex)
        rim(At(),b-a,r.h,(border,)*4)
        # A stepped rear gasket closes the edge to a grazing view. The clear
        # surface lies slightly behind the frame, with no second pane behind it.
        for side in (a,b-border):
            solid(m,(side,2.77,.12),(side+border,5.6,r.h-.12),132,.29)
        for z in (.1,r.h-border):
            solid(m,(a+border,2.78,z),(b-border,5.55,z+border-.1),138,.29)
        xx=np.linspace(a+border,b-border,n+1)
        for left,right in zip(xx,xx[1:]):
            panel(pane,finish,[[(x,2.42,z) for x in (left,right)]
                              for z in (border-.07,r.h-border+.07)])
        for x in xx[1:-1]:
            solid(m,(x-1.6,.41,border-.15),(x+1.6,6.1,r.h-border+.15),126,.31)
            solid(m,(x-1.27,-.23,border-.07),(x+1.27,.46,r.h-border+.07),225,.32)
    for (_,a,_),(b,_,_) in zip(r.slots,r.slots[1:]):
        # Solid backing to the retained concrete divider. End faces of the
        # original jambs are at 4u on the gallery and 6u on the main room.
        solid(m,(a-.06,3.8,.14),(b+.06,11.8,r.h-.14),186,.34)

# Between side planters there is a continuous oiled ash seat on a recessed
# ceramic plinth. The center bay stays open all the way to the back wall.
# The day room keeps its original three-stem clump independently of
# the maple that replaced the old bamboo planting in the lobby court.
DAYROOM_CLUMP=(
    (((18.,28.,-4.1,73.,.92,5),(24.,33.,2.7,85.,1.14,6),
      (31.5,26.,2.8,51.,.74,4)),
     ((0,3,-4.,-4.,3.,5),(0,4,9.,-3.,3.,6),(0,5,-4.,1.,5.,5),
      (1,3,7.,-4.,2.,5),(1,4,13.,1.,4.,5),(1,5,-6.,-3.,-4.,4),
      (1,6,6.,2.,3.,5),(2,3,6.,1.,-2.,5),(2,4,5.,-4.,4.,4)))
)
POTS=((34.,47.,58.,39.,17.,1.07),(317.,41.,58.,39.,16.,1.03))
# Integrated bench near the gorge and a ceramic upstand behind the western
# clerestory. Keep enough room between the returns to read the depth.
LEDGES={'bench':(22.,202.,52.,14.),'west':(10.,310.,58.,19.)}

def ledge(m):
    a,b,y,z=LEDGES[m.r.name]
    d=m.r.depth-.08
    solid(m,(a+3.,y+2.,.04),(b-3.,d,2.7),102,.38)
    solid(m,(a,y,2.62),(b,d-.1,z-.97),194,.51)
    solid(m,(a-.36,y-.54,z-1.05),(b+.36,d-.21,z),216,.55)
    if m.r.name=='bench':
        panel(m,'yg_ash',[[(x,q,z+.04) for x in (a,b)] for q in (y-.54,d-.21)])
        panel(m,'yg_ash',[[(x,y-.58,p) for x in (a,b)] for p in (z-1.05,z)])
    else:
        # A slim reveal continues up the wall at each end of the sill.
        for x in (a,b-6.):
            solid(m,(x,d-8.,z-.05),(x+6.,d-.13,m.r.h-.1),213,.41)

def furniture(m):
    for idx,(cx,cy,w,d,rise,scale) in enumerate(POTS):
        a,b=cx-w*.5,cx+w*.5
        l,q=cy-d*.5,cy+d*.5
        solid(m,(a+2.,l+2.,.02),(b-2.,q-2.,2.92),112,.38)
        solid(m,(a,l,2.84),(b,q,rise-.68),214,.55)
        solid(m,(a-.26,l-.26,rise-.78),(b+.26,q+.26,rise),236,.55)
        panel(m,'yg_soil',[[(x,y,rise+.07) for x in (a+1.4,b-1.4)] for y in (l+1.4,q-1.4)])
        group=DAYROOM_CLUMP if idx==0 else (CASE_STEMS,None)
        center=np.mean([p[:2] for p in group[0]],axis=0)
        def place_plant(p):
            return (np.asarray(p)-[*center,16.])*scale+[cx,cy,rise-.31]
        class Group:
            def grid(self,mat,p,tex):
                v=place_plant(p)
                assert v[...,0].min()>0. and v[...,0].max()<m.r.w and v[...,2].max()<m.r.h-7.
                m.grid(mat,v,tex)
        polys=[]
        planting(Group(),polys,(6918,599)[idx],*group)
        m.cast.extend(place_plant(p) for p in polys)
    solid(m,(84.,64.,.03),(268.,83.,3.2),104,.27)
    solid(m,(78.,60.,3.1),(274.,87.,16.8),203,.49)
    solid(m,(77.,58.,16.6),(275.,89.,18.7),150,.94)
    panel(m,'yg_ash',[[(x,y,18.75) for x in (77.,275.)] for y in (58.,89.)])
    panel(m,'yg_ash',[[(x,57.94,z) for x in (77.,275.)] for z in (16.6,18.75)])
    # The wall lining is inset .09 units at both ends. Tuck each rib and
    # its veneer .05 units into it so an upward view never sees an end cap.
    bottom,top=.04,m.r.h-.04
    for i in range(7):
        x=102.+7.*i
        solid(m,(x,119.,bottom),(x+5.,123.98,top),86,.92)
        panel(m,'yg_ash',[[(x+p,118.94,z) for z in (bottom,top)] for p in (0.,5.)],
              us=(.03,.96),vs=(.13*i+.086,.13*i+.004))

def lights(m):
    r=m.r
    # Each opening is one plain luminous diffuser surrounded by a narrow
    # splayed return. The rear and side walls receive the light gradient.
    for a,b in r.wells:
        x0,x1,y0,y1=a,b,r.depth*.32,r.depth*.56
        lower=r.h-(4.8 if r.name=='trio' else 3.1)
        solid(m,(x0-1.35,y0-1.35,lower),(x1+1.35,y1+1.35,r.h-.03),189,.52)
        solid(m,(x0-.61,y0-.61,lower-.31),(x1+.61,y1+.61,lower+.09),238,.54)
        panel(m,'yg_opal',[[(x,y,lower-.39) for x in (x0,x1)] for y in (y0,y1)])

def foliage(m,face,w,h):
    image=Image.new('L',(2*w,2*h))
    draw=ImageDraw.Draw(image)
    for poly in m.cast:
        x,y,z=poly.T
        if face=='back':
            dx=x+.41*(m.r.depth-y)
            v=1.-(z-.45*(m.r.depth-y))/m.r.h
        else:
            dx=x+.69*z
            v=1.-(y+1.21*z)/m.r.depth
        draw.polygon(list(zip(dx*w*2/m.r.w,v*h*2)),fill=255)
    def soft(radius):
        img=image.filter(ImageFilter.GaussianBlur(radius*2))
        return np.asarray(img.resize((w,h),Image.Resampling.BOX),float)/255.
    return .24*soft(2.3)+.12*soft(6.)

def joint(x,pitch):
    d=(x+pitch/2.)%pitch-pitch/2.
    return 1.-.135*gauss(d/.54)+.047*gauss((d-.93)/.52)

def surface(m,face):
    r=m.r
    main=r.name=='trio'
    side=face in ('left','right')
    flat=face in ('floor','soffit')
    w,h=(256,256) if side else ((1024,256) if main else (512,128))
    u,v=uv(w,h)
    if side:
        x=.045 if face=='left' else r.w-.045
        y,z=u*r.depth,(1.-v)*r.h
        pts=[[(x,b,c) for b in (0.,r.depth)] for c in (0.,r.h)]
    elif flat:
        x,y=u*r.w,(1.-v)*r.depth
        z=.09 if face=='floor' else r.h-.09
        pts=[[(a,b,z) for a in (0.,r.w)] for b in (0.,r.depth)]
    else:
        x,z=u*r.w,(1.-v)*r.h
        y=r.depth
        pts=[[(a,y,c) for a in (0.,r.w)] for c in (0.,r.h)]
    width=r.depth if side else r.w
    height=r.depth if flat else r.h
    au=np.minimum(u,1.-u)*width
    av=np.minimum(v,1.-v)*height
    ao=1.-.22*gauss(au/8.)-.19*gauss(av/7.)-.065*gauss(av/23.)
    if face=='soffit':
        # Cut pale, softly-lit recesses into a cool ceiling plane.
        base=mix((114.,142.,148.),(188.,206.,190.),gauss((u-.5)/.57)*gauss((v-.43)/.57))
        for a,b in r.wells:
            halo=gauss(np.maximum(abs(x-(a+b)*.5)-(b-a)*.49,0.)/16.)*gauss((v-.56)/.24)
            base=mix(base,(250.,251.,224.),halo)
    elif face=='floor':
        light=sm(4.,38.,y-.32*x+44.)*sm(r.depth+7.,r.depth-15.,y)
        base=mix((133.,152.,151.),(242.,231.,194.),light)
        if main:
            for cx,cy,width,depth in [p[:4] for p in POTS]+[(176.,73.,197.,31.)]:
                edge=np.hypot(np.maximum(abs(x-cx)-width*.5,0.),np.maximum(abs(y-cy)-depth*.5,0.))
                ao*=1.-.4*gauss(edge/4.5)-.12*gauss(edge/13.)
        elif r.name in LEDGES:
            left,right,line,_=LEDGES[r.name]
            edge=np.hypot(np.maximum(np.maximum(left-x,x-right),0.),np.maximum(line-y,0.))
            ao*=1.-.49*gauss(edge/4.6)
    else:
        # A continuous wash crosses the back wall at an angle and turns
        # onto the side reveals. Project the piers using the same light.
        a=x-y*.31+z*.51
        light=.14+.86*sm(-33.,4.,a)
        for (_,l,_),(b,_,_) in zip(r.slots,r.slots[1:]):
            light*=1.-.72*sm(l-4.,l+5.,a)*sm(b+4.,b-5.,a)
        light*=.77+.23*sm(0.,r.h*.52,z)
        if side:
            light*=.42 if face=='left' else .71
        if r.name=='bench':
            light*=.56
        base=mix((132.,155.,159.),(252.,240.,204.),light)
        lime=mix((93.,133.,28.),(190.,222.,34.),light)
        low,high={'trio':(.59,.87),'west':(.4,.96),'gallery':(.57,.84),
                  'upper':(.57,.84),'bench':(.1,.81)}[r.name]
        stripe=sm(low-.01,low,z/r.h)*sm(high+.01,high,z/r.h)
        base=mix(base,lime,stripe)
        for l,b in r.wells:
            wash=gauss((x-(l+b)*.5)/((b-l)*(.57+.6*v)))*gauss((v-.12)/.58)
            base+=wash[...,None]*[28.,25.,16.]
    if main and not side:
        # Keep the contact shade continuous behind the slats, with a
        # small soft return onto the ceiling and the floor.
        ribs=sm(100.,102.,x)*sm(151.,149.,x)
        ao*=1.-ribs*(.19*gauss((r.depth-y)/6.) if flat else .56)
    if main and face in ('floor','back'):
        ao*=1.-foliage(m,face,w,h)
    # The cladding grid turns the corners without offsetting the lime line.
    ao*=joint(y if side else x,88. if main else 80.)
    ao*=joint(y if flat else z,64.)
    ao*=1.+.009*fbm(u,v,24,12,3,seed=734)
    tag='yg_'+r.name+'_'+face
    write_model_texture(tag,base*ao[...,None],clamp=True,plus={
        '$color2':'[1.31 1.29 1.18]' if main else '[1.16 1.18 1.09]'})
    panel(m,tag,pts)

def compile_one(m):
    m.finish()
    cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(m.name+'.qc'))]
    result=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                          creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    msg=(result.stdout+result.stderr).decode('utf-8','replace')
    (SRC/(m.name+'.txt')).write_text(msg)
    if result.returncode or 'ERROR:' in msg:
        raise RuntimeError(msg[-1250:])
    def lookup(key):
        for path in (TEMP/'tf'/key,ROOT/'garden/tf'/key):
            if path.is_file():
                return path
        raise FileNotFoundError(key)
    name='models/greenline/'+m.name+'.mdl'
    check_mdl(name,lambda key:lookup(key).read_bytes(),lambda key:lookup(key).is_file())
    verts=model(lookup(name))
    assert len(verts)==len(m.tri) and np.isfinite(verts).all()
    return place(verts,m.r.origin,[0,m.r.yaw,0])

def build():
    (TEMP/'tf').mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    stock=cuts()
    materials()
    props=[]
    casts=[]
    for r in ROOMS:
        body,pane=Insert(r),Insert(r,True)
        glazing(body,pane)
        if r.name=='trio':
            furniture(body)
        elif r.name in LEDGES:
            ledge(body)
        lights(body)
        for face in ('left','right','back','soffit','floor'):
            surface(body,face)
        opaque,clear=compile_one(body),compile_one(pane)
        casts.extend([opaque,opaque*[-1.,-1.,1.]])
        verts=np.concatenate([opaque,clear]).reshape(-1,3)
        lo,hi=np.sort(r.project([[0.,-.45,0.],[r.w,r.depth,r.h]]),axis=0)
        assert np.all(verts>=lo-.006) and np.all(verts<=hi+.006),r.name
        # Share leaf bounds across glass and interior. They must come into
        # view together, from the ground and from above on either team.
        x0=np.floor(np.minimum(verts.min(0),r.origin)-.5)
        x1=np.ceil(np.maximum(verts.max(0),r.origin)+.5)
        refs=[]
        for sign in (-1,1):
            a,b=np.sort(np.array([x0,x1])*[sign,sign,1.],axis=0)
            leaves=prop_leaves(stock,a,b)
            assert leaves
            refs.append(len(leaves))
        print(r.name,len(opaque),len(clear),'triangles. PVS leaves',refs,flush=True)
        for piece in (body,pane):
            props.append([piece.name,r.origin.tolist(),[0,r.yaw,0],
                         (x0-r.origin).tolist(),(x1-r.origin).tolist()])
    for file in (TEMP/'tf').rglob('yg_*'):
        if file.stem=='yg_frost':continue  # Obsolete in older staging directories.
        if file.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):continue
        if file.suffix=='.vtf':check_vtf(file.read_bytes(),file.name)
        target=HERE/file.relative_to(TEMP)
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(file,target)
    (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n')
    np.save(HERE/'casters.npy',np.concatenate(casts).astype('<f4'))

if __name__=='__main__':
    build()
