"""Verify floor grille bounds and provide optional CPU projections of the assembled wells."""
from pathlib import Path
import sys
import struct
import json
import numpy as np
from PIL import Image,ImageDraw
from source_map import VMap
from props import prop_leaves, PROP
HERE=Path(__file__).parent.resolve()
assert Path.cwd()==HERE
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parent/'garden')]
from build import BOUNDARIES,normals
from validation.assets import check_mdl,check_vtf,world_box
from room import Atlas

def audit():
    v=VMap();s=Atlas(v)
    ids=np.flatnonzero(s.zone&(s.skins=='metalgrate013a2'))
    assert len(ids)==16
    for f in Path('tf/materials/models/greenline').glob('mw_*.vtf'):
        check_vtf(f.read_bytes(),f.name)
    bounds=[]
    for name,o,a,lo,hi in json.loads(Path('props.json').read_text()):
        path=f'models/greenline/{name}.mdl'
        skins,local=check_mdl(path,lambda x:Path('tf',x).read_bytes(),lambda x:Path('tf',x).is_file())
        low,high=world_box(local,np.array(o+a))
        assert np.all(low>=np.array(o)+lo) and np.all(high<=np.array(o)+hi)
        assert low[2]>=465. and high[2]<480.25
        vvd=Path('tf',path[:-4]+'.vvd').read_bytes()
        count=struct.unpack_from('<I',vvd,16)[0]
        offset=struct.unpack_from('<I',vvd,56)[0]
        data=np.frombuffer(vvd,'<f4',12*count,offset).reshape(-1,12)
        assert np.isfinite(data[:,4:]).all()
        xyz=data[:,[5,4,6]]*[1.,-1.,1.]+o
        assert np.all((xyz>=low-.04)&(xyz<=high+.04))
        poly=BOUNDARIES[name[3:]]
        norm=normals(poly)
        edge=(xyz[:,:2]@norm.T)-(poly*norm).sum(1)
        assert edge.min()>.085,(name,edge.min())
        assert np.min(xyz[:,2])>464.
        for side in (-1,1):
            t=np.array([side,side,1])
            l=np.minimum(low*t,high*t);h=np.maximum(low*t,high*t)
            assert len(prop_leaves(v,l,h))>0,name
            open_pts=np.concatenate([s.xyz[i][:,:2]*side for i in ids if s.side[i]==side and s.ct[i,2]==480])
            err=np.linalg.norm(poly[:,None,:]-open_pts[None,:,:],axis=2).min(1)
            assert err.max()<.001,(side,name,err)
        print(name,count,'vertices; tightest wall clearance',round(float(edge.min()),3),
               'z',low[2].round(3),'..',high[2].round(3))
    print('All six original openings matched within .001 HU')

def verify_bsp(filename):
    v=VMap(Path(filename))
    names,data=v.parse_props()[1],v.parse_props()[-1]
    all_props=[PROP.unpack_from(data,i) for i in range(0,len(data),PROP.size)]
    for p in Path('tf').rglob('*'):
        if p.is_file() and p.name.startswith('mw_'):assert v.zip.read(p.relative_to('tf').as_posix())==p.read_bytes()
    for name,o,a,_,_ in json.loads(Path('props.json').read_text()):
        matches=[row for row in all_props if names[row[6]]=='models/greenline/'+name+'.mdl']
        assert len(matches)==2
        for sign in (-1,1):
            row=next(row for row in matches if np.allclose(row[:3],np.array(o)*[sign,sign,1]))
            assert row[9]==0 and row[8]>0 and row[4]==-90.*sign
    orig=VMap()
    ids=np.flatnonzero(np.char.endswith(orig.mats,'metalgrate013a2')&(abs(np.array([orig.poly(i)[0,0] for i in range(len(orig.faces))]))>3000))
    assert len(ids)==16 and all(v.mats[i]=='greenline/gl_void' for i in ids),[(i,v.mats[i]) for i in ids]
    print('Packed meshes, coverage and collision tests passed.')

def clip(p,cam,yaw,elev,f,x0,y0,w,h):
    a,b=np.deg2rad((yaw,elev))
    front=np.array([np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),-np.sin(b)])
    right=np.array([np.sin(a),-np.cos(a),0])
    up=np.cross(right,front)
    for plane,d0 in [(front,1.),(right*f+front*x0,0),(-right*f+front*(w-x0),0),
                     (-up*f+front*y0,0),(up*f+front*(h-y0),0)]:
        if not len(p):return p
        d=(p[:,:,:3]-cam)@plane-d0
        pos=d>0.
        inside=pos.all(1)
        mixed=np.flatnonzero(pos.any(1)&~inside)
        if not len(mixed):p=p[inside];continue
        new=[]
        for k in mixed:
            nodes=[]
            for i in range(3):
                curr=p[k,i];prev=p[k,i-1]
                if pos[k,i]!=pos[k,i-1]:
                    t=d[k,i-1]/(d[k,i-1]-d[k,i])
                    nodes.append(prev+t*(curr-prev))
                if pos[k,i]:nodes.append(curr)
            for j in range(2,len(nodes)):new.append([nodes[0],nodes[j-1],nodes[j]])
        p=np.concatenate([p[inside],np.asarray(new,dtype='f')])
    return p

def fragment(d):
    # Slender projected rails are cheaper to scan if chopped along the two long sides.
    out=[]
    while len(d):
        sz=np.ptp(d[:,:,:2],axis=1)
        large=(sz.prod(axis=-1)>9000)&(np.amax(sz,axis=-1)>130)
        out.append(d[~large])
        if not large.any():break
        q=d[large]
        lengths=np.sum((np.roll(q,-1,axis=1)[:,:,:2]-q[:,:,:2])**2,axis=-1)
        k=lengths.argmax(1)
        a,b,c=(q[np.arange(len(q)),(k+i)%3] for i in range(3))
        m=.5*(a+b)
        d=np.concatenate((np.stack((a,m,c),1),np.stack((m,b,c),1)))
    return np.concatenate(out)
def render(bed,cam,yaw,elev,f,x0,y0,w,h,ss=2,key=''):
    import preview
    depth=np.zeros((h*ss,w*ss),'f')
    buf=np.zeros((h*ss,w*ss,3),dtype='u1')
    buf[:]=[34,46,24]
    front_depth=None
    for root in (HERE.parent/'understory',HERE):
        if root==HERE:front_depth=depth.copy()
        for name,o,a,lo,hi in json.loads((root/'props.json').read_text()):
            if bed not in name:continue
            src=(root/'stems'/(name+'.smd')).read_text().split('triangles\n')[1].splitlines()
            mats={}
            for i in range(0,len(src)-1,4):mats.setdefault(src[i],[]).extend(src[i+1:i+4])
            for mat,rows in mats.items():
                p=np.fromstring('\n'.join(rows),sep=' ',dtype='f').reshape(-1,3,9)
                p[:,:,:3]=p[:,:,1:4].copy()+np.array(o)
                p[:,:,3]=p[:,:,7]
                p[:,:,4]=1.-p[:,:,8]
                p=clip(p[:,:,:5],cam,yaw,elev,f,x0,y0,w,h)
                if not len(p):continue
                d=preview.project(p,cam,yaw,elev,f*ss,x0*ss,y0*ss)
                src_vtf=(root/'tf/materials/models/greenline'/(mat+'.vtf')).read_bytes()
                tw,th=struct.unpack_from('<HH',src_vtf,16)
                tex=np.frombuffer(src_vtf,dtype='u1')[-tw*th*3:].reshape(th,tw,3)
                preview.draw(buf,depth,tex,fragment(d))
    ce,cy=np.deg2rad([elev,yaw])
    co,si=np.cos(cy),np.sin(cy)
    right=np.array([si,-co,0])
    forward=np.array([co*np.cos(ce),si*np.cos(ce),-np.sin(ce)])
    up=np.cross(right,forward)
    u,v=np.meshgrid((np.arange(w*ss,dtype='f')+.5)/ss,(np.arange(h*ss,dtype='f')+.5)/ss)
    rays=(forward.astype('f')[None,None,:]+((u-x0)/f)[...,None]*right.astype('f')-((v-y0)/f)[...,None]*up.astype('f'))
    hit=np.array(cam,dtype='f')+rays*((480.-cam[2])/np.minimum(-.0001,rays[:,:,2]))[...,None]
    x,y,z=hit.transpose(2,0,1)
    if bed=='center':
        inside=(x>=3048)&(x<=3192)&(y>=1208)&(y<=1352)
    else:
        if bed=='north':y=2560.-y
        inside=(x>=3208)&(x<=3576)&(y>=744)&(y<=984)&(y+abs(x-3392.)<=1080)
    buf[~inside]=[234,230,224]
    print(key,'visible garden',round(100*np.mean((depth==front_depth)[inside]),1),'%',
          'median RGB',np.median(buf[inside],axis=0).astype(int))
    out=Image.fromarray(buf).resize((w,h),Image.Resampling.LANCZOS)
    out.save('stems/'+bed+key+'.png')
if __name__=='__main__':
    audit()
    if '--packed' in sys.argv:verify_bsp(sys.argv[sys.argv.index('--packed')+1])
    if '--render' in sys.argv:
        render('south',(2920,848,644),36.,.96,630.,-125.,-143.,780,350,2,key='_entrance')
        render('south',(3280,912,548.03),-15.,50.,375.,500.,281.,1000,562,1,key='_near')
        render('center',(3080,1308,548.03),-26.,64.,375.,500.,281.,1000,562,1,key='_near')
        render('center',(2920,848,644),36.,.96,630.,550.,-155.,380,225,2,key='_entrance')

