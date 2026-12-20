"""Architectural lighting, acoustic reveals and chlorophyll glass for Process last.

Run from the trim directory with the adjacent kit/python-portable interpreter.
The only outputs are locally built TF props, their source and the placement list.
"""
import sys, json, math, struct
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from mesh import Mesh, compile_one, v3, unit, U, Z
from textiles import write_model_texture, uv, sm, sat, gauss, mix, color, fbm
from source_map import VMap
from props import prop_leaves
from glazing import panes
from daylight import sky
from concurrent.futures import ThreadPoolExecutor
import numpy as np

builds={}
items=[]
lamps=[]
X,Y=v3(1,0,0),v3(0,1,0)
base='tr_alloy'
swatches=[
 (63,67,62),(93,95,85),(127,128,112),(162,160,143),(194,191,172),
 (218,213,193),(234,230,212),(252,247,233),(254,251,188),(255,255,255),
 (182,201,23),(211,242,48),(247,255,160),(91,107,26),(123,146,34),(196,206,113),
]
def palette():
    a=np.repeat(np.repeat(np.array(swatches,'B').reshape(4,4,3),32,0),32,1)
    write_model_texture(base,a,clamp=True)
    u,v=uv(256,64)
    # Warm-white opal glass with an optical bevel around the joint.
    d=np.minimum(np.minimum(u,1-u)*7.,np.minimum(v,1-v))
    a=mix([247,236,163],[255,255,255],sm(.0,.08,d))
    write_model_texture('tr_opal',a,plus={'$color2':'[1.53 1.46 1.22]'},clamp=True)
    # Edge scatter is additive, deliberately subtle in the lower galleries.
    u,v=uv(256,128)
    q=gauss((v-.50)*4.7)*sm(.51,.21,abs(u-.5))
    q+=gauss((v-.50)*13)*sm(.46,.29,abs(u-.5))*.75
    a=q[...,None]*np.array([98,79,31])
    write_model_texture('tr_haze',a,plus={'$additive':1,'$translucent':1},clamp=True)

def quad(m,material,a,b,c,d,uvs=(0,0,1,1)):
    if isinstance(material,int):
        i,j=(material%4)*.25+.125,(material//4)*.25+.125
        uvs=(i,j,i,j)
        material=base
    x,y,u,v=uvs
    m.grid(material,[[a,b],[d,c]],[[[x,y],[u,y]],[[x,v],[u,v]]])

def ledge(m,centre,i,j,k,col,step=0.):
    a,b,c,d=centre-i-j,centre+i-j,centre+i+j,centre-i+j
    p,q,r,s=centre-i*(1-step)-j,centre+i*(1-step)-j,centre+i*(1-step)+j,centre-i*(1-step)+j
    if isinstance(col,int): col=[col]*6
    for tint,pts in zip(col,(
        (a-k,d-k,c-k,b-k),(a-k,b-k,q+k,p+k),(b-k,c-k,r+k,q+k),
        (d-k,s+k,r+k,c-k),(a-k,p+k,s+k,d-k),(p+k,q+k,r+k,s+k)
    )):
        if tint is not None: quad(m,tint,*pts)

def final(m):
    b=m.finish()
    builds[m.name]=b
    return b

def place(b,o,yaw=0):
    # Axis-aligned world bounds relative to origin for the static prop leaf list.
    angle=np.deg2rad(yaw)
    c,s=np.cos(angle),np.sin(angle)
    mat=np.array([[c,-s,0],[s,c,0],[0,0,1]])
    lo,hi=np.asarray(b['lo']),np.asarray(b['hi'])
    centre,rad=mat@((lo+hi)*.5),np.abs(mat)@((hi-lo)*.5)
    # StudioMDL's default orientation swaps local +X to +Y.
    items.append([b['name'],list(o),[0,yaw-90,0],(centre-rad).tolist(),(centre+rad).tolist()])
    if b.get('axis') is not None:
        lamps.append([b['name'][3:],list(o),(mat@b['axis']).tolist(), b['length']])

def fixture(name,w,h,top,tilt=False,suspended=False):
    m=Mesh(name)
    i=unit(X+U*(.1875 if tilt else 0))
    j=Y
    k=np.cross(i,j)
    def body(a,b,z0,z1,col,x=0.,y=0.):
        ledge(m,x*i+y*j+(z0+z1)*.5*k,a*.5*i,b*.5*j,(z1-z0)*.5*k,col)
    if suspended:
        # Two stainless suspension pins and shallow mounting sockets.
        for side in (-1,1):
            x=side*w*.356
            body(3.35,3.35,top-1.6,top+.05,[1,3,4,5,4,1],x)
            body(1.75,1.75,top-2.1,top-1.6,2,x)
            body(.76,.76,5,top-2,[1,3,4,4,3,1],x)
            body(2.2,2.2,5,6.1,4,x)
    else:
        body(w-4,h-3,4.,top+.1,[2,1,2,1,2,3])
    body(w,h,3.9,5.1,[2,4,3,4,4,2])
    body(w-.5,h-.65,1.1,3.9,[2,3,2,4,3,6])
    body(w-.25,h-.45,.65,1.18,[6,6,5,7,5,6])
    body(w-1.5,h-1.6,.43,.69,[1,2,2,2,2,1])
    body(w-2.7,h-2.4,-1.12,.5,['tr_opal']*5+[None])
    body(w-3.5,h-3.55,-1.39,-1.08,['tr_opal',9,9,9,9,None])
    # Fine black ends and visible countersunk hardware.
    for side in (-1,1):
        body(.65,h-.2,.73,4.6,[5,3,3,3,3,3],(w/2-.65)*side)
        for end in (-1,1):
            body(.53,.53,.52,.78,2,(w/2-.8)*side,(h/2-1.25)*end)
    # Shallow light scattering, occluded by world geometry.
    a,b,c=i*w*.78,k*23,j*(h*.5+21)
    o=-k*1.64
    quad(m,'tr_haze',o-a+b,o+a+b,o+a-b,o-a-b)
    quad(m,'tr_haze',o-a-c,o+a-c,o+a+c,o-a+c)
    b=final(m)
    b.update(axis=i,length=w)
    return b

def lighting():
    drop=fixture('tr_drop',76,15,52,suspended=True)
    side=fixture('tr_slope',95,9,6.02,tilt=True)
    inner=fixture('tr_fold',88,13,9)
    door=fixture('tr_entry',96,10.5,6)
    for sign in (-1,1):
        y=lambda a:1280+sign*(1280-a)
        for x,w in ((3063,919),(3424,796),(3798,925)):
            place(drop,(x,y(w),1164),90)
        for x in (2904,3272,3640,4008):
            place(side,(x,y(454),931),-90*sign)
        place(inner,(2796,y(864),951),90)
        place(inner,(4133,y(828),951),90)
        place(door,(4132,y(828),746),90)

def strip(m,a,b,front,back,t0,t1,colors):
    """Form a prismatic extrusion along a roofline, even along its pitch."""
    if m.name.startswith('tr_bay_'):
        front+=.66
        if back>0: back+=.66
    i=(b-a)*.5
    j=Y*(front-back)*.5
    k=U*(t1-t0)*.5
    ledge(m,(a+b)*.5-Y*(front+back)*.5+U*(t1+t0)*.5,i,j,k,colors)

def gasket(m,a,b,top=False,cove=False):
    # Powder-coated trims stand just proud of the laminated glass.
    if not top:
        strip(m,a,b,1.29,-.01,-.53,.81,[4,5,4,1,4,7])
        strip(m,a,b,1.04,.42,.81,1.13,[1,2,2,1,2,0])
    else:
        strip(m,a,b,1.32,-.01,-1.34,.0,[1,2,1,1,2,3])
        strip(m,a,b,1.55,-.01,-.67,.08,[5,4,4,4,4,4])
        if cove:
            strip(m,a,b,4.52,.62,-.75,.02,[4,5,3,2,3,2])
            strip(m,a,b,3.98,1.0,-2.16,-.71,[11,12,10,10,10,11])
            strip(m,a,b,4.52,4.06,-1.42,-.75,[5,1,2,1,2,2])

def reveal(m,a,b):
    lo,hi=np.minimum(a,b),np.maximum(a,b)
    extra=.33 if m.name.startswith('tr_bay_') else 0.
    ledge(m,(lo+hi)*.5-Y*(.68+extra),.55*X,(.73+extra)*Y,(hi-lo)*.5,[2,3,4,2,4,3])

def pane(m,name,x0,x1,z0,z1,t0,t1,u0=0.,u1=1.,cove=False):
    # A single glass plane per bay, with a folded return rail along both
    # horizontal edges. The adjacent wall and pipes remain unchanged.
    a,b,c,d=v3(x0,0,t0),v3(x1,0,t1),v3(x1,0,z1),v3(x0,0,z0)
    # The source gallery's shallow office door brush stands one unit in front
    # of the wall behind the ramp. The folded face covers its full projection.
    face=Y*(1.35 if name=='tr_transom' else .69)
    quad(m,name,a-face,b-face,c-face,d-face,(u0,0,u1,1))
    gasket(m,d,c)
    gasket(m,a,b,True,cove)

def rectangular(stem,tex,w,h,u0=0.,u1=1.,cove=False):
    m=Mesh(stem)
    l,r=-w*.5+.17,w*.5-.17
    b,t=-h*.5+.16,h*.5-.16
    pane(m,tex,l,r,b,b,t,t,u0,u1,cove)
    reveal(m,v3(l+.4,0,b),v3(l+.4,0,t))
    reveal(m,v3(r-.4,0,b),v3(r-.4,0,t))
    return final(m)

def return_panel(reverse=False):
    m=Mesh('tr_bay_b' if reverse else 'tr_bay_a')
    # The upper ceiling is flat from the central tower to the column, then
    # follows the 3/16 rake of the side aisles.
    p=[(-379.75,-38.,93.8),(60.,-38.,93.8),(379.7,-94.,33.83)]
    if reverse: p=[(-a,b,c) for a,b,c in p[::-1]]
    for i,((x0,b0,t0),(x1,b1,t1)) in enumerate(zip(p,p[1:])):
        a,b=((x+380.)/760. for x in (x0,x1))
        if reverse: a,b=1-a,1-b
        pane(m,'tr_transom',x0,x1,b0,b1,t0,t1,a,b,i!=reverse)
    for (x,b,t),sign in ((p[0],1),(p[-1],-1)):
        reveal(m,v3(x+.4*sign,0,b),v3(x+.4*sign,0,t))
    return final(m)

def gallery():
    panes()
    arch=rectangular('tr_orchard','tr_orchard',296,128)
    place(arch,(4040,828,1088),-90)
    second=rectangular('tr_orchard_b','tr_orchard_b',296,128)
    place(second,(4040,1732,1088),-90)
    # Reverse-facing clerestories, fitted between the x2904 column flanges.
    # Their exposed pane sits at x2904.69 with the same rail height as the
    # long bands on the perpendicular walls.
    for stem,y in [('tr_west_a',864),('tr_west_b',1696)]:
        place(rectangular(stem,stem,368,128),(2904,y,1088),90)
    upper=rectangular('tr_canopy','tr_canopy',1056,128)
    place(upper,(3472,1920,1088))
    # Reverse U in the south return, so both walls inherit the very same
    # 128u world panel grid across a 1056u run.
    opposite=rectangular('tr_canopy_b','tr_canopy',1056,128,u0=1.,u1=0.)
    place(opposite,(3472,640,1088),180)
    place(return_panel(False),(4224,636,862),-90)
    place(return_panel(True),(4224,1924,862),-90)
    # A narrow passage through the left gallery interrupts that wall 200u early.
    wall_south=rectangular('tr_south','tr_prom',1536,128,u0=1.,u1=0.,cove=True)
    wall_north=rectangular('tr_north','tr_prom',1336,128,u0=200/1536,cove=True)
    place(wall_south,(3456,256,832),180)
    place(wall_north,(3556,2304,832))
    lamps.extend([
        ['cove',[3456,260,894],[1,0,0],1535],
        ['cove',[3556,2300,894],[1,0,0],1335],
        ['cove',[4220,416,924],unit(v3(0,1,.1875)).tolist(),325],
        ['cove',[4220,2144,924],unit(v3(0,-1,.1875)).tolist(),325]
    ])

def tower_reveal():
    """A single folded satin rail around the tower, terminating inside the jambs."""
    m=Mesh('tr_satin')
    origin=v3(3838,1280,1080)
    points=np.array([[x,y,1080.] for x,y in (
        (4040,1016),(3932,1016),(3840,1108),(3840,1452),(3932,1544),(4040,1544)
    )])
    tangents=np.diff(points,axis=0)
    lengths=np.linalg.norm(tangents,axis=1)
    s=np.r_[0.,np.cumsum(lengths)]
    normals=np.cross(U,tangents/lengths[:,None])
    # Intersect the two offset lines at each turn. The same vector is shared
    # by both adjacent lengths, even on the tiny rolled edges of the profile.
    miters=np.empty_like(points)
    miters[0],miters[-1]=normals[0],normals[-1]
    for i,(before,after) in enumerate(zip(normals,normals[1:]),1):
        miters[i]=(before+after)/(1.+before@after)
    profile=np.array([[-.10,3.],[1.71,3.],[2.16,2.77],[2.25,2.12],
                      [2.25,-1.89],[2.10,-2.16],[1.73,-2.50],[.46,-2.56],
                      [.40,-3.],[-.10,-3.]])
    verts=points[:,None,:]+miters[:,None,:]*profile[None,:,0:1]+U*profile[None,:,1:2]-origin
    # One U coordinate across the entire wrap keeps the fine satin grain and
    # the shadows cast by the overhead truss continuous across all four folds.
    u,v=uv(1024,64)
    x=np.interp(u*s[-1],s,points[:,0])
    y=np.interp(u*s[-1],s,points[:,1])
    z=1080.+(0.5-v)*6.
    phase=(y-.72*(z-960.)-.14*(x-3840.)+26.)%186.
    direct=sm(21.,39.,phase)*sm(143.,125.,phase)*sm(1018.,1037.,y)*sm(1555.,1536.,y)
    gain=np.interp(u*s[-1],s,[.84,.93,1.,1.,.92,.84])
    # A narrow ivory lip sits above the cooler brushed face. The folded
    # underside creates a hairline shadow at the wall.
    dark=np.array([(163,161,150),(221,217,202),(230,228,214),(129,131,121),
                   (132,131,121),(112,114,106),(105,106,100),(84,86,80)])
    bright=np.array([(187,181,164),(255,249,230),(252,247,230),(157,151,136),
                     (163,156,142),(136,133,122),(127,126,118),(94,94,86)])
    band=(8*v).astype(int)
    tex=mix(dark[band],bright[band],direct)
    rng=np.random.default_rng(1080)
    grain=rng.normal(0,1.3,(64,1))+rng.normal(0,.84,(64,1024))
    grain+=fbm(u,v,10,26,3,.54,1024)*1.8
    tex=(tex+grain[...,None])*gain[...,None]
    write_model_texture(m.name,tex,clamp=True,plus={'$color2':'[1.48 1.48 1.48]'})
    zones=[(.5,.5),(1.5,1.5),(2.5,2.5),(3.22,4.78),(4.5,4.5),
           (5.5,5.5),(6.5,6.5),(7.5,7.5),(7.5,7.5)]
    for i,(a,b) in enumerate(zip(verts,verts[1:])):
        for j,(va,vb) in enumerate(zones):
            quad(m,m.name,a[j],b[j],b[j+1],a[j+1],(s[i]/s[-1],va/8,s[i+1]/s[-1],vb/8))
    place(final(m),origin)

def export():
    v=VMap()
    for model,o,ang,lo,hi in items:
        assert prop_leaves(v,np.array(o)+lo,np.array(o)+hi),(model,o)
    with ThreadPoolExecutor(3) as pool:
        for name in pool.map(compile_one,builds):
            b=builds[name]
            data=(Path('tf/models/greenline')/(name+'.mdl')).read_bytes()
            compiled=np.array(struct.unpack_from('<6f',data,104))
            lo,hi=b['lo'],b['hi']
            np.testing.assert_allclose(compiled,[-hi[1],lo[0],lo[2],-lo[1],hi[0],hi[2]],atol=.04)
            print(name,b['n'],'triangles')
    Path('props.json').write_text(json.dumps(items,indent=2))
    Path('lights.json').write_text(json.dumps(lamps,indent=2))
    print(len(items),'placements')

if __name__=='__main__':
    palette()
    lighting()
    gallery()
    place(final(sky()),(3424,1280,1468))
    tower_reveal()
    export()
