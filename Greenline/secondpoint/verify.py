"""Offline receiver, graphic alignment, trigger and model checks for CP2.

Run paint.py to regenerate the numbered wall decals and cap finishes, then
run this module to validate the pack against the stock and passages maps.
This pack disables both high logos. The full yard build hides their frames
and backboards in yards.py. Only gate and tower numbers are projected.
The 02 and its team underline are part of each barrier finish.
"""
from pathlib import Path
import os
import json
import struct
import sys

for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from secondpoint import point
from room import Atlas,VMap
from assemble import prop_edits,mirror
from occlusion.fittings import model,place
from validation.assets import check_vtf


class Table:
    """Track only newly allocated overlay texinfos and their texture names."""
    def __init__(self,v):
        self.n=len(v.tid)
        self.names=list(v.names)
        self.info=[]
    def entry(self,k):
        name=point.specs()[k][0]
        if name not in self.names:self.names.append(name)
        return self.names.index(name)
    def put(self,raw):
        self.info.append(raw)
        return self.n+len(self.info)-1


def audit(base,s,keys):
    assert point.repainted()=={0,151,173,152,25,26}
    assert {86,88}<=point.retired()
    tx=Table(base)
    src=base.lumps[45]
    new=point.overlays(base,keys,tx)
    assert len(src)==len(new)
    records=[]
    for o in range(0,len(src),352):
        oid,ti,n=struct.unpack_from('<ihH',src,o)
        _,ti2,n2=struct.unpack_from('<ihH',new,o)
        old=str(base.names[base.tid[ti]])
        faces=struct.unpack_from(f'<{n&0x3fff}i',src,o+8)
        x,y,z=struct.unpack_from('<3f',src,o+328)
        if oid in point.retired():
            assert n2==n&0xc000 and ti==ti2
            assert src[o+8:o+352]==new[o+8:o+352]
            if oid in (86,88):
                assert faces==({86:1840,88:1799}[oid],)
            action='off'
        elif oid in point.repainted():
            assert n==n2 and n&0x3fff==1 and ti2>=tx.n
            assert src[o+8:o+280]==new[o+8:o+280]
            assert src[o+340:o+352]==new[o+340:o+352]
            raw=tx.info[ti2-tx.n]
            assert raw[:68]==base.lumps[6][ti*72:ti*72+68]
            action=tx.names[struct.unpack_from('<i',raw,68)[0]]
            face=faces[0]
            # Test all four corners at the actual adjusted center. The BLU
            # stencils carry a different source winding than the RED ones.
            ax,x0=struct.unpack_from('<2f',new,o+264)
            center=np.array(struct.unpack_from('<3f',new,o+328))
            normal=np.array(struct.unpack_from('<3f',new,o+340))
            assert np.allclose(normal,s.v.norm[face])
            quad=np.array(struct.unpack_from('<12f',new,o+280)).reshape(4,3)
            u=quad[:3,2]
            v=np.cross(normal,u)*(-1 if quad[3,2] else 1)
            corners=center+quad[:,:2]@np.array([u,v])
            assert np.all(corners>=s.lo[face]-.01) and np.all(corners<=s.hi[face]+.01)
            assert np.allclose(u*(x0-ax),np.cross([0,0,1],normal))
        else:
            assert src[o:o+352]==new[o:o+352]
            action='prior' if not n&0x3fff else 'unchanged'
            if n&0x3fff and abs(y)>1200:
                assert old.startswith('greenline/'),(oid,old,y)
        records.append([oid,old,action,[round(x),round(y),round(z)],faces])
    return records


def verify_bases(load):
    """Check all three base skins. Only the small centre lens may change colour."""
    from secondpoint import capture
    light='materials/'+capture.LIGHT+'.vtf'
    data=load(light)
    assert check_vtf(data,light)==(512,512,False)
    assert struct.unpack_from('<H',data,24)[0]==4 and data[56]==10
    assert struct.unpack_from('<I',data,52)[0]==2
    # Compare the four full-size lighting frames to their geometric sources.
    # This catches a swapped skylight, a stale shadow or a bad frame stride.
    shades=np.frombuffer(data,'u1')[-4*512*512*3:].reshape(4,512,512,3)
    for baked,expected in zip(shades,capture.lighting(),strict=True):
        assert np.array_equal(baked,expected),'Incorrect pad illumination'
    pixels=[]
    uv=(np.arange(1024, dtype='f')+.5)/1024
    radius=np.hypot(uv[None,:]-.499494,uv[:,None]-.517732)/.004738
    for suffix in ('','_red','_blue'):
        key='models/greenline/sq_capture'+suffix
        vmt=load('materials/models/props_gameplay/cap_point_base'+suffix+'.vmt').lower()
        assert vmt.decode('ascii').splitlines()==capture.material(key).lower().splitlines()
        path='materials/'+key+'.vtf'
        raw=load(path)
        assert check_vtf(raw,path)==(1024,1024,False)
        assert struct.unpack_from('<I',raw,52)[0]==0 and raw[56]==11
        img=np.frombuffer(raw,'u1')[-1024*1024*4:].reshape(1024,1024,4).astype('i2')
        pixels.append(img)
        r,g,b,glow=img.transpose(2,0,1)
        green=(g>r+15)&(g>b+75)
        assert green[(radius>70.5)&(radius<78.5)].all()
        white=((radius>26)&(radius<58))|((radius>83)&(radius<97))
        assert np.min(img[white,:3])>155 and np.ptp(img[white,:3],axis=1).max()<20
        assert np.median(img[white,:3])>190 and not green[white].any()
        # An even fill on the enamel prevents the stock vertex lighting
        # turning the top black at shallow angles. Keep the lamp brighter.
        assert np.ptp(glow[radius>19])==0 and 80<=glow[0,0]<210
        assert glow[radius<16].min()>=220
        assert np.ptp(img[radius<10,:3],axis=0).max()<36
    for skin in pixels[1:]:
        assert np.array_equal(skin[radius>19],pixels[0][radius>19])
    signal=np.stack([a[(radius>15)&(radius<16),:3].mean(0) for a in pixels])
    assert np.ptp(signal[0])<50
    assert signal[1,0]>signal[1,2]+100 and signal[2,2]>signal[2,0]+100


def blank_deck(raw,u,v):
    """Reject residual decals in the live or source floor beneath a dynamic pad."""
    w,h=struct.unpack_from('<HH',raw,16)
    assert 136<u<w-136 and 136<v<h-136
    rgb=np.frombuffer(raw,'u1')[-w*h*3:].reshape(h,w,3)
    patch=rgb[v-132:v+132,u-132:u+132]
    assert np.ptp(patch,axis=2).max()<32 and patch.mean()>128,'Unexpected mark below point'


def barrier(k,data,w,h):
    # Read the largest RGB888 mip and exclude the metal frame. Check that
    # only the olive stencil and short team rule colour the enamel.
    assert struct.unpack_from('<I',data,52)[0]==2
    pixels=np.ndarray((h,w,3),'u1',buffer=data,offset=len(data)-w*h*3)
    panel=pixels[276:748,220:804]
    if k=='sq_back':
        assert int(np.ptp(panel,axis=2).max())<30 and panel.mean(axis=2).min()>186,k
        return
    rule=(193,78,54) if k=='sq_front_red' else (51,125,166)
    assert np.all(pixels[658:665,408:616]==rule),k
    assert np.count_nonzero(np.all(panel==rule,axis=2))==208*7,k
    olive=panel[:,:,1].astype(int)-panel[:,:,2]>42
    y,x=olive.nonzero()
    assert 36000<len(y)<41000,k
    assert np.allclose(np.median(panel[olive],axis=0),[106,143,54],atol=1),k
    bounds=np.array([220+x.min(),276+y.min(),221+x.max(),277+y.max()])
    assert np.allclose(bounds,[344,376,680,616],atol=1),(k,bounds)
    assert np.count_nonzero(panel.mean(axis=2)<186)<42000,k


def verify(audit_dir=None):
    v=VMap(ROOT/'build/passages/stock.bsp')
    s=Atlas(v)
    b=VMap(ROOT/'build/passages/cp_process_f12.bsp')
    keys=point.select(s)
    specs=point.specs()
    assert len(specs)==13
    verify_bases(lambda name:(HERE/'tf'/name).read_bytes())
    blank_deck((HERE/'tf/materials/greenline/sq_pad.vtf').read_bytes(),1024,1024)
    assert not list((HERE/'tf/materials/greenline').glob('sq_home_*'))
    for k,(name,w,h,us,vs) in specs.items():
        file=HERE/'tf/materials'/name
        data=file.with_suffix('.vtf').read_bytes()
        check_vtf(data,name)
        assert struct.unpack_from('<HH',data,16)==(w,h)
        assert name in file.with_suffix('.vmt').read_text()
        if k in ('sq_front_red','sq_front_blu','sq_back'):
            barrier(k,data,w,h)
    for i,k in keys.items():
        assert v.mats[i]==b.mats[i] and not v.mats[i].startswith('tools')
        _,w,h,sw,sh=specs[k]
        axes=point.axes(s,i,k,sw,sh)
        assert np.isfinite(axes).all() and np.linalg.matrix_rank(axes[:,:3])==2
        uv=(s.xyz[i]-s.pivot[i])@axes[:,:3].T+axes[:,3]
        if k not in ('sq_shell','sq_edge','sq_under'):
            assert uv.min()>=-.05 and (uv.max(0)<=[w+.05,h+.05]).all(),(i,uv)
        if k=='sq_pad':
            folded=s.xyz[i]*s.flip[i]-point.ORIGIN
            assert np.allclose(uv,folded[:,:2]*[4.,-4.]+1024.,atol=.01)
    # Check that the trigger's six corners and the deck brush agree on both
    # sides. Paint uses x+y=248 and y=120 in the positive relative quadrant.
    for side,brush,deck in ((1,180,1267),(-1,177,1232)):
        ids=np.flatnonzero(s.model==brush)
        assert len(ids)==8 and all(i not in keys for i in ids)
        bottom=next(i for i in ids if s.nrm[i,2]<-.99)
        for i in (bottom,deck):
            p=s.xyz[i]*[side,side,1]-point.ORIGIN
            x,y,z=abs(p).T
            assert z.max()<.01 and max(abs(np.minimum(120-y,248-x-y)))<.02
            for dx,dy in ((248.,0.),(128.,120.),(128.,-120.)):
                for sign in (-1,1):
                    assert np.abs(p[:,:2]-[dx*sign,dy]).max(1).min()<.02
    changes={int(k):a for k,a in json.loads((HERE/'replacements.json').read_text()).items()}
    prop_edits(b,('secondpoint',),changes)
    triangles=[]
    for item in json.loads((HERE/'props.json').read_text()):
        for name,p,r,lo,hi in (item,mirror(item)):
            shape=model(ROOT/'passlights/tf/models/greenline'/f'{name}.mdl')
            triangles.append(place(shape,p,r))
    assert np.allclose(np.concatenate(triangles),np.load(HERE/'casters.npy',allow_pickle=False))
    status=audit(b,s,keys)
    if audit_dir is not None:
        audit_dir.mkdir(exist_ok=True,parents=True)
        (audit_dir/'overlays.json').write_text(json.dumps(status,indent=2))
        (audit_dir/'owners.txt').write_text(','.join(map(str,sorted(keys))))
    print(len(keys),'faces and',len(specs),'materials verified,',
          len(point.retired()),'overlays removed,',len(point.repainted()),'repainted')


if __name__=='__main__':
    verify()
