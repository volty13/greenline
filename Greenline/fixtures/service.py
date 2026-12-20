"""Greenline utility pods. New, non-solid static skins fitted over local collision.
Run ../kit/python-portable/python.exe -B service.py from Greenline/fixtures.
"""
from pathlib import Path
import math, json, struct, sys
import numpy as np
BASE=Path(__file__).parent.resolve()
assert BASE == Path.cwd(), 'Run this script from Greenline/fixtures'
sys.path[:0]=[str(BASE.parent/'kit'),str(BASE.parent)]
from source_map import VMap
from props import PROP, prop_leaves
from textiles import MODEL,uv,vtf,write_vmt
from mesh import Mesh,vertex,compile_one
from validation.assets import world_box,check_vtf,check_mdl

FIN='fx_satin'
PORCELAIN='fx_porcelain'
WHITE=.10
PEARL=.30
METAL=.50
CITRUS=.70
CARBON=.90
X,Y,Z=np.eye(3)
def finish():
    u,v=uv(256,128)
    bright=np.stack([
        [1.01,1.,.98], [1.,1.012,.98], [.955,.985,1.],
        [.76,1.,.028], [.75,.855,.84]
    ],axis=0)
    rng=(u*255.)[...,None]*bright[np.minimum((v*5).astype('i'),4)]
    key=MODEL+FIN
    vtf(key,rng,clamp=True,mip=False)
    write_vmt(key,'UnlitGeneric',{'$basetexture':key,'$model':1,'$nocull':1,'$noshadow':1,
        '$color2':'[1.13 1.15 1.14]'})
    key=MODEL+PORCELAIN
    vtf(key,rng,clamp=True,mip=False)
    write_vmt(key,'UnlitGeneric',{'$basetexture':key,'$model':1,'$nocull':1,
        '$noshadow':1,'$color2':'[1.29 1.28 1.27]'})
def smd(v):
    return np.asarray(v)[...,[1,0,2]]*[1.,-1.,1.]
def paint(m,p,b,palette=WHITE,loop=False):
    p=np.asarray(p,dtype=float)
    c=np.empty((*p.shape[:2],2))
    c[...,0]=np.clip(b,3,253)/255
    c[...,1]=palette
    m.grid(FIN,smd(p),c,loop=loop)
def turn(q):
    ang=math.radians(90*q)
    return np.array([[math.cos(ang),-math.sin(ang),0],[math.sin(ang),math.cos(ang),0],[0,0,1]])
def casing(m,center,size,intensity=215,palette=WHITE,cut=.45,yaw=0):
    """Folded sheet enclosure with a small chamfer and anisotropic edge light."""
    x,y,z=np.array(size)*.5
    b=min(float(cut),.79*min(x,y,z))
    r=turn(yaw)
    origin=np.asarray(center) @ r.T
    def maplocal(coords):
        return np.asarray(coords) @ r.T+origin
    def frame(z,offset):
        ex=x-offset;ey=y-offset
        u=min(.18*min(x,y),2*b)-offset*.23
        u=max(u,.016)
        return [[ex,-ey+u,z],[ex,ey-u,z],[ex-u,ey,z],[-ex+u,ey,z],[-ex,ey-u,z],
                [-ex,-ey+u,z],[-ex+u,-ey,z],[ex-u,-ey,z],[ex,-ey+u,z]]
    vertices=[frame(a,d) for a,d in [(-z,b),(-z+b,0),(z-b,0),(z,b)]]
    for j in range(8):
        pts=maplocal(np.asarray(vertices)[:,j:j+2])
        t=j*math.pi/4+yaw*math.pi/2
        lum=1.+.065*math.sin(t+.62)+.047*math.cos(2*t+.45)
        if j%2==1:lum*=1.08
        shade=np.array([.64,.88,1.0,1.15])[:,None]*intensity*lum
        paint(m,pts,shade,palette)
    for pos,factor in [(0,.68),(-1,1.1)]:
        cap=np.array(vertices[pos])
        for a,b0,c,d in [(0,1,3,6),(1,2,3,None),(3,4,5,6),(6,7,0,None)]:
            if d is None:
                tri=[cap[a],cap[b0],cap[c]]
                if pos==0:tri=tri[::-1]
                raw=maplocal(tri)
                m.pos.extend(smd(raw))
                m.tri.append(FIN+'\n'+''.join(vertex(smd(pt),Z if pos else -Z,(min(253,intensity*factor)/255,palette)) for pt in raw))
            else:
                q=[[cap[a],cap[b0]],[cap[d],cap[c]]]
                if pos==0:q=q[::-1]
                paint(m,maplocal(q),intensity*factor,palette)
def revolve(m,center,profiles,n=28,offset=0.,proximity=None):
    """Sections are (palette, [(height, radius, value)]), oriented along positive Z."""
    theta=np.linspace(0,math.tau,n+1)+offset
    c=np.cos(theta);s=np.sin(theta)
    circle=np.stack((c,s,np.zeros_like(c)),axis=-1)
    # Large softened window reflections interrupted by a cool metal return.
    shine=.145*np.exp(-((c+.55)/.27)**2)+.087*np.exp(-((s+.84)/.19)**2)
    face=.91-.068*c+.062*s+.042*np.cos(theta*3-.7)+shine
    if proximity is not None:
        # Cells that sit side-by-side lose light at their tangent points.
        dx,dy=proximity
        face*=1.-.39*(np.maximum(-np.sign(dx)*c,0.)**6+np.maximum(-np.sign(dy)*s,0.)**6)
    for pigment,rows in profiles:
        z,r,value=np.array(rows).T
        points=np.array(center)[None,None,:]+z[:,None,None]*Z+r[:,None,None]*circle
        planar=np.abs(np.gradient(r))>np.abs(np.gradient(z))*1.5
        lit=value[:,None]*np.where(planar[:,None],1.+.024*shine,face)
        paint(m,points,lit,pigment,True)
def cap(m,center,z,r,value,palette=WHITE,n=28,down=False,offset=0.):
    theta=np.linspace(0,math.tau,n+1)+offset
    d=np.stack((r*np.cos(theta),r*np.sin(theta),np.zeros_like(theta)),axis=-1)
    origin=np.array(center)+z*Z
    a=smd(np.vstack((origin,origin+d)))
    m.pos.extend(a)
    up=-Z if down else Z
    vec=(value/255,palette)
    for j in range(n):
        tri=[a[0],a[j+1],a[j+2]]
        if down: tri.reverse()
        m.tri.append(FIN+'\n'+''.join(vertex(pt,up,vec) for pt in tri))
def socket(m,c,z,r=3):
    revolve(m,c,[(METAL,[(z,r,109),(z+.18,r,157),(z+.45,r-.23,234),(z+.46,r*.65,174)]),
                 (CARBON,[(z+.46,r*.65,92),(z+.29,r*.58,58)])],14)
    cap(m,c,z+.29,r*.58,91,CARBON,n=14)
def vessel(horizontal=False):
    """Single sealed liquid tank, with a ceramic shell and a metal quick coupling."""
    m=Mesh('fx_transfer' if horizontal else 'fx_vessel')
    b=26.42 if horizontal else 28.39
    r=27.07 if horizontal else 29.53
    c=[0.,0.,0.]
    rows=[
        (METAL,[(-.19,r-1.6,114),(-.17,r-.43,151),(.3,r,169),(2.62,r,194),(3.10,b,227)]),
        (PEARL,[(3.10,b,146),(4.88,b,174),(7.02,b,196),(13.85,b,206),(16.82,b,190)]),
        (METAL,[(16.82,b,120),(17.16,r-.15,210),(17.58,r,239),(18.16,r,215)]),
        (CITRUS,[(18.16,r,193),(23.31,r,239),(24.14,r,244)]),
        (METAL,[(24.14,r,221),(24.57,r,254),(25.07,b,175)]),
        (WHITE,[(25.07,b,158),(26.42,b,195),(30.04,b,218),(43.58,b,227),(46.1,b,209)]),
        (METAL,[(46.1,b,151),(46.52,r,216),(47.09,r,242),(48.15,r,203),(50.93,r,179),(51.56,r,249),(52.79,b,179)]),
        (WHITE,[(52.79,b,166),(54.54,b,208),(58.25,b,223),(67.70,b,230),(72.4,b,205)]),
        (METAL,[(72.4,b,156),(73.23,r,215),(73.9,r,246),(75.64,r,209),(79.24,r,177),
                (80.09,r-.27,222),(80.72,r-1.14,250),(80.83,r-3.74,207),(80.63,r-4.05,153)]),
        (PEARL,[(80.63,r-4.05,180),(80.74,r-5.8,218),(80.74,r-8.5,231)])]
    if not horizontal:
        # The second skin on the opposite end has a short offset outlet.
        casing(m,(29.41,-1.23,77.59),(6.72,14.9,6.53),166,METAL,.56)
        casing(m,(32.73,-1.23,77.59),(.52,9.42,3.54),67,CARBON,.11)
        casing(m,(33.05,-1.23,77.59),(.19,5.6,1.7),245,CITRUS,.045)
    revolve(m,c,rows,36,offset=math.pi/36)
    cap(m,c,-.19,r-1.6,128,METAL,36,True,math.pi/36)
    cap(m,c,80.74,r-8.5,227,WHITE,36,False,math.pi/36)
    socket(m,(-10,6,0),80.73,4.52)
    socket(m,(11,-4,0),80.73,2.52)
    return m
def cellbank():
    m=Mesh('fx_cellbank')
    # Bridge decks follow the 90-degree turn of the upper skid. Keep the two
    # channels under each deck open, including the space behind the front trim.
    for q,x0,y0,z0 in ((0,.58,-.55,0),(1,.04,-1.11,56.18)):
        top=8.97 if q==0 else 64.68
        blockwidth=75.63 if q==0 else 75.58
        casing(m,(x0,y0,z0+1.32),(blockwidth,65.57,2.98),157,METAL,.37,q)
        for dy in (-31.5,-.35,31.25):
            casing(m,(x0,y0+dy,z0+4.46),(blockwidth,3.64,4.42),124,METAL,.23,q)
        casing(m,(x0,y0,(z0+6.04+top)*.5),(blockwidth,71.9,top-z0-6.04),192,METAL,.39,q)
    for layer in (0,1):
        a,b,c,d,e,f,g=(8.68,19.50,22.94,36.16,38.88,52.92,56.62) if layer==0 else (64.0,75.45,79.18,92.57,95.59,111.,113.93)
        for j,(x,y) in enumerate([(17.35,17.74),(16.74,-17.01),(-18.,-16.43),(-17.25 if layer else -17.77,18.34)]):
            ctr=(x,y,0.)
            sections=[
                (METAL,[(a,17.69,113),(a+.74,17.69,184),(a+1.38,17.16,216)]),
                (PEARL,[(a+1.38,17.16,177),(a+3.33,17.16,196),(b-.18,17.20,213)]),
                (METAL,[(b-.18,17.2,127),(b+.22,17.85,234),(b+.52,17.85,234)]),
                (CITRUS,[(b+.52,17.85,230),(c-.25,17.85,242)]),
                (METAL,[(c-.25,17.85,171),(c,17.72,226),(c+.59,17.36,134)]),
                (WHITE,[(c+.59,17.36,165),(c+1.63,17.36,211),(d-.85,17.36,223),(d,17.36,188)]),
                (METAL,[(d,17.36,147),(d+.32,17.8,238),(e-.21,17.8,179),(e,17.39,211)]),
                (WHITE,[(e,17.39,167),(e+.94,17.4,212),(f-2.,17.54,220),(f,17.65,196)]),
                (METAL,[(f,17.65,155),(f+.36,17.91,254),(g-.48,17.92,189),(g,17.54,214),(g,16.18,245)])]
            revolve(m,ctr,sections,n=24,offset=math.pi/24,proximity=(x,y))
            cap(m,ctr,a,17.69,130,METAL,24,True,math.pi/24)
            cap(m,ctr,g,16.18,209 if layer else 114,PEARL,24,False,math.pi/24)
            if layer: socket(m,(x-4,y+2,0),g-.02,2.8)
            # Tiny raised visual indicator. No labels or distracting text.
            sign=np.sign(x)
            casing(m,(x+17.27*sign,y,(c+d)*.5),(.64,5.8,7.77),141,METAL,.16)
            casing(m,(x+17.62*sign,y,(c+d)*.5),(.18,4.91,6.29),89,CARBON,.051)
            casing(m,(x+17.74*sign,y,(c+d)*.5+.66),(.14,1.73,3.86),238,CITRUS,.042)
    return m
def module():
    """Sealed dual-bay equipment rack with pressed corner rails and inlet fins."""
    m=Mesh('fx_module')
    casing(m,(.13,0,57.94),(75.21,75.36,115.91),160,METAL,.43)
    casing(m,(-.85,.56,4.16),(80.0,76.8,8.48),142,METAL,.63)
    casing(m,(.06,0,56.84),(77.13,76.43,7.33),156,METAL,.46)
    casing(m,(.08,0,109.48),(77.89,78.72,15.28),192,WHITE,.74)
    casing(m,(.08,0,116.98),(76.73,76.33,1.05),228,METAL,.18)
    for q in range(4):
        # The two door faces are set over graphite reveals and isolated by a seal.
        for h in (30.63,81.49):
            casing(m,(37.71,0,h),(.77,72.,43.1),125,CARBON,.19,q)
            casing(m,(38.23,0,h),(.82,69.9,41.43),215,WHITE,.27,q)
            casing(m,(38.73,-26.21,h+11.85),(.53,8.37,2.3),157,METAL,.18,q)
            casing(m,(39.,-26.2,h+11.85),(.28,6.84,1.21),62,CARBON,.067,q)
            for i in range(5):
                casing(m,(38.68,21.68,h-8.56-1.64*i),(.21,16.42,.84),103,METAL,.059,q)
        casing(m,(38.47,.05,56.42),(1.,73.11,5.18),230,CITRUS,.17,q)
        for sign in (-1,1):
            casing(m,(38.44,34.4*sign,56.47),(1.72,4.38,98.73),182,METAL,.4,q)
            casing(m,(39.05,32.78*sign,56.46),(2.58,6.92,6.72),226,PEARL,.23,q)
            casing(m,(40.37,32.78*sign,56.46),(.27,4.37,3.53),125,METAL,.058,q)
    casing(m,(40.31,28.55,11.02),(4.2,6.14,5.93),174,METAL,.33)
    return m
def conduit(kind):
    """Slip-on satin enamel jacket, spun silver couplings and a radiused return.

    Lower gallery collars have less than .2u between the steel and glass.
    The 48-sample flange stays on the steel side of that glass. Keep short
    couplings on the plinth deep enough for the slight difference in BLU.
    """
    m=Mesh('fx_'+kind)
    lower=kind=='channel'
    cp=kind=='underpass'
    R=16.19 if lower else 16.51
    k=12.52
    alpha=np.linspace(0,math.tau,49)
    ca,sa=np.cos(alpha),np.sin(alpha)
    rows=[];tex=[]
    def ring(x,z,tilt,r,gain,tint=WHITE):
        ax=np.array([-math.sin(tilt),0.,math.cos(tilt)])
        radial=ca[:,None]*Y+sa[:,None]*ax
        rows.append(np.array([x,0,z])+r*radial)
        height=radial[:,2]
        # A soft wrap from the atrium and a narrow strip-light reflection.
        luma=(212.+25.*height+14.*np.exp(-((height-.43)/.23)**2)
              -23.*np.maximum(-height,0.)**1.7)
        tex.append(np.stack([np.clip(luma*gain,4.,254.)/255,np.full_like(alpha,tint)],1))
    def right(x,r,gain,metal=False):
        ring(x,0.,0.,r,gain,METAL if metal else WHITE)
    def coupling(x,w,r):
        # Outer silver lip and a single graphite split on the sealing ring.
        radius=(k,k+.28,r-.44,r,r,r-.07,r-.07,r,r,r-.44,k+.28,k)
        offsets=(-w-.93,-w-.67,-w-.38,-w,-w+.68,-.46,.46,.54,w,w+.32,w+.54,w+.85)
        values=(.82,.77,.91,.99,1.08,.83,.68,.94,.98,1.1,.78,.79)
        for u,a,b in zip(offsets,radius,values):right(x+u,a,b,True)
    def span(a,b):
        for f,v in ((0.,.82),(.025,.92),(.12,1.),(.35,1.013),(.61,1.018),(.92,.99),(.98,.89),(1.,.82)):
            right(a+(b-a)*f,k,v)
    def end(x,r,g):right(x,r,g,True)
    if not cp:
        start=-192. if lower else -256.
        finish=-start
        split=-64. if lower else 0.
        left=start if lower else start+1.
        bend_radius=12.64 if lower else 13.41
        flange=16.19 if lower else 17.50
        for h,r,g in [(-28.36,.06,.57),(-28.36,flange-.35,.86),(-28.22,flange,.97),
                      (-24.,flange,.96),(-23.73,flange-.3,1.06),(-23.36,bend_radius,.80)]:
            ring(left-28,h,math.pi/2,r,g,METAL)
        for a in np.linspace(math.pi/2-.037,.032,17):
            ring(left-4-24*math.sin(a),-24+24*math.cos(a),a,bend_radius,.998-.13*math.cos(2*a)**8)
        for x,r,g in [(left-4.74,bend_radius,.81),(left-4.41,flange-.36,.91),(left-4.16,flange,.982),
                      (start-.4,flange,1.),(start-.34,flange,.67),(start+.34,flange,.76),
                      (start+.42,flange,.99),(start+1.23,flange,1.),(start+4.12,R,1.),(start+4.45,R-.27,1.07),
                      (start+4.89,k+.20,.84)]:
            right(x,r,g,True)
        span(start+5.14,split-5.31)
        coupling(split,4.14,R)
        span(split+5.26,finish-5.22)
        end(finish-4.96,k+.17,.78)
        end(finish-4.62,R-.35,.91)
        end(finish-4.22,R,1.08)
        end(finish-.12,R,.96)
        end(finish+.27,R-.02,1.035)
        end(finish+.5,R-.42,.92)
        end(finish+.5,.04,.89)
    else:
        for x,r,g in [(-66.45,.05,.80),(-66.45,R-.44,.90),(-66.24,R,1.06),
                      (-62.46,R,1.),(-62.32,R-.11,.69),(-61.65,R-.11,.73),
                      (-61.53,R,.87),(-58.,R,1.04),(-57.62,R-.43,1.08),(-57.17,k,.78)]:
            end(x,r,g)
        span(-56.82,56.82)
        for x,r,g in [(57.17,k,.78),(57.58,R-.34,.94),(57.94,R,1.06),
                      (61.55,R,1.),(61.68,R-.11,.72),(62.33,R-.11,.68),
                      (62.46,R,.94),(66.,R,1.08),(66.38,R-.39,.99),(66.44,.05,.87)]:
            end(x,r,g)
    m.grid(PORCELAIN,smd(rows),tex,loop=True)
    return m

def pipe_sites(names,p):
    ids=[i for i,rec in enumerate(p) if 'industrial_pipe' in names[rec[6]] and
         rec[0]*rec[1]>0 and 2670<abs(rec[0])<4230 and 242<abs(rec[1])<2310]
    assert ids==[*range(6),*range(194,218),1351,1352] and all(p[i][9]==6 for i in ids)
    for y in (683,1877):yield 'fx_channel',[3395.,y,506.]
    for y in (657,1903):yield 'fx_conduit',[3331.,y,528.]
    for y,z in ((1484,500),(1456,520),(1076,500),(1104,520)):
        yield 'fx_underpass',[3566.,y,z]

def verify_glass(v,entries):
    """Check the compiled outside skin against each supporting glass plane."""
    clearances=[]
    for model,origin,angles,lo,hi in entries:
        if model not in ('fx_channel','fx_conduit','fx_underpass'):continue
        x,y,z=origin
        face=(4896 if y<1000 else 4903 if y<1280 else 4876 if y<1800 else 4836)
        assert 'glasswindow' in v.mats[face]
        data=(BASE/'tf/models/greenline'/f'{model}.vvd').read_bytes()
        n=struct.unpack_from('<I',data,16)[0]
        offset=struct.unpack_from('<I',data,56)[0]
        points=np.frombuffer(data,'<f',count=12*n,offset=offset).reshape(-1,12)[:,4:7]
        distance=-(points+origin-v.poly(face)[0])@v.norm[face]
        assert distance.min()>.04,(model,origin,distance.min())
        clearances.append(distance.min())
    assert len(clearances)==8
    print('Minimum pipe/glass clearance %.3fu'%min(clearances))

SELECTION={'barrel01':'fx_vessel','barrel03':'fx_transfer','barrel_crate':'fx_module','water_barrel_cluster3':'fx_cellbank'}
def build():
    finish()
    models=[vessel(),vessel(True),cellbank(),module()]
    models.extend(conduit(kind) for kind in ('channel','conduit','underpass'))
    cuboids={}
    def read(name):return (BASE/'tf'/name).read_bytes()
    def exists(name):return (BASE/'tf'/name).is_file()
    check_vtf(read(f'materials/models/greenline/{FIN}.vtf'),FIN)
    check_vtf(read(f'materials/models/greenline/{PORCELAIN}.vtf'),PORCELAIN)
    for m in models:
        info=m.finish()
        compile_one(m.name)
        name='models/greenline/'+m.name+'.mdl'
        skins,box=check_mdl(name,read,exists)
        cuboids[m.name]=box
        coords=np.array(m.pos)[:,[1,0,2]]*[-1,1,1]
        assert np.max(abs(np.array([coords.min(0),coords.max(0)])-box))<.32
        print(m.name,info['n'],'triangles',box.round(2).tolist())
    v=VMap()
    ver,names,sub,count,d=v.parse_props()
    p=list(PROP.iter_unpack(d))
    ids=[]
    entries=[]
    for i,rec in enumerate(p):
        stem=Path(names[rec[6]]).stem
        x,y,z=rec[:3]
        if stem not in SELECTION or not (2670<x<4230 and 242<y<2310 and 450<z<1400):continue
        model=SELECTION[stem]
        assert rec[9]==6
        ids.append(i)
        origin=np.asarray(rec[:3])
        # A single mirrored site has a one-unit offset. Fit the larger shell
        # to its wider BLU cylinder, leaving clearance for the smaller RED one.
        if i==769:origin[0]-=1.
        angles=list(rec[3:6])
        opposite=next(r for r in p if np.linalg.norm(np.array(r[:3])-origin*[-1,-1,1])<.125 and r[9]==6)
        assert abs((opposite[4]-rec[4])%360.-180.)<.01 and rec[3]==opposite[3] and rec[5]==opposite[5]
        a,b=world_box(cuboids[model],np.r_[origin,angles])
        assert prop_leaves(v,a,b)
        assert prop_leaves(v,np.array([-b[0],-b[1],a[2]]),np.array([-a[0],-a[1],b[2]]))
        entries.append([model,origin.tolist(),angles,(a-origin-.17).round(3).tolist(),(b-origin+.17).round(3).tolist()])
    assert ids==[761,762,763,764,765,766,767,768,769,770,795,798,1047,1048],ids
    for model,origin in pipe_sites(names,p):
        lo,hi=cuboids[model]
        a,b=lo+origin,hi+origin
        assert prop_leaves(v,a,b)
        assert prop_leaves(v,np.array([-b[0],-b[1],a[2]]),np.array([-a[0],-a[1],b[2]]))
        entries.append([model,origin,[0.,0.,0.],(lo-.17).round(3).tolist(),(hi+.17).round(3).tolist()])
    verify_glass(v,entries)
    dst=BASE/'props.json'
    tmp=dst.with_suffix('.tmp')
    tmp.write_text(json.dumps(entries,indent=2)+'\n',encoding='ascii')
    tmp.replace(dst)
    print('Placed',len(entries),'RED and verified BLU transforms')
if __name__=='__main__':build()
