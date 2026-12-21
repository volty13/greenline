"""Build a private, render-only Greenline edition from the user's Process F12 BSP.
The asset pack and all changed lumps stay inside the generated local file.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent.resolve()))
from design import *
from props import PROP,prop_leaves
from survey.brighten import grade
from sun import bake
import coatings,penumbra
import hashlib, time

PACKS=['shell','garden','trim','survey','fixtures','understory','meshwork','fold','reflect','wash','sill']
def finish(assets):
    pre='materials/greenline/gl_'
    # Source's HDR planar response is very strong at grazing incidence,
    # particularly on the floor and the grate viewed over the main landing.
    factors={'floor':.065,'ramp':.19,'grate':.04,'wall':.19,'lime':.065,'skirt':.065,
            'porcelain':.22,'glassclear':.39,'boothglass':.35,'trim':.15,'white':.22,
            'truss':.3,'band':.2,'shutter':.32,'shadow':.1,'glass':.15}
    for k,t in factors.items():
        name=pre+k+'.vmt'
        def attenuate(m):
            return m[1]+' '.join(f'{float(e)*t:.5f}' for e in m[2].split())+m[3]
        assets[name]=re.sub(r'("\$envmaptint"\s*"\[)(.*?)(\]")',attenuate,assets[name].decode('ascii')).encode('ascii')
    # The unpainted portions of the stripe have exactly the same albedo,
    # reflections and illumination as the surrounding plain wall panels.
    assets[pre+'band.vmt']=assets[pre+'wall.vmt'].replace(b'gl_wall',b'gl_band')
    # One inspection opening sits in a clipped recess with no world surface.
    # Its frame model uses an unlit shader. Bake the same illumination and
    # floor contact into its wall paint as on the lightmapped faces beside it.
    lab='materials/models/greenline/sp_lab_sill.vmt'
    assets[lab]=assets[lab].replace(b'gl_band',b'gl_lab_return')
    assets[pre+'lab_return.vtf']=gallery_porcelain(assets[pre+'band.vtf'],pre)
    name=pre+'glassclear.vtf'
    tex=bytearray(assets[name])
    assert u32(tex,52)==0
    px=np.frombuffer(tex,dtype='u1',offset=80).reshape(-1,4)
    px[:,3]=np.rint(px[:,3]*.35)
    assets[name]=bytes(tex)
    import textiles
    textiles.MATROOT=coatings.ROOT_ART
    u,h=np.meshgrid(np.linspace(0,128,512,endpoint=False),np.linspace(0,80,256,endpoint=False))
    joint=np.minimum(u,128-u)
    cove=np.exp(-((h-6.)/21.)**2)
    light=np.clip(1.-joint*.85,0,1)
    frit=.5+.5*np.cos(h*math.pi*.66)
    pix=np.stack([151.+45*cove+34*light+7*frit,206.+24*cove+18*light+6*frit,20.+44*cove+93*light+8*frit,
                   210.+17*frit+15*light],axis=2)
    assets[pre+'frost.vtf']=textiles.vtf('greenline/gl_frost',pix).read_bytes()
    assets[pre+'frost.vmt']=b'"UnlitGeneric"\n{\n "$basetexture" "greenline/gl_frost"\n "$translucent" "1"\n "$surfaceprop" "glass"\n "$nocull" "1"\n}\n'
def gallery_porcelain(src,pre):
    import textiles
    from sun import step
    textiles.MATROOT=coatings.ROOT_ART
    w,h=st.unpack_from('<HH',src,16)
    assert (w,h)==(1024,2048) and u32(src,52)==2
    image=np.frombuffer(src,'u1')[-3*w*h:].reshape(h,w,3).astype('f')
    z=1024.-(np.arange(h,dtype='f')+.5)/4.
    top=step(z-661.,67.)
    # The opaque bay ends at the tiled floor. Give it the same 24-unit occlusion
    # gradient as the wall across the sill and its two neighbouring columns.
    foot=np.exp(-np.maximum(0.,z-576.)/13.)*.083
    gains=np.array([.942,.907,.946],'f')+top[:,None]*[.024,.021,.014]
    gains-=foot[:,None]
    paint=(z>=604.)&(z<672.)
    gains[paint]=[.948,.909,.94]
    image*=gains[:,None,:]
    # The room's white reflection adds a little blue to the chartreuse enamel.
    image[paint,:,2]+=26.
    return textiles.vtf('greenline/gl_lab_return',np.rint(image)).read_bytes()
def mirror(p):
    stem,(x,y,z),(pitch,yaw,roll),lo,hi=p
    return [stem,[-x,-y,z],[pitch,(yaw+180)%360,roll],[-hi[0],-hi[1],lo[2]],[-lo[0],-lo[1],hi[2]]]
def prop_edits(v,packs=PACKS,replacements=None,*,manifest=None,mirror_fn=mirror):
    if replacements is None:
        repl={int(k):a for k,a in json.loads((BASE/'survey/replacements.json').read_text()).items()}
        for i in json.loads((BASE/'understory/hide.json').read_text()): repl[int(i)]='hide'
    else:
        repl=dict(replacements)
    extra=[]
    for pack in packs:
        path=BASE/pack/'props.json'
        if path.exists():
            for it in (manifest(pack,'props') if manifest else json.loads(path.read_text())):
                extra.extend([it,mirror_fn(it)])
        path=BASE/pack/'unique.json'
        if path.exists():
            extra.extend(json.loads(path.read_text()))
    vnum,names,sub,count,data=v.parse_props()
    assert vnum==10 and PROP.size==72 and len(data)==PROP.size*count
    origcount=count;sub=sub.tolist();records=bytearray(data)
    def ix(stem):
        n='models/greenline/'+stem+'.mdl'
        if n not in names:names.append(n)
        assert n in v.zip.NameToInfo or any((BASE/pack/'tf'/n).is_file() for pack in packs),n
        return names.index(n)
    for i,stem in repl.items():
        off=72*i
        assert records[off+30]==0,('solid',i)
        idx=ix('sp_blank' if stem=='hide' else stem)
        st.pack_into('<H',records,off+24,idx)
        st.pack_into('<i',records,off+32,0)
        st.pack_into('<I',records,off+64,0x150)
    for stem,p,ang,b1,b2 in extra:
        ref=prop_leaves(v,np.array(b1)+p,np.array(b2)+p)
        assert ref, (stem,p)
        records.extend(PROP.pack(*p,*ang,ix(stem),len(sub),len(ref),0,0,0.,0.,*p,1.,0,0,0x150,0,0))
        sub.extend(ref); count+=1
    assert len(sub)<65535 and len(names)<1024
    sprp=st.pack('<I',len(names))+b''.join(enc(k).ljust(128,b'\0') for k in names)+st.pack('<I',len(sub))+np.array(sub,dtype='<u2').tobytes()+st.pack('<I',count)+records
    print('Props',len(repl),'swapped including',sum(k=='hide' for k in repl.values()),'omitted,',count-origcount,'new')
    return [(nm,ver,sprp if nm=='sprp' else payload) for nm,ver,payload in v.gl],repl

def game_lump(base,records):
    d=bytearray(st.pack('<I',len(records)))+bytearray(16*len(records))
    for j,(tag,ver,payload) in enumerate(records):
        d.extend(b'\0'*(-len(d)%4))
        st.pack_into('<4sHHII',d,4+16*j,tag[::-1].encode(),0,ver,base+len(d),len(payload))
        d.extend(payload)
    return d

def custom_assets():
    assets={}
    for pack in PACKS:
        directory=BASE/pack/'tf'
        for root in ('materials','models'):
            for f in sorted((directory/root).rglob('*')):
                if not f.is_file() or f.suffix not in ('.vmt','.vtf','.mdl','.vvd','.vtx','.phy','.ani'):continue
                key=f.relative_to(directory).as_posix()
                assert key not in assets,key
                assets[key]=f.read_bytes()
    # Local blank and skirt. The latter is white below z536, lime above.
    pre='materials/greenline/gl_'
    assets[pre+'void.vmt']=b'"LightmappedGeneric"\n{\n "$basetexture" "greenline/gl_void"\n "$alphatest" "1"\n "$alphatestreference" "0.5"\n "$noshadow" "1"\n}\n'
    assets[pre+'void.vtf']=assets['materials/models/greenline/sp_blank.vtf']
    assets[pre+'skirt.vmt']=assets[pre+'lime.vmt'].replace(b'gl_lime',b'gl_skirt')
    a=bytearray(assets[pre+'lime.vtf'])
    b=assets[pre+'wall.vtf']
    assert len(a)==len(b) and st.unpack_from('<I',a,52)[0]==2
    w=1024;end=len(a)
    for k in range(11):
        start=end-w*w*3
        # (560-z) mod 256; the visible z interval here is [480,576].
        lo,hi=start+int(w*(24/256))*w*3,start+int(w*(120/256))*w*3
        a[lo:hi]=b[lo:hi]
        end=start;w//=2
    assert end==80
    assets[pre+'skirt.vtf']=bytes(a)
    finish(assets)
    assets.update(coatings.materials())
    penumbra.make(assets,coatings.ROOT_ART,coatings.texture)
    print('Original Greenline assets',len(assets),round(sum(map(len,assets.values()))/1048576,2),'MiB')
    return assets
def build_pak(v,repl):
    mem=io.BytesIO()
    extra=custom_assets()
    def write(z,n,blob):
        zi=zipfile.ZipInfo(n,date_time=(2026,1,1,0,0,0));zi.create_system=0
        z.writestr(zi,blob)
    with zipfile.ZipFile(mem,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for f in v.zip.infolist():
            name=f.filename
            assert name not in extra
            blob=v.zip.read(f)
            vhv=re.fullmatch(r'sp_(?:hdr_)?(\d+)\.vhv',name,re.I)
            if vhv:
                idx=int(vhv[1])
                if idx in repl:continue
                blob=grade(idx,blob)
            write(z,name,blob)
        for name,blob in extra.items():write(z,name,blob)
    return mem.getvalue()
class Textures:
    def __init__(self,v):
        self.v=v;self.meta=coating_materials(BASE)
        for key,(generator,w,h,d,t,lum) in coatings.FINISH.items():
            self.meta[key]=('greenline/gl_'+key,w,h,d,d)
        self.meta['bowl_b']=('greenline/gl_bowl_b',*self.meta['bowl'][1:])
        self.sunlight=np.full(len(v.faces),-1.,'f')
        for p in penumbra.PANELS:
            self.meta[p.name]=('greenline/gl_'+p.name,p.w*p.rate,p.h*p.rate,p.rate,p.rate)
        self.strings=bytearray(v.lumps[43]);self.table=bytearray(v.lumps[44])
        self.tex=bytearray(v.lumps[2]);self.info=bytearray(v.lumps[6])
        self.lookup={};self.indices={}
    def entry(self,k):
        if k not in self.lookup:
            name,w,h,us,vs=self.meta[k]
            idx=len(self.table)//4
            self.lookup[k]=len(self.tex)//32
            self.table+=st.pack('<I',len(self.strings))
            self.strings+=name.encode()+b'\0'
            self.tex+=st.pack('<3f5i',.45,.45,.44,idx,w,h,w,h)
        return self.lookup[k]
    def tx(self,s,i,k,lm):
        old=int(self.v.faces[i]['tx']);fl=int(self.v.tflags[old])
        variant=coatings.select(s,i,k)
        patch=None if variant else penumbra.select(s,i,k)
        # A cubemap is sampled in world axes. Use a rotated probe in the other
        # room, keeping the diffuse texture, unwrap and lighting identical.
        use='bowl_b' if variant=='bowl' and s.side[i]<0 else (variant or patch or k)
        data=self.entry(use);name,w,h,sw,sh=self.meta[use]
        if patch:
            p=penumbra.SHEETS[patch]
            mat=p.uv(s,i)
            actual=s.xyz[i]-s.pivot[i]
            coords=actual@mat[:,:3].T+mat[:,3]
            assert coords.min()>=-.005 and (coords.max(0)<=[w+.005,h+.005]).all(),(i,patch,coords)
            world=s.xyz[i]*s.flip[i]
            if p.axis==2:assert abs(world[:,2]-p.offset-p.dx*world[:,0]-p.dy*world[:,1]).max()<.01,(i,patch,world)
            uv=mat.ravel()
            self.sunlight[i]=p.fill
        else:
            uv=(coatings.wrap(s,i,variant) if variant else axes(s,i,k,sw,sh)).ravel()
        fl &=~(0x800|0x10)
        if k in ('boothglass','glassclear','frost'):fl|=0x10
        raw=st.pack('<16fii',*uv,*lm,fl,data)
        if raw not in self.indices:
            self.indices[raw]=len(self.info)//72
            self.info+=raw
        return self.indices[raw]
    def lumps(self):
        assert len(self.info)//72<32767
        return {2:self.tex,6:self.info,43:self.strings,44:self.table}

def planar_normals(v,keys):
    """Keep reflections planar on the hard architectural surfaces.

    The source file has smoothed corner normals where slopes meet the floor,
    and at T joints in otherwise flat walls. With a glossy material those
    change the direction of a reflection across the triangles of one face.
    Preserve the original table for every other surface. Never change planes,
    vertices, connectivity, face order, or the engine's collision data.
    """
    from scipy.spatial import cKDTree
    old=np.frombuffer(v.lumps[30],'<f').reshape(-1,3)
    indices=np.frombuffer(v.lumps[31],'<u2').copy()
    face=np.repeat(np.arange(len(v.faces)),v.faces['n'].astype(int))
    assert len(indices)==len(face) and int(indices.max())<len(old)
    active=np.zeros(len(v.faces),bool)
    active[[i for i,k in keys.items() if k!='hidden']]=True
    assert np.all(v.faces['disp'][active]==-1)
    mask=active[face]&(np.linalg.norm(old[indices]-v.norm[face],axis=1)>1.e-5)
    changed=np.unique(face[mask])
    target=v.norm[changed].copy()
    target/=np.linalg.norm(target,axis=1)[:,None]
    distance,lookup=cKDTree(old).query(target)
    missing=distance>1.e-5
    extra,remap=np.unique(target[missing].astype('<f'),axis=0,return_inverse=True)
    assert len(old)+len(extra)<65536
    lookup[missing]=len(old)+remap
    route=np.full(len(v.faces),-1,dtype=int)
    route[changed]=lookup
    indices[mask]=route[face[mask]]
    print('Planar reflections',len(changed),'faces,',mask.sum(),'corner normals,',len(extra),'new directions')
    return {30:v.lumps[30]+extra.tobytes(),31:indices.tobytes()}

def write_map(v,changes,dest):
    oldpos=v.info[40][0]
    assert all(o+n<=oldpos for i,(o,n,ver,cc) in enumerate(v.info) if i!=40)
    out=bytearray(v.raw[:oldpos])
    for n in sorted(changes,key=lambda i:100 if i==40 else i):
        out.extend(b'\0'*(-len(out)%(512 if n==40 else 4)))
        src=game_lump(len(out),changes[n]) if n==35 else changes[n]
        st.pack_into('<II',out,8+16*n,len(out),len(src))
        st.pack_into('<I',out,20+16*n,0)
        out.extend(src)
    store=dest.with_suffix('.partial')
    store.write_bytes(out)
    store.replace(dest)
    print(f'{len(out)/1048576:.1f} MiB   {hashlib.sha256(out).hexdigest()}')
def main():
    start=time.monotonic()
    v=VMap()
    assert hashlib.sha256(v.raw).hexdigest()=='cebe58a8014d26498b4a7eee49f6ed33372aa115131488d96b2ca8364d2a64f9', 'This edition requires the local Process F12, revision 106.'
    assert v.lumps[7]==v.lumps[58]
    s=Atlas(v);tx=Textures(v)
    changes={0:light_entities(v),45:overlays(s)}
    keys={int(i):material(s,i) for i in s.ids}
    keys={i:k for i,k in keys.items() if k}
    changes.update(bake(s,keys,tx))
    changes.update(planar_normals(v,keys))
    changes.update(tx.lumps())
    changes[35],repl=prop_edits(v)
    changes[40]=build_pak(v,repl)
    dest=BASE/'build/cp_process_f12.bsp'
    dest.parent.mkdir(parents=True,exist_ok=True)
    write_map(v,changes,dest)
    print(f'Build took {time.monotonic()-start:.1f} s, {len(keys)} surfaces, {len(tx.indices)} material slots')
if __name__=='__main__':main()
