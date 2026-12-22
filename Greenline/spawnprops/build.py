"""Fit the furnishings in the three spawn interiors on Greenline Process.

Run kit/python-portable/python.exe -B spawnprops/build.py from Greenline.
Only non-solid decorations may be retired. Each original solid keeps its
model and prop record, with a separate non-solid finish at its original pose.
"""
import ctypes
import json
import os
from pathlib import Path
import shutil
import sys

if sys.platform=='win32':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/p) for p in ('kit','survey','passprops','')]
from props import VMap, PROP, prop_leaves
from validation.assets import check_mdl,world_box


def load_builders():
    # mesh.py uses its current directory as the isolated compile root.
    os.chdir(HERE)
    global Finish,WHITE,LEAF,STEEL,SEAL,ALLOY,PEARL,LENS,LINER
    global smd, panel, block, rounded, compile_one, hvac, finish
    import finish, hvac
    from finish import Finish,WHITE,LEAF,STEEL,SEAL,ALLOY,PEARL,LENS,LINER
    from fittings import smd,panel,block
    from booth import rounded
    from mesh import compile_one


def shell(m,paint,w,h,r,profile,cx=0.,cy=0.,cap=True):
    """Extrude a rounded plate, shading the shoulder and lower contact edge."""
    sections=[]
    lights=[]
    for z,amount,light in profile:
        p,n=rounded(cx-w+amount,cx+w-amount,cy-h+amount,cy+h-amount,max(.07,r-amount))
        sections.append(np.c_[p,np.full(len(p),z)])
        lights.append(light*(.95+.063*n[:,0]-.028*n[:,1]))
    m.panel(paint,sections,np.asarray(lights),True)
    if cap:
        for i in (0,-1):
            p=sections[i]
            center=np.array([cx,cy,p[0,2]])
            m.panel(paint,[p,center+.0002*(p-center)],profile[i][2],True)


def bench(short):
    """Fitted runners, flared pedestals, and porcelain boards with small reveals."""
    m=Finish('bench_short' if short else 'bench')
    width=44 if short else 80
    for x in ([-38.1,37.82] if short else [-74.1,-.03,73.82]):
        shell(m,STEEL,2.4,6.,.94,[(-.19,0,.26),(.44,0,.43),(1.4,.09,.63)],x)
        m.box(ALLOY,[x-2.06,-5.7,.78],[x+2.06,5.84,1.82],.95)
        # Leave open space under the seat on both sides of each steel foot.
        contours=[]
        for z,r in [(1.19,2.43),(2.6,2.12),(18.93,5.7),(19.56,6.12),(21.72,11.72)]:
            p,n=rounded(x-1.42,x+1.42,-r,r,.36)
            contours.append(np.c_[p,np.full(len(p),z)])
        shade=np.array([.76,.94,1.,.76,.58])[:,None]
        m.panel(WHITE,contours,shade*(.57+.07*n[:,0]-.06*n[:,1]),True)
        m.box(PEARL,[x-2.33,-11.64,21.02],[x+2.33,11.72,22.17],.9)
        m.caster([x-2.2,-5.8,0],[x+2.2,5.8,22.2])
    shell(m,ALLOY,width+.52,11.91,1.04,[(21.54,.27,.39),(21.84,.01,.58),
          (23.93,0,.62),(24.46,.05,.69),(24.53,.1,.59)])
    for y in [-7.87,0.,7.87]:
        shell(m,WHITE,width+.45,3.83,.8,[(23.9,.05,.43),(24.64,0,.59),
             (24.92,.1,.72),(25.12,.34,.78)],cy=y+.05)
    m.caster([-width,-11.75,21.53],[width,11.75,25.12])
    return m


def display(m,x,cy,cz,w):
    h=w*.25
    p=[[(x,y,z) for y in (cy-w/2,cy+w/2)] for z in (cz+h/2,cz-h/2)]
    uv=[[(u,v) for u in (.004,.996)] for v in (.01,.99)]
    m.grid('psx_standby',smd(p),uv)


def terminal():
    m=panel(False)
    m.name='psx_monitor'
    block(m,2.67,3.31,-19.2,19.2,70.5,83.,151,.22)
    block(m,3.17,3.57,-18.48,18.48,71.5,82.,80,.1)
    display(m,3.72,0.,76.75,35.)
    m.shadow=[]
    return m


def uniform():
    """Bank of six uniform doors. The top rail wraps around both end hooks."""
    m=Finish('uniform')
    m.box(STEEL,[-13.65,-89.45,-.21],[24.69,89.45,101.38],.94,True)
    m.box(ALLOY,[24.04,-89.59,2.52],[25.67,89.59,97.72],.89)
    m.box(PEARL,[-13.82,-89.67,97.68],[25.4,89.67,101.58])
    m.box(ALLOY,[-13.7,-89.54,.21],[24.95,89.54,3.13],.89)
    # Keep a fixed headrail for the display so it doesn't bridge moving doors.
    block(m,25.33,26.36,-89.46,89.46,60.09,81.79,187,.38)
    for i,y in enumerate(np.arange(-73.75,74,29.5)):
        block(m,24.56,25.92,y-14.52,y+14.52,3.05,59.68,213,.38)
        block(m,24.73,25.96,y-14.52,y+14.52,82.19,97.42,213,.35)
        for h in [9.,11.1,13.2]:
            block(m,25.83,26.14,y-8.6,y+8.6,h,h+.77,106,.07)
        sgn=1. if i%2==0 else -1.
        y+=sgn*10.
        block(m,25.76,26.38,y-1.67,y+1.67,40.,53.,92,.17)
        block(m,26.27,26.94,y-.85,y+.85,40.9,49.57,172,.17)
        m.box(LEAF,[26.24,y-.76,50.69],[26.54,y+.76,52.18],1.22)
    # Keep the end hooks and the raised stock profile. Carry the display
    # housing across the matching door pairs, centred on the six-door bank.
    m.box(ALLOY,[-3.47,-103.56,69.76],[22.08,-89.37,87.89],.93,True)
    m.box(WHITE,[21.6,-103.87,70.62],[23.25,-89.68,86.99])
    m.box(ALLOY,[-3.6,89.17,78.33],[17.74,94.08,87.95])
    m.box(PEARL,[16.54,88.4,78.57],[18.2,94.28,87.24])
    block(m,23.41,30.43,-69.85,69.85,61.94,79.94,198,.56)
    block(m,30.33,30.89,-23.58,23.58,64.14,77.74,75,.22)
    display(m,31.04,0.,70.94,45.3)
    return m


def water():
    """Filtered water dispenser with a waist-high refill tap facing -Y."""
    m=Finish('water')
    m.box(STEEL,[-7.87,-8.32,.1],[8.06,6.98,5.13],.89)
    m.box(WHITE,[-7.78,-8.94,4.19],[8.11,7.53,43.85],1.,True)
    m.box(PEARL,[-7.82,-9.41,28.83],[8.22,7.61,44.22],.97)
    m.box(STEEL,[-5.58,-9.72,30.43],[5.87,-9.27,41.28])
    m.box(ALLOY,[-5.94,-10.51,29.79],[6.24,-9.06,30.93])
    m.box(WHITE,[-3.14,-10.61,39.14],[3.42,-9.52,41.5])
    m.box(LEAF,[-1.95,-10.78,39.74],[1.95,-10.46,40.78],1.3)
    m.box(STEEL,[-1.,-10.14,38.16],[1.,-9.62,39.56])
    m.box(ALLOY,[-9.56,-9.93,43.75],[9.46,8.78,50.09],1.,True)
    origin=[-.48,-.93,0.]
    m.turned(WHITE,origin,[(49.,.04,.7),(49.,12.43,.79),(50.,12.68,.93),
             (52.1,12.77,1.1),(53.,12.69,1.),(77.,12.86,1.08),(78.8,13.21,1.1),
             (80.41,13.25,1.13),(81.61,12.3,1.15),(83.13,11.83,1.19),(83.19,.04,1.21)],
             n=32,cast=True)
    m.turned(ALLOY,origin,[(51.41,12.95,.87),(52.51,12.98,1.06)],n=32)
    m.turned(LEAF,origin,[(56.1,12.88,.83),(58.75,12.91,1.06)],n=32)
    return m


def cart():
    """Low service dock and white angled handle around the bucket and mop."""
    m=Finish('cart')
    m.box(STEEL,[5.,-16.12,-1.23],[24.11,7.62,3.58],.94,True)
    m.box(WHITE,[2.12,-16.29,1.88],[24.36,7.82,4.19])
    m.box(PEARL,[2.77,-11.25,3.82],[17.82,3.37,6.77])
    origin=[-2.95,-3.56,0.]
    m.turned(WHITE,origin,[(-.29,.1,.61),(-.29,11.53,.69),(.46,11.86,.8),
             (8.61,12.91,.91),(13.33,14.23,.99),(17.,14.4,1.01),
             (20.88,14.42,1.05),(23.81,13.35,1.11),(24.6,12.74,1.13),
             (24.68,.08,1.17)],n=32,cast=True)
    m.turned(ALLOY,origin,[(19.59,14.64,.88),(20.78,14.66,1.18)],n=32)
    m.turned(LEAF,origin,[(22.,14.25,.78),(23.05,13.92,.97)],n=32)
    axis=np.array([-.29786,-.07578,.95160])
    axis=axis/np.linalg.norm(axis)
    m.turned(WHITE,[9.85,-13.85,0.],[(2.,1.57,.82),(71.,1.54,1.12),
             (71.44,1.81,1.03),(83.97,1.81,1.06),(84.42,1.35,1.17),
             (84.49,.045,1.17)],n=16,axis=axis)
    return m


def dispatch(items,label):
    """Individually oriented equipment boxes on the short shelf at mid."""
    class Case(Finish):
        def grid(self,mat,p,uv,**kw):
            p=p[...,[1,0,2]]*[-1.,1.,1.]
            p=p@self.rotation.T+self.center
            super().grid(mat,smd(p),uv,**kw)
    m=Case(label)
    for cx,cy,z,yaw,w,h,top in items:
        m.rotation=Rotation.from_euler('z',yaw,degrees=True).as_matrix()
        m.center=np.array([cx,cy,z])
        m.box(PEARL,[-w,-h,0],[w,h,top])
        m.box(ALLOY,[-w-.09,-h-.11,top-2.74],[w+.09,h+.11,top-1.71],.93)
        m.box(WHITE,[-w-.14,-h-.17,top-1.86],[w+.14,h+.17,top+.11])
        for side in (-1,1):
            a,b=sorted([side*(w-.12),side*(w+.29)])
            m.box(STEEL,[a,-h*.4,top-4.46],[b,h*.4,top-2.97],.93)
        m.box(LEAF,[w+.16,-h*.29,top-4.2],[w+.41,h*.05,top-3.23])
        n=len(m.shadow)
        m.caster([-w,-h,0],[w,h,top])
        m.shadow[n:]=np.asarray(m.shadow[n:])@m.rotation.T+m.center
    return m


def plan(rec,names):
    entries={}
    def add(ids,expected,name,body=None):
        for i in ids:
            assert i not in entries and Path(names[rec[i][6]]).stem.startswith(expected),i
            entries[i]=(name,body)
    def fitted(ids,expected,m):
        m.name='psx_'+m.name.removeprefix('pc_')
        add(ids,expected,m.name,m)
    def proxy(*boxes):
        m=Finish('occluder')
        for a,b in boxes:m.caster(a,b)
        return m

    add([1107,1108,1109,1133,1134,1135],'spytech_roofbeam03','hide')
    add([619,621,651,653],'computer_industrial','sp_service',
        proxy(([-.04,-24.,0],[2.85,24.,112.])))
    screen=terminal()
    screen.shadow=proxy(([0,-24.,0],[3.25,24.,112.])).shadow
    add([620,652],'computer_industrial03',screen.name,screen)
    add([774,775,776,777,1131,1132],'terminal_chair','sp_taskseat',
        proxy(([-12.,-12.,18.],[13.,12.,24.]),([-15.,-11.,24.],[-9.,11.,48.]),
              ([-2.,-2.,1.],[2.,2.,18.])))
    for ids,kind in [([622,654,1120,1122],'straight_128_small'),
                     ([623,655],'corner_small'),([1121,1123],'straight_256_small')]:
        stem='vent_system_'+kind
        add(ids,stem,'pc_'+kind,hvac.duct(stem))
    fitted([618,656],'bench001a',bench(True))
    fitted([672,673,674,675],'bench001b',bench(False))
    fitted([1104,1124],'mop_and_bucket',cart())
    fitted([1105,1126],'uniform_locker',uniform())
    fitted([1106,1125],'watercooler',water())
    add([993,1081],'oildrum','pc_drum',finish.drum())
    fitted([509,994],'milk_crate',dispatch([
        (.14,.32,-.24,0.,19.46,17.57,28.07)],'bin'))
    fitted([510,995],'box_cluster02',dispatch([
        (-2.79,-10.97,-.21,2.25,9.97,10.48,29.05),
        (1.61,14.34,-.24,-6.75,9.68,12.57,10.37),
        (3.27,18.26,9.76,30.25,4.88,6.45,10.65)],'stack'))
    fitted([511,996],'box_cluster01',dispatch([
        (1.61,-20.51,-.22,2.,9.67,7.73,18.),
        (1.61,-4.92,-.27,-37.25,6.38,4.84,8.31),
        (-3.23,21.47,-.25,-.75,11.48,14.34,21.73)],'boxes'))
    return dict(sorted(entries.items()))


def build():
    # Read the unchanged Mid input every time. A previous corridor output
    # already contains our replacement slots, including the hidden beams.
    scene=VMap(ROOT/'build/cp_process_f12.bsp')
    ver,names,_,count,original=scene.parse_props()
    assert ver==10
    rec=list(PROP.iter_unpack(original))
    from passages import bamboo, screens
    import textiles
    textiles.MATROOT=HERE/'tf/materials'
    textiles.write_model_texture('psx_standby',bamboo.desk('psx_standby'),clamp=True,plus=screens.GAIN)
    entries=plan(rec,names)
    (HERE/'tf').mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'kit/gameinfo.txt',HERE/'tf/gameinfo.txt')
    bounds={}
    swaps={}
    unique=[]
    shadow=[]
    def get(f):
        for folder in (HERE,ROOT/'passprops'):
            path=folder/'tf'/f
            if path.is_file():return path.read_bytes()
        return scene.zip.read(f)
    def present(f):
        return (HERE/'tf'/f).is_file() or (ROOT/'passprops/tf'/f).is_file() or f in scene.zip.NameToInfo
    for i,(name,body) in entries.items():
        p=rec[i]
        if name=='hide':
            assert p[9]==0
            swaps[i]=name
            continue
        if name not in bounds:
            path='models/greenline/'+name+'.mdl'
            if name.startswith('psx_'):
                body.finish()
                compile_one(name)
            _,bounds[name]=check_mdl(path,get,present)
            print(name,bounds[name].round(2).tolist(),flush=True)
        angles=p[3:6]
        r=Rotation.from_euler('ZYX',[p[4],p[3],p[5]],degrees=True)
        position=np.array(p[:3])
        # Two contiguous ducts have the same sideline. Stagger one sleeve.
        if i in (622,654,1120,1122):position+=r.apply([.13,0,.12])
        lo,hi=world_box(bounds[name],[0,0,0,*angles])
        assert prop_leaves(scene,position+lo-.22,position+hi+.22)
        if p[9]==0:
            swaps[i]=name
        else:
            assert p[9]==6
            unique.append([name,position.tolist(),list(angles),(lo-.22).tolist(),(hi+.22).tolist()])
        shadow.extend(np.asarray(body.shadow)@r.as_matrix().T+position)

    Path('unique.json').write_text(json.dumps(unique,indent=2)+'\n')
    Path('replacements.json').write_text(json.dumps(swaps,indent=2)+'\n')
    tri=np.asarray(shadow,'<f4')
    assert tri.shape[1:]==(3,3) and np.isfinite(tri).all()
    assert np.min(np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1))>1.e-5
    np.save('casters.npy',tri)
    from assemble import prop_edits
    # Include the parent pack in this in-memory check for the shared
    # conduits and drums. Its decorations are also appended to this table.
    parents=ROOT/'passprops'
    parent_count=len(json.loads((parents/'unique.json').read_text()))
    if (parents/'props.json').exists():
        parent_count+=2*len(json.loads((parents/'props.json').read_text()))
    scene.gl,_=prop_edits(scene,['passprops','spawnprops'],swaps)
    _,newnames,_,total,data=scene.parse_props()
    assert count+parent_count+len(unique)==total
    for i,p in enumerate(PROP.iter_unpack(data)):
        if i>=count:
            assert p[9]==0
        elif i not in swaps:
            assert original[i*72:(i+1)*72]==data[i*72:(i+1)*72]
        else:
            assert rec[i][9]==p[9]==0 and rec[i][:6]==p[:6]
            assert Path(newnames[p[6]]).stem==('sp_blank' if swaps[i]=='hide' else swaps[i])
    print(len(unique),'fitted covers,',len(swaps),'non-solid substitutions,',len(tri),'caster triangles')


if __name__=='__main__':
    load_builders()
    build()
