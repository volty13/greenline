r"""Fitted glazing for Process F12's corridor opening and the sealed office.

All SMD/QC and compiler outputs go to an isolated build directory. Run from
Greenline with .\kit\python-portable\python.exe -B passglass\build.py.
"""
from pathlib import Path
import json
import math
import os
import random
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
TEMP=BASE/'build/passages/glass'
sys.path[:0]=[str(HERE),str(BASE),str(BASE/'kit')]
from room import Atlas, VMap, TF
from props import prop_leaves
from validation.assets import check_mdl, check_vtf
from occlusion.fittings import model, place

# StudioMDL rotates the SMD frame +90 degrees. A positive axial depth here
# goes into the niche, not out into the walking route. Both origins extend
# 4 units towards the active corridor for wall-adjacent PVS assignment.
OFFICE=('pg_niche', [2116.,476.,648.], 0, 56, 112)
OUTLOOK=('pg_outlook', [2456.,272.,704.], 90, 224, 112)
D=59.5
SILL=8.
HEAD=109.
SIDE=3.
# Measure the entire insert from the center of the original door aperture.
CASE_X=OFFICE[3]/2.
CASE_Y=30.
CASE_STEMS=((CASE_X-7.25,CASE_Y-2.,-3.1,62.,.88,4),
            (CASE_X,CASE_Y+3.,.68,82.,1.22,5),
            (CASE_X+7.25,CASE_Y-4.,3.1,47.,.74,3))
Z=np.array([0.,0.,1.])
Y=np.array([0.,1.,0.])

def materials():
    from textiles import write_model_texture, uv, sm, gauss, sat, mix
    x,y=uv(256,64)
    paint=x[...,None]*np.ones(3)*255+(y[...,None]-.5)*[18.,-3.,-40.]
    write_model_texture('pg_satin',paint,clamp=True)
    for name,w,h,density in (('pg_silk',256,512,35),('pg_clear',1024,512,19)):
        x,y=uv(w,h)
        # One continuous optical surface. No central mullion across the
        # courtyard window. The narrow edge profiles are physical sections.
        edge=np.minimum(np.minimum(x,1.-x)*w,np.minimum(y,1.-y)*h)
        stripe=x+.5*y*h/w
        glint=sm(.319,.342,stripe)*sm(.51,.46,stripe)*sm(.65,.0,y)
        lip=gauss((edge-2.)/1.5)
        rim=gauss(edge/16.)
        tint=mix((178.,223.,78.),(87.,158.,126.),sat(.72*rim+.17*y))
        tint=mix(tint,(247.,255.,232.),sat(lip*.8+.78*glint))
        alpha=density+rim*59.+lip*73.+glint*23.
        write_model_texture(name,np.dstack((tint,alpha)),clamp=True,plus={
            '$translucent':1,'$envmap':'greenline/gl_atrium','$envmaptint':'[.083 .097 .072]'})

def panel(m,mat,points,us=(0.,1.),vs=(1.,0.)):
    m.grid(mat,np.asarray(points,float),np.stack(np.meshgrid(us,vs),axis=-1))

def satin(m,verts,value,t=.5):
    u=value/255.
    panel(m,'pg_satin',verts,(u*.985,u),(t-.045,t+.045))

def solid(m,a,b,shade,t=.45):
    x,y,z=a
    u,v,w=b
    p=np.asarray([[qx,qy,qz] for qz in (z,w) for qy in (y,v) for qx in (x,u)])
    for index,f in (([0,1,4,5],1.),([2,0,6,4],.88),([1,3,5,7],.81),([3,2,7,6],.77),
                    ([2,3,0,1],.71),([4,5,6,7],1.11)):
        satin(m,p[index].reshape(2,2,3),min(253,shade*f),t)

def rim(m,w,h,opening):
    # Stepped powder-coated returns with an inset gasket and thin fired bevel.
    # Their outer edges fit inside the original aperture.
    l,b,r,t=opening
    def ring(frac,y):
        return np.array([[x,y,z] for x,z in [(l*frac,b*frac),(w-r*frac,b*frac),
                                                (w-r*frac,h-t*frac),(l*frac,h-t*frac)]])
    outline=[(0.,-.13),(.092,-.44),(.64,-.44),(.82,-.09),(.82,.93),(1.,1.04),(1.,2.8)]
    profile=[180,218,244,183,165,155]
    for j,value in enumerate(profile):
        a,bound=ring(*outline[j]),ring(*outline[j+1])
        for k,light in enumerate((1.04,.997,.93,.97)):
            line=[k,(k+1)%4]
            satin(m,[a[line],bound[line]],min(252.,value*light))
    for k in range(4):
        line=[k,(k+1)%4]
        satin(m,[ring(0,-.13)[line],ring(0,.71)[line]],169)

def leaf_grid(m,cast,mat,verts,uv):
    v=np.asarray(verts)
    assert np.all(v.min(axis=(0,1))>=[SIDE+.15,3.,SILL]) and np.all(v.max(axis=(0,1))<=[56-SIDE-.15,D-.2,HEAD-.2])
    for a,b in zip(v,v[1:]):
        for j in range(len(a)-1):
            cast.append(np.array([a[j],a[j+1],b[j+1],b[j]]))
    m.grid(mat,v,uv)

def planting(m,cast,seed=599,stems=None,branches=None):
    # One cluster with individual, folded leaves. Each joint has a narrow
    # band at the lower end and a tapered stalk up to the next node.
    rng=random.Random(seed)
    stems=stems or ((18.,28.,-3.1,62.,.88,4),(24.,33.,1.9,82.,1.22,5),
                    (31.5,26.,3.8,45.,.74,3))
    branches=branches or BRANCHES
    for j,(x,y,lean,ht,rad,nodes) in enumerate(stems):
        def stalk(t):
            return np.array([x+t*lean+.58*math.sin(5.5*t),y+1.4*t,16.+t*ht])
        angles=np.linspace(0,math.tau,10)+2.50
        loop=np.column_stack([np.cos(angles),np.sin(angles),np.zeros_like(angles)])
        for k in range(nodes):
            r=rad*(1.-.53*k/nodes)
            v=np.stack([stalk((k+f)/nodes)+loop*(r*scale)
                        for f,scale in ((0,1.08),(.092,1.11),(.18,.95),(1.,.89))])
            row=(2,4,3)[j]
            uv=np.stack(np.meshgrid(np.linspace(.017,.983,len(angles)),
                        (row+np.array((.975,.835,.682,.04)))/8),-1)
            leaf_grid(m,cast,'gd_culm',v,uv)
        # Side shoots are deliberately separated, leaving open space
        # against the pearl lining when viewed down the long approach.
        for branch in [q for q in branches if q[0]==j]:
            _,joint,sx,sy,dz,count=branch
            origin=stalk(joint/nodes)
            reach=np.array([sx,sy,dz])
            def shoot(t):
                return origin+reach*t+Z*2.35*4*t*(1.-t)
            v=np.array([[shoot(t)+q*Z*.18*(1.-.77*t) for q in (-1,1)]
                        for t in np.linspace(0,1,5)])
            leaf_grid(m,cast,'gd_culm',v,np.stack(np.meshgrid([.21,.34],np.linspace(.44,.38,5)),-1))
            for q in range(count):
                pos=shoot((q+.8)/(count+.55))
                tilt=rng.uniform(.44,1.06)*(-1)**q-.36
                length=rng.uniform(6.6,10.6)
                direction=math.copysign(1.,sx)
                span=np.array([direction*length*math.cos(tilt),rng.uniform(-4.,4.),length*math.sin(tilt)])
                across=np.array([-math.sin(tilt),rng.uniform(-.63,.65),direction*math.cos(tilt)])
                t=np.array([0.,.31,.61,.85,1.])
                center=pos+t[:,None]*span+Z*(rng.uniform(1.,2.)*4*t*(1.-t))[:,None]
                thick=length*rng.uniform(.081,.134)*np.array([.055,1.,.77,.35,.043])
                v=center[:,None,:]+thick[:,None,None]*np.array([-across,-Y*.34,across])
                if v[:,:,0].min()<SIDE+.4 or v[:,:,0].max()>56-SIDE-.4 or v[:,:,2].max()>HEAD-.4:
                    continue
                # Direct light reaches the outer tips, while the paired
                # bases remain dark where they overlap other foliage.
                tone=rng.choice((1,2,2,3,3,4,5))
                if q==0:
                    tone=max(0,tone-2)
                elif q==count-1 and origin[2]>57.:
                    tone=min(6,tone+1)
                uv=np.stack(np.meshgrid([.015,.5,.985],(tone+.955-.91*t)/8.),axis=-1)
                leaf_grid(m,cast,'gd_blade',v,uv)

BRANCHES=(
    (0,2,-5.,-4.,3.,5),(0,3,7.,-4.,-1.,4),(0,4,-4.,1.,4.,5),
    (1,3,12.,3.,2.,6),(1,4,-8.,-3.,3.,5),(1,5,8.,1.,-2.,5),
    (2,2,8.,-3.,2.,4),(2,3,-8.,-4.,3.,5),
)

def lining(m):
    from textiles import uv, gauss, mix, write_model_texture, sm
    cast=[]
    planting(m,cast,stems=CASE_STEMS)
    # A fully enclosed case occupies only the 64-unit-deep original door
    # reveal. The fitted shell avoids any dependence on office PVS contents.
    for side in ('rear','west','east','floor','ceiling'):
        a,b=SIDE,56-SIDE
        front=2.8
        if side=='rear':
            pos=[[(x,D,z) for x in (a,b)] for z in (SILL,HEAD)]
            w,h=256,512
        elif side in ('west','east'):
            x=a if side=='west' else b
            pos=[[(x,y,z) for y in (front,D)] for z in (SILL,HEAD)]
            w,h=256,512
        else:
            z=SILL if side=='floor' else HEAD
            pos=[[(x,y,z) for x in (a,b)] for y in (front,D)]
            w,h=256,256
        u,v=uv(w,h)
        ax=(u-.5)*2.
        edge=gauss(np.minimum(u,1.-u)/.085)
        cap=gauss(np.minimum(v,1.-v)/.071)
        ao=1.-.118*edge-.127*cap-.062*gauss((1.-v)/.21)
        if side=='rear':
            # Cast the actual curved blades and stems onto a diffuse panel.
            silhouette=Image.new('L',(w,h))
            draw=ImageDraw.Draw(silhouette)
            for polygon in cast:
                x,y,z=polygon.T
                px=(x+.225*(D-y)-a)*w/(b-a)
                py=(HEAD-z+.47*(D-y))*h/(HEAD-SILL)
                draw.polygon(list(zip(px,py)),fill=255)
            def soft(sigma):
                return np.asarray(silhouette.filter(ImageFilter.GaussianBlur(sigma)),float)/255.
            ao*=1.-.132*soft(6.)-.097*soft(18.)
            face=mix((211.,226.,175.),(253.,254.,237.),gauss(ax/(.70+1.2*v))*gauss((v-.14)/.65))
            face+=gauss((v-.022)/.026)[...,None]*[15.,13.,8.]
            face=mix(face,(170.,205.,91.),.34*gauss((v-.949)/.21))
        elif side in ('west','east'):
            face=mix((161.,180.,161.),(216.,224.,203.),gauss((u-.56)/.44))
            face+=(18.*gauss((v-.08)/.41))[...,None]
            face=mix(face,(143.,176.,85.),gauss((v-.9)/.2)*.27)
        elif side=='ceiling':
            face=mix((190.,202.,188.),(255.,255.,246.),gauss(ax/.77)*gauss((v-.52)/.36))
        else:
            # Contact shadows and lime bounce at the foot of the ceramic planter.
            near=gauss(np.maximum(abs((u-.5)*(b-a))-16.,0.)/3.2)
            near*=gauss(np.maximum(abs((1.-v)*(D-front)+front-CASE_Y)-10.,0.)/3.)
            face=mix((177.,191.,165.),(225.,226.,200.),gauss((v-.83)/.25))
            ao*=1.-near*.46
        if side in ('rear','west','east'):
            # A matching lime return immediately under the overhead diffuser.
            band=sm(.021,.026,v)*sm(.081,.076,v)
            face=mix(face,(176.,213.,48.),band)
        mat='pg_'+side
        write_model_texture(mat,face*ao[...,None],clamp=True,plus={'$color2':'[1.13 1.15 1.06]'})
        panel(m,mat,pos)
    def plinth(dx,dy,low,high,tone):
        solid(m,(CASE_X-dx,CASE_Y-dy,low),(CASE_X+dx,CASE_Y+dy,high),tone,.54)
    plinth(14.9,8.9,SILL-.06,9.12,117)
    plinth(16.,10.,9.,15.52,215)
    plinth(16.22,10.22,15.46,16.18,237)
    plinth(15.38,9.38,16.10,16.31,97)
    # Light aggregate catches the rim shadow and has a tiny contact disk
    # around each insertion point, which stays visible in close-ups.
    u,v=uv(128,128)
    x=CASE_X+(u-.5)*30.32
    y=CASE_Y+(.5-v)*18.32
    d=np.minimum.reduce([np.hypot(x-a,y-b) for a,b,*_ in CASE_STEMS])
    bed=mix((85.,112.,29.),(146.,166.,71.),np.random.default_rng(42).random(u.shape))
    bed*=(1.-.41*gauss(d/2.13)-.23*gauss(d/5.))[...,None]
    write_model_texture('pg_seed2',bed,clamp=True)
    panel(m,'pg_seed2',[[(CASE_X+x,CASE_Y+y,16.36) for x in (-15.16,15.16)] for y in (-9.16,9.16)])

def check_openings(atlas):
    x,y,z=atlas.ct.T
    hole=(x>=2108)&(x<=2112)&(y>=448)&(y<=504)&(z>=592)&(z<=704)
    panes=(x==2456)&(y==268)&(z==704)
    intended=np.flatnonzero(hole|panes).tolist()
    hidden=json.loads((HERE/'hide.json').read_text())
    assert sorted(hidden)==intended,(set(hidden)^set(intended))
    for i in hidden:
        assert atlas.model[i]==0
        assert atlas.skins[i] in ('officedoor002','ibeam001b') or 'glasswindow001a_' in atlas.skins[i]
    assert set(int(i) for i in np.flatnonzero(panes))=={7448,9554}


def compile_private(m):
    from mesh import SRC
    stats=m.finish()
    cmd=[str(TF/'bin/x64/studiomdl.exe'),'-game',str(TEMP/'tf'),'-nop4',str(SRC/(m.name+'.qc'))]
    job=subprocess.run(cmd,cwd=SRC,capture_output=True,env=dict(os.environ,VPROJECT=str(TEMP/'tf')),
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    log=(job.stdout+job.stderr).decode('utf-8','replace')
    (SRC/(m.name+'.txt')).write_text(log)
    if job.returncode or 'ERROR:' in log:
        raise RuntimeError(log[-2400:])
    def lookup(key):
        for root in (TEMP/'tf',BASE/'garden/tf'):
            if (root/key).is_file():
                return root/key
        raise FileNotFoundError(key)
    rel='models/greenline/'+m.name+'.mdl'
    check_mdl(rel,lambda key:lookup(key).read_bytes(),lambda key:lookup(key).is_file())
    compiled=model(lookup(rel))
    assert np.isfinite(compiled).all() and len(compiled)
    print(m.name,stats['n'],'triangles,',len(compiled),'compiled',flush=True)
    return compiled


def build(stock):
    from mesh import Mesh
    import court
    materials()
    atlas=Atlas(stock)
    check_openings(atlas)
    items=[]
    casters=[]
    for name,p,yaw,w,h in (OFFICE,OUTLOOK):
        class Fitted(Mesh):
            def grid(self,mat,points,uv,*args,**kwargs):
                super().grid(mat,np.asarray(points)+[-w*.5,4.,-h*.5],uv,*args,**kwargs)
        m=Fitted(name)
        pane=Fitted(name+'_pane')
        office=name=='pg_niche'
        border=(SIDE,SILL,SIDE,h-HEAD) if office else (1.45,1.8,1.45,1.45)
        rim(m,w,h,border)
        l,b,r,t=border
        panel(pane,'pg_silk' if office else 'pg_clear',
              [[(x,1.25,z) for x in (l-.09,w-r+.09)] for z in (b-.09,h-t+.09)])
        if office:
            lining(m)
        else:
            court.geometry(m,panel,solid)
        world=[]
        for piece in (m,pane):
            vertices=compile_private(piece)
            posed=place(vertices,p,[0,yaw,0])
            if piece is m:
                casters.extend((posed,posed*[-1.,-1.,1.]))
            g=posed.reshape(-1,3)
            world.append(g)
            # All surfaces remain within the original wall recess. The only
            # relief in front of the hull is the 0.44-unit satin trim.
            x,y,z=g.T
            if office:
                assert x.min()>2049 and x.max()<2112.5
                assert y.min()>=447.99 and y.max()<=504.01
                assert z.min()>=591.99 and z.max()<=704.01
            elif piece is pane:
                assert y.min()>264 and y.max()<269
                assert x.min()>=2343.99 and x.max()<=2568.01
                assert z.min()>=647.99 and z.max()<=760.01
            else:
                outside=(y>256.01)
                assert np.all(g[outside]>=[2343.99,256.,647.99])
                assert np.all(g[outside]<=[2568.01,268.5,760.01])
                assert np.all(g[~outside]>=[2198.,-320.,637.8])
                assert np.all(g[~outside]<=[2590.,256.01,1232.])
        # The glass and opaque model share all leaves. Include the interior
        # as well as a few units of the adjacent hallway in these PVS bounds.
        combined=np.concatenate(world+[np.array([p])])
        lo=np.floor(combined.min(axis=0)-p-.5)
        hi=np.ceil(combined.max(axis=0)-p+.5)
        for side in (-1,1):
            box=np.sort((np.stack((lo,hi))+p)*[side,side,1.],axis=0)
            leaves=prop_leaves(stock,*box)
            assert leaves
            print(name,side,'leaves',len(leaves))
        for piece in (m,pane):
            items.append([piece.name,p,[0,yaw,0],lo.tolist(),hi.tolist()])
    for path in (TEMP/'tf/materials/models/greenline').glob('pg_*.vtf'):
        check_vtf(path.read_bytes(),path.name)
    for path in (TEMP/'tf').rglob('pg_*'):
        # Ignore stale outputs from the old two pots and the timber screen.
        if path.stem in ('pg_seed0','pg_seed1','pg_oak'):continue
        if path.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx'):continue
        output=HERE/path.relative_to(TEMP)
        output.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(path,output)
    (HERE/'props.json').write_text(json.dumps(items,indent=2)+'\n')
    np.save(HERE/'casters.npy',np.concatenate(casters).astype('f'))


if __name__=='__main__':
    (TEMP/'tf').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt',TEMP/'tf/gameinfo.txt')
    os.chdir(TEMP)
    source=TEMP.parent/'stock.bsp'
    build(VMap(source))
