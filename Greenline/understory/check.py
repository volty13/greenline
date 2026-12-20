"""Independent compiled-model checks and an optional offline under-grate proof."""
from pathlib import Path
import sys
import json
import re
import struct
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).parent.resolve().parent))
from validation.assets import check_mdl,check_vtf,world_box
from props import prop_leaves, PROP
from source_map import VMap
from room import Atlas

def audit():
    v=VMap()
    s=Atlas(v)
    for f in Path('tf/materials/models/greenline').glob('us_*.vtf'):
        check_vtf(f.read_bytes(),f.name)
    bounds=[]
    for name,o,a,lo,hi in json.loads(Path('props.json').read_text()):
        path=f'models/greenline/{name}.mdl'
        skins,local=check_mdl(path,lambda x:Path('tf',x).read_bytes(),lambda x:Path('tf',x).is_file())
        low,high=world_box(local,np.array(o+a))
        assert np.all(low>=np.array(o)+lo) and np.all(high<=np.array(o)+hi)
        assert low[2]>=336.5 and high[2]<463.99
        vvd=Path('tf',path[:-4]+'.vvd').read_bytes()
        count=struct.unpack_from('<I',vvd,16)[0]
        offset=struct.unpack_from('<I',vvd,56)[0]
        data=np.frombuffer(vvd,'<f4',12*count,offset).reshape(-1,12)
        assert np.isfinite(data[:,4:]).all()
        xyz=data[:,[5,4,6]]*[1.,-1.,1.]+o
        assert np.all((xyz>=low-.04)&(xyz<=high+.04))
        assert np.all((xyz[:,0]>=3009)&(xyz[:,0]<=3647)&(xyz[:,1]>=657)&(xyz[:,1]<=1903))
        assert np.all((np.abs(xyz[:,1]-1280)>160.)|(xyz[:,0]<=3327.))
        for side in (-1,1):
            t=np.array([side,side,1])
            l=np.minimum(low*t,high*t);h=np.maximum(low*t,high*t)
            assert len(prop_leaves(v,l,h))>0,name
            intruders=np.flatnonzero(s.world&(s.side==side)&(s.low<high).all(1)&(s.high>low).all(1))
            assert not len(intruders),(name,side,intruders)
        bounds.append(np.vstack([low,high]))
        print(name,count,'vertices; z',low[2].round(2),'..',high[2].round(2))
    print('Minimum grate clearance:',468.-np.max(np.array(bounds)[:,1,2]))
    print('No solid or movable models.')
    placements=json.loads(Path('props.json').read_text())
    # For all top grates, every point perpendicular to the grating must land in
    # a continuous planter, even over the seam of the centre opening.
    for zone,faces in [('center',[6288,7020]),('south',[6658]),('north',[6303])]:
        bed=next(row for row in placements if row[0]=='us_'+zone+'_plinth')
        xyz=np.concatenate([v.poly(i) for i in faces])
        margin=np.minimum(xyz[:,:2]-np.array(bed[1][:2])-bed[3][:2],
                          np.array(bed[1][:2])+bed[4][:2]-xyz[:,:2]).min()-1
        assert margin>32.,zone
        print(zone,'minimum planter margin',round(float(margin),2))

def audit_packed(path):
    """Verify every asset and all 82 targeted prop slots in the integrated BSP."""
    m=VMap(Path(path))
    version,names,leaves,count,data=m.parse_props()
    assert version==10
    rows=[PROP.unpack_from(data,PROP.size*i) for i in range(count)]
    for p in Path('tf').rglob('*'):
        if p.is_file() and p.name.startswith('us_'):
            key=p.relative_to('tf').as_posix()
            assert m.zip.read(key)==p.read_bytes(),key
    gone=json.loads(Path('hide.json').read_text())
    for i in gone:
        assert rows[i][9]==0 and names[rows[i][6]]=='models/greenline/sp_blank.mdl',i
    for name,o,a,lo,hi in json.loads(Path('props.json').read_text()):
        targets=[r for r in rows if names[r[6]]=='models/greenline/'+name+'.mdl']
        assert len(targets)==2,(name,len(targets))
        for side in (-1,1):
            pt=np.array(o)*[side,side,1]
            row=next(r for r in targets if np.allclose(r[:3],pt))
            assert row[9]==0 and row[8]>0 and row[4]==side*-90.,(name,row)
    print('Packed underfloor beds match the six compiled models, twelve placements and',len(gone),'retired instances.')

def clip(p,cam,yaw,elev):
    a,b=np.deg2rad((yaw,elev))
    f=np.array([np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),-np.sin(b)])
    d=(p[:,:,:3]-cam)@f-1.
    pos=d>0.
    inside=pos.all(1)
    mixed=np.flatnonzero(pos.any(1)&~inside)
    if not len(mixed):return p[inside]
    new=[]
    for k in mixed:
        nodes=[]
        for i in range(3):
            curr=p[k,i]
            prev=p[k,i-1]
            if pos[k,i]!=pos[k,i-1]:
                t=d[k,i-1]/(d[k,i-1]-d[k,i])
                nodes.append(prev+t*(curr-prev))
            if pos[k,i]:nodes.append(curr)
        for j in range(2,len(nodes)):new.append([nodes[0],nodes[j-1],nodes[j]])
    return np.concatenate([p[inside],np.asarray(new,dtype='f')])

def render(bed,cam,yaw,elev,f,x0,y0,w,h,ss=2,show=True,key=''):
    # Use the same triangle rasterizer as Greenline/garden to compare proportions.
    sys.path.insert(0,str(Path.cwd().parent/'garden'))
    import preview
    depth=np.zeros((h*ss,w*ss),'f')
    buf=np.zeros((h*ss,w*ss,3),dtype='u1')
    buf[:]=[34,46,24]
    for name,o,a,lo,hi in json.loads(Path('props.json').read_text()):
        if bed not in name:continue
        src=Path('stems',name+'.smd').read_text().split('triangles\n')[1].splitlines()
        mats={}
        for i in range(0,len(src)-1,4):
            mats.setdefault(src[i],[]).extend(src[i+1:i+4])
        for mat,rows in mats.items():
            p=np.fromstring('\n'.join(rows),sep=' ',dtype='f').reshape(-1,3,9)
            p[:,:,:3]=p[:,:,1:4].copy()+np.array(o)
            p[:,:,3]=p[:,:,7]
            p[:,:,4]=1.-p[:,:,8]
            p=clip(p[:,:,:5],cam,yaw,elev)
            if not len(p):continue
            d=preview.project(p,cam,yaw,elev,f*ss,x0*ss,y0*ss)
            tex=preview.texture(mat)
            preview.draw(buf,depth,tex,d[(d[:,:,2]>0).all(axis=1)])
    if show:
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
        data=Path('../shell/tf/materials/greenline/gl_grate.vtf').read_bytes()
        tx,ty=struct.unpack_from('<HH',data,16)
        grate=np.frombuffer(data[-tx*ty*4:],dtype='u1').reshape(ty,tx,4)
        g=grate[(y%64*(ty/64)).astype(int)%ty,(x%64*(tx/64)).astype(int)%tx]
        take=g[:,:,3]>65
        buf[take]=np.minimum(g[take,:3].astype('f')*1.35,255.)
        buf[~inside]=[234,230,224]
    out=Image.fromarray(buf).resize((w,h),Image.Resampling.LANCZOS)
    out.save('stems/'+bed+key+'.png')
if __name__=='__main__':
    audit()
    if '--packed' in sys.argv:audit_packed(sys.argv[sys.argv.index('--packed')+1])
    if '--render' in sys.argv:
        render('south',(3392,863,773),0,90,600,392,300,800,600,2,key='_plan')
        render('south',(2920,848,644),36,.96,627,-118,-138,830,350,2,key='_entrance')
        render('center',(3120,1280,691),0,90,520,280,280,560,560,2,key='_plan')
        render('south',(3053,854,640),0.,30.,680,470,275,960,550,2,False,key='_bare')

