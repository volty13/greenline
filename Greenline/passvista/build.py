"""Glazed overlook beside the IT control panels, Process F12 both teams.

Run with the project's portable Python. All StudioMDL work is staged in
build/passages/vista. No TF2 installation files or map lumps are written.
"""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import numpy as np
from scipy.ndimage import map_coordinates

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TEMP=ROOT/'build/passages/vista'
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from source_map import VMap,TF
from props import prop_leaves
from occlusion.fittings import model,place
from validation.assets import check_mdl,check_vtf

# Local X increases to screen right facing the window, Y is outward.
# RED world coordinates (1536 + Y, 192 - X, 572 + Z).
PIVOT=[1532.,192.,624.]
ANGLES=[0,180,0]
FLIP=np.array([-1.,-1.,1.])
W=56.
H=104.
FAR=338.
SIDE=208.
LOW=-116.
TOP=318.


def skyline():
    """Unwrap the same clouds, towers and rail links used in the mid sky."""
    from textiles import write_model_texture,uv
    u,v=uv(2048,512)
    bearing=(u-.5)*3.84
    slope=(1.-v)*.96
    panorama=np.empty((*v.shape,3),'f')
    for face,mid in (('rt',-np.pi/2),('ft',0.),('lf',np.pi/2)):
        choose=abs(bearing-mid)<=np.pi/4
        angle=bearing[choose]-mid
        x=np.tan(angle)
        z=np.minimum(.999,slope[choose]/np.cos(angle))
        source=(ROOT/'midsky/tf/materials/skybox'/('gl_cirrus'+face+'.vtf')).read_bytes()
        w,h=struct.unpack_from('<HH',source,16)
        assert w==h and struct.unpack_from('<I',source,52)[0]==2
        image=np.frombuffer(source,dtype='u1',count=3*w*h,offset=len(source)-3*w*h).reshape(h,w,3)
        coords=np.array([(1.-z)*(h-1)*.5,(1.+x)*(w-1)*.5])
        for ch in range(3):
            panorama[choose,ch]=map_coordinates(image[...,ch],coords,order=1,mode='nearest')
    # Reserve the upper contrast for the clean blue sky. A little distance
    # haze washes the bases of the towers into the sea of clouds.
    haze=(.11*np.clip(.63-slope,0.,.63))[...,None]
    panorama=panorama*(1.-haze)+np.array([235.,248.,255.])*haze
    write_model_texture('pv_sky',panorama,clamp=True,plus={'$color2':'[1.68 1.72 1.77]'})


def finishes():
    from textiles import write_model_texture,uv,gauss,mix,sm,sat
    skyline()
    u,v=uv(256,128)
    colors=np.array([[.982,1.,1.011],[.823,.925,1.],[1.,.959,.86],
                     [.681,.883,.065],[.61,.704,.742],[.927,.957,1.],
                     [.408,.737,.90],[.818,.94,.968]])
    write_model_texture('pv_finish',u[...,None]*255*colors[(8*v).astype(int)],
                        clamp=True,plus={'$color2':'[1.75 1.75 1.75]'})

    # Subtle blue glazing with one reflected clerestory. Keep the centre
    # transparent enough to read the tower surfaces through both panes.
    u,v=uv(512,512)
    x=(u-.5)*112.
    z=(1.-v)*104.
    edge=np.minimum.reduce([abs(x)-1.,53.-abs(x),z-3.,101.-z])
    rim=gauss(np.maximum(0.,edge)/2.9)
    s=u+.31*v
    facet=sm(.69,.696,s)*sm(.879,.72,s)*sm(.87,.08,v)
    glint=gauss((s-.692)/.003)*sm(.82,.09,v)
    tint=mix((114,194,225),(248,255,255),sat(.23+facet*1.52+glint+rim*.36))
    opacity=9.+29.*rim+23.*facet+31.*glint
    write_model_texture('pv_lite',np.dstack((tint,opacity)),clamp=True,plus={
        '$translucent':1,'$envmap':'greenline/gl_atrium','$envmaptint':'[.052 .061 .07]'})

    # Modelled terrace. Small drainage joints and ambient contacts on the
    # paving are shaded separately from the sunlit coping above.
    u,v=uv(1024,256)
    x=(u-.5)*2*SIDE
    d=v*96.
    gain=1.-.22*gauss((d-94.)/8.)-.17*gauss(d/16.)
    gain-=.18*gauss(((x+32.)%64.-32.)/.35)+.14*gauss((d-43.)/.36)
    shadow=sm(-41.,-36.,x-.38*d)*sm(62.,56.,x-.38*d)
    floor=mix((255,246,225),(177,195,216),.46+.47*shadow)*gain[...,None]
    write_model_texture('pv_deck',floor,clamp=True,plus={'$color2':'[1.74 1.74 1.74]'})


def panel(m,key,p,s=(0.,1.),t=(1.,0.)):
    m.grid(key,p,np.stack(np.meshgrid(s,t),axis=-1))


def satin(m,p,value,tone=0):
    a=np.clip(value/255.,.01,.996)
    b=(tone+.5)/8
    panel(m,'pv_finish',p,(a*.987,a),(b-.006,b+.006))


def block(m,lo,hi,value,tone=0):
    x,y,z=lo
    u,v,w=hi
    p=np.asarray([[a,b,c] for c in (z,w) for b in (y,v) for a in (x,u)])
    for idx,light in (([0,1,4,5],1.),([2,0,6,4],.81),([1,3,5,7],1.085),
                      ([3,2,7,6],1.12),([2,3,0,1],.72),([4,5,6,7],1.23)):
        satin(m,p[idx].reshape(2,2,3),value*light,tone)


def frame(m,glass):
    # One continuous mitred outer bead, a recessed channel and a rubber
    # weather seal. The outer lip overlaps the masked aperture by 3.4u.
    def ring(inset,d):
        x=W-inset
        return np.array([[-x,d,inset],[x,d,inset],[x,d,H-inset],[-x,d,H-inset]])
    profile=((-3.4,-.08),(-3.1,-.60),(-2.2,-1.),(.35,-1.),(1.,-.66),
             (1.,.22),(1.6,.38),(1.6,4.6),(2.6,4.6),(2.9,5.6),(2.9,7.6))
    shades=((157,5),(222,0),(236,0),(202,0),(118,4),(86,4),
            (178,5),(235,0),(67,4),(92,4))
    for (a,b),(value,tone) in zip(zip(profile,profile[1:]),shades):
        p,q=ring(*a),ring(*b)
        for k,g in enumerate((1.17,.98,.79,1.045)):
            ids=[k,(k+1)%4]
            satin(m,[p[ids],q[ids]],value*g,tone)
    # The single rolled white upright has a warm sunward edge. The glass
    # passes through its channel and never overlaps the visible front metal.
    block(m,(-1.75,4.35,2.52),(1.75,7.55,H-2.52),74,4)
    block(m,(-1.36,.33,1.3),(1.36,4.46,H-1.3),220,0)
    block(m,(-1.15,.22,1.3),(.91,.34,H-1.3),234)
    block(m,(.87,.20,1.3),(1.17,.32,H-1.3),254,2)
    block(m,(-57.,-1.46,-2.62),(57.,-.92,.21),222)
    panel(glass,'pv_lite',[[[x,5.8,z] for x in (-53.45,53.45)] for z in (2.5,101.5)])


def envelope(m):
    # Close all oblique ray paths through the wall. Interpolate the sky
    # direction across a fine grid so the side returns and roof share UVs.
    def sky(grid):
        p=np.asarray(grid)
        x,y,z=np.moveaxis(p,2,0)
        azi=np.arctan2(x,y+176.)*1.52-.112
        elev=1.51*(z+82.)/np.hypot(x,y+176.)
        m.grid('pv_sky',p,np.stack([.5+azi/3.84,1.-elev/.96],axis=-1))
    xs=np.linspace(-SIDE,SIDE,23)
    ys=np.linspace(.0,FAR,20)
    zs=np.linspace(LOW,TOP,11)
    sky([[[x,FAR,z] for x in xs] for z in zs])
    for x in (-SIDE,SIDE):
        sky([[[x,y,z] for y in ys] for z in zs])
    sky([[[x,y,TOP] for x in xs] for y in ys])
    sky([[[x,y,LOW] for x in xs] for y in ys])


def parapet(m):
    # A rooftop terrace below the sightline. Each slab has an independent
    # drip edge and a lime reveal below the sunlit ceramic cap.
    panel(m,'pv_deck',[[[x,y,-19.] for x in (-SIDE,SIDE)] for y in (0.,96.)],t=(0.,1.))
    block(m,(-SIDE,94.,-21.),(SIDE,104.,8.),127,5)
    for j in range(8):
        a=-SIDE+52.*j
        b=a+52.
        block(m,(a+.18,92.9,-22.),(b-.18,94.2,2.),202,5)
        block(m,(a+.13,92.83,2.02),(b-.13,94.1,6.08),229,3)
        block(m,(a+.06,92.15,6.72),(b-.06,104.5,9.),243,2)
        block(m,(a+.08,91.97,7.97),(b-.08,92.2,8.85),255,0)
    # The low parapet continues along both sides of the exterior.
    for side in (-1,1):
        x=side*(SIDE-5.)
        block(m,(x-5.,1.,-23.),(x+5.,92.,8.),216,5)
        block(m,(x-5.3,1.,7.9),(x+5.3,92.,9.),249,2)


def compile_mesh(piece):
    from mesh import SRC
    piece.finish()
    cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(piece.name+'.qc'))]
    job=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log=(job.stdout+job.stderr).decode('utf-8','replace')
    (SRC/(piece.name+'.txt')).write_text(log)
    if job.returncode or 'ERROR:' in log:raise RuntimeError(log[-2400:])
    rel='models/greenline/'+piece.name+'.mdl'
    check_mdl(rel,lambda key:(TEMP/'tf'/key).read_bytes(),lambda key:(TEMP/'tf'/key).is_file())
    compiled=place(model(TEMP/'tf'/rel),PIVOT,ANGLES)
    assert np.isfinite(compiled).all() and len(compiled)
    print(piece.name,len(compiled),'triangles')
    return compiled


def verify(v,lo,hi):
    from passit.build import cluster
    panes=json.loads((HERE/'panes.json').read_text())
    for flip,pane in zip((np.ones(3),FLIP),panes):
        i=pane['faces'][0]
        rect=np.sort(np.array([pane['min'],pane['max']])*flip,axis=0)
        assert np.allclose(rect,[[1536.,136.,572.],[1536.,248.,676.]])
        poly=v.poly(i)*flip
        assert np.all(poly[:,0]==1536) and np.all(v.norm[i]*flip==[-1.,0.,0.])
        assert np.all(poly.min(0)<=rect[0]) and np.all(poly.max(0)>=rect[1])
        bounds=np.sort((np.stack((lo,hi))+PIVOT)*flip,axis=0)
        leaves=prop_leaves(v,*bounds)
        assert leaves
        data=v.lumps[4]
        targets={int(v.leaves[k]['cluster']) for k in leaves}
        for eye in ((1332,130,612),(1260,345,612),(1420,245,612),(1478,180,582)):
            c=cluster(v,eye*flip)
            assert c>=0,(eye,flip)
            r=struct.unpack_from('<i',data,4+8*c)[0]
            seen=bytearray()
            while len(seen)<=max(targets)//8:
                if data[r]:
                    seen.append(data[r]);r+=1
                else:
                    seen.extend(bytes(data[r+1]));r+=2
            assert any(seen[t//8]&(1<<(t%8)) for t in targets)
        print(i,rect.tolist(),len(leaves),'leaves visible to all checks')


def build():
    from mesh import Mesh
    class Vista(Mesh):
        def grid(self,mat,p,uv,*args,**kwargs):
            super().grid(mat,np.asarray(p,float)+[0.,4.,-52.],uv,*args,**kwargs)
    finishes()
    sash,glass,city=[Vista(key) for key in ('pv_sash','pv_glass','pv_city')]
    frame(sash,glass)
    envelope(city)
    parapet(city)
    pieces=[sash,glass,city]
    posed=[compile_mesh(piece) for piece in pieces]
    assert np.allclose(posed[1][...,0],1541.8)
    assert np.allclose(posed[0][...,1].max(),251.4)
    assert np.min(posed[2][:,:,0].max(axis=1))>1536.25
    world=np.concatenate(posed).reshape(-1,3)
    assert np.all(world>=[1534.,-17.,455.]) and np.all(world<=[1875.,401.,891.])
    lo=np.floor(np.minimum(world.min(0)-PIVOT,0.)-.5)
    hi=np.ceil(np.maximum(world.max(0)-PIVOT,0.)+.5)
    verify(VMap(TEMP.parent/'stock.bsp'),lo,hi)
    props=[[piece.name,PIVOT,ANGLES,lo.tolist(),hi.tolist()] for piece in pieces]
    for f in (TEMP/'tf/materials/models/greenline').glob('pv_*.vtf'):
        check_vtf(f.read_bytes(),f.name)
    for f in (TEMP/'tf').rglob('pv_*'):
        if f.suffix not in {'.vmt','.vtf','.mdl','.vvd','.vtx'}:continue
        out=HERE/f.relative_to(TEMP)
        out.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,out)
    (HERE/'props.json').write_text(json.dumps(props,indent=2)+'\n')
    np.save(HERE/'casters.npy',np.concatenate((posed[0],posed[0]*FLIP)).astype('f'))


if __name__=='__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    build()
