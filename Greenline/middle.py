"""Add the mid courtyard to a finished Greenline Process F12 BSP, retaining last."""
from pathlib import Path
import argparse,sys,hashlib,time,io,zipfile,struct,json,re
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from room import VMap,Atlas
from assemble import Textures,prop_edits,write_map,planar_normals
from mid import daylight,sunprint,detail,field
from midsky import city
from midground import ground
from midsurface import surfaces

# A source build can start from the published Last BSP without a local launcher.
BASE=ROOT/'build/inputs/last.bsp'
if not BASE.is_file():
    BASE=ROOT.parent/'outputs/Greenline/tf/maps/cp_process_f12.bsp'
PACKS=('midcargo','midprops','midatrium','midwindows','midground','midforest','midsky','midtrim','midrim')
OUTPUT=ROOT/'build/cp_process_f12.bsp'
LOCAL=ROOT/'build/mid'
STOCK='cebe58a8014d26498b4a7eee49f6ed33372aa115131488d96b2ca8364d2a64f9'

def load(pack,filename,fallback=None):
    f=ROOT/pack/filename
    return json.loads(f.read_text()) if f.is_file() else fallback

def surfaces_for(s):
    keys=surfaces.select(s)
    keys.update(ground.select(s))
    sunprint.assign(s,keys)
    for ids in [load('midwindows','hidden.json'),load('midatrium','hide.json')['faces']]:
        keys.update(dict.fromkeys(ids,'hidden'))
    for i in load('midatrium','hide.json').get('cut',[]):
        assert keys[i]=='wall' and surfaces._curved(s,i),(i,keys[i])
        keys[i]='drumcut'
    assert not set(keys).intersection(s.ids)
    return dict(sorted(keys.items()))

class Exterior(Textures):
    def __init__(self,v):
        super().__init__(v)
        self.meta.update(ground.specs())
        self.meta.update(sunprint.specs())
        self.meta['band']=('greenline/gm_spandrel',1024,2048,4.,4.)
        self.meta['drumcut']=('greenline/ma_drumcut',1024,1024,4.,4.)
        self.meta['stairface']=self.meta['mg_stone']
        self.meta['canopy']=('greenline/gm_canopy',512,512,4.,4.)
        self.charts={}
        self.lawns={}
        self.meta.update({f'number{n}':(f'greenline/gm_number{n}',256,256,1.,1.) for n in (5,7)})
        for k,(path,*_) in self.meta.items():
            present=np.flatnonzero(v.names==path)
            if len(present):self.lookup[k]=int(present[0])

    def axes(self,s,i,k):
        name,w,h,sw,sh=self.meta[k]
        if k in sunprint.SIZES:
            a=sunprint.axes(s,i,k)
        elif k.startswith('mg_'):
            a=ground.axes(s,i,k,sw,sh)
        elif k=='canopy':
            a=np.zeros((2,4),'f')
            # Keep each reveal centred on its corresponding raised metal seam.
            if i in (8598,8626,8274,8254):
                a[0,1]=sw*s.side[i];a[0,3]=712*sw
                a[1,0]=-sh*s.side[i]
            elif i in (3516,4469):
                sign=-np.sign(s.c[i,1])
                a[0,0]=sw*sign;a[0,3]=200*sw
                a[1,1]=sh*sign
            else:
                sign=-np.sign(s.c[i,1])
                a[0,0]=sw*sign;a[0,3]=32*sw
                a[1,1]=-sh*sign
        else:
            nx,ny,nz=s.v.norm[i]
            a=np.zeros((2,4),'f')
            if abs(nz)>.5:
                a[0,0]=sw;a[1,1]=sh
            else:
                if abs(nx)>.999:a[0,1]=sw
                elif abs(ny)>.999:a[0,0]=sw
                else:
                    a[0,:2]=np.array([-ny,nx])*sw
                    if a[0,0]<0:a[0]*=-1
                a[1,2]=-sh
                a[1,3]=(1216. if k in ('band','wall','lime','drumcut') else 1024.)*sh
                if k=='stairface':
                    # Keep a scored horizontal joint off the 8-unit risers.
                    a[1,3]=624.*sh
            a[:,3]+=a[:,:3]@s.pivot[i]
            a=surfaces.post(s,i,k,sw,sh,a)
        return a

    def tx(self,s,i,k,lm):
        old=int(self.v.faces[i]['tx'])
        flags=int(self.v.tflags[old])&~(0x800|0x10)
        a=self.axes(s,i,k)
        if i in self.lawns:
            data=self.entry(self.lawns[i])
        elif i in self.charts:
            page=self.charts[i]
            a=page.project(a)
            data=self.entry(page.name)
        else:
            data=self.entry('mg_stone' if k=='stairface' else k)
        raw=struct.pack('<16fii',*a.ravel(),*lm,flags,data)
        return self.put(raw)

    def put(self,raw):
        if raw not in self.indices:
            self.indices[raw]=len(self.info)//72
            self.info+=raw
        return self.indices[raw]

def overlays(base,keys,tx):
    layer=bytearray(base.lumps[45])
    retired=[]
    for o in range(0,len(layer),352):
        oid,ti,n=struct.unpack_from('<ihH',layer,o)
        targets=struct.unpack_from(f'<{n&0x3fff}i',layer,o+8)
        m=str(base.names[base.tid[ti]])
        if oid in (4,5):
            k='number7' if oid==4 else 'number5'
            raw=base.lumps[6][ti*72:ti*72+68]+struct.pack('<i',tx.entry(k))
            struct.pack_into('<h',layer,o+4,tx.put(raw))
            continue
        if m=='signs/capture_zone' and oid not in (11,12):continue
        if set(targets).intersection(keys) or oid in (9,51,76,77,127,128,189,192,193,196,217,218):
            struct.pack_into('<H',layer,o+6,n&0xc000)
            retired.append(oid)
    print('Retired overlays',retired)
    return layer

def numbers():
    import textiles
    from PIL import Image,ImageFont,ImageDraw
    textiles.MATROOT=LOCAL/'materials'
    font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',640)
    out={}
    for n in (5,7):
        a=Image.new('L',(900,900))
        dr=ImageDraw.Draw(a);dr.text((80,0),str(n),font=font,fill=255)
        ink=a.crop(a.getbbox()).resize((226,221),Image.Resampling.LANCZOS)
        p=Image.new('RGBA',(256,256),(112,163,11,0))
        alpha=Image.new('L',(256,256));alpha.paste(ink,(15,18));p.putalpha(alpha)
        k=f'greenline/gm_number{n}'
        out[f'materials/{k}.vtf']=textiles.vtf(k,p,clamp=True).read_bytes()
        out[f'materials/{k}.vmt']=('"LightmappedGeneric"\n{\n "$basetexture" "'+k+'"\n "$decal" "1"\n "$translucent" "1"\n}\n').encode()
    return out

def entities(base,sky):
    def patch(m):
        block=m[0]
        if not (b'"point_spotlight"' in block and re.search(br'"hammerid"\s*"(235336|227595)"',block)):
            return block
        block=re.sub(br'("renderamt"\s*)"\d+"',br'\1"0"',block)
        return re.sub(br'("spawnflags"\s*)"3"',br'\1"2"',block)
    data=re.sub(br'\{.*?\}',patch,base.lumps[0],flags=re.S)
    return city.entities(data) if sky else data

def replacements(base,sky):
    result=city.replacements(base) if sky else {}
    for folder in PACKS:
        for i,k in load(folder,'replacements.json',{}).items():
            assert int(i) not in result or result[int(i)]==k,(folder,i,k,result.get(int(i)))
            result[int(i)]=k
    return result

def source_assets(*,quick=False):
    for pack in PACKS:
        path=ROOT/pack/'tf'
        for folder in ('materials','models'):
            for f in sorted((path/folder).rglob('*')):
                if f.is_file() and f.suffix in ('.vmt','.vtf','.mdl','.vvd','.vtx','.phy','.ani'):
                    if not quick and pack=='midground' and f.stem=='mg_court':continue
                    yield f.relative_to(path).as_posix(),f

def pack(base,repl,assets):
    mem=io.BytesIO()
    def write(z,n,blob):
        zi=zipfile.ZipInfo(n,date_time=(2026,1,1,0,0,0));zi.create_system=0
        z.writestr(zi,blob)
    cache=LOCAL/'base'
    cache.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(mem,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for f in base.zip.infolist():
            name=f.filename
            vhv=re.fullmatch(r'sp_(?:hdr_)?(\d+)\.vhv',name,re.I)
            if vhv and int(vhv[1]) in repl:continue
            if f.file_size>64000:
                path=cache/f'{f.CRC:08x}_{f.file_size}'
                if not path.is_file() or path.stat().st_size!=f.file_size:
                    path.write_bytes(base.zip.read(f))
                blob=path.read_bytes()
            else:blob=base.zip.read(f)
            write(z,name,blob)
        for name,path in source_assets(quick='materials/greenline/gm_yard_n.vtf' not in assets):
            assert name not in z.NameToInfo,name
            write(z,name,path.read_bytes())
            # Recorded Process servers send the original skyname during demo
            # sign-on. Resolve that name to our own textures inside this BSP.
            if name.startswith('materials/skybox/gl_cirrus') and name.endswith('.vmt'):
                other=name.replace('gl_cirrus','sky_trainyard_01')
                assert other not in z.NameToInfo
                write(z,other,path.read_bytes())
        for name,data in assets.items():
            assert name not in z.NameToInfo,name
            write(z,name,data)
        print(len(z.NameToInfo),'assets packed',flush=True)
    return mem.getvalue()

def build(args):
    started=time.monotonic()
    LOCAL.mkdir(parents=True,exist_ok=True)
    orig=VMap()
    assert hashlib.sha256(orig.raw).hexdigest()==STOCK
    base=VMap(args.base)
    assert 'materials/greenline/gl_wall.vmt' in base.zip.NameToInfo
    assert 'materials/greenline/mg_court.vmt' not in base.zip.NameToInfo
    assert base.lumps[3]==orig.lumps[3] and base.lumps[7]==base.lumps[58]
    s=Atlas(orig);keys=surfaces_for(s);tx=Exterior(base)
    pages=[] if args.quick else detail.layout(s,keys,tx)
    if not args.quick:field.fit(s,tx)
    sky=(ROOT/'midsky/tf/materials/skybox/gl_cirrusrt.vtf').exists()
    if not args.quick:
        assert sky and all((ROOT/f/'tf').exists() for f in PACKS if f!='midtrim')
    print('Mid surfaces',len(keys),'Skyline',sky,flush=True)
    stamp=hashlib.sha256()
    for path in [Path(__file__),ROOT/'mid/daylight.py',ROOT/'mid/sunprint.py',ROOT/'midsurface/surfaces.py',
                 ROOT/'midground/ground.py',ROOT/'occlusion/trace.rs',ROOT/'stitch.py',ROOT/'mid/detail.py',ROOT/'mid/field.py',ROOT/'mid/contacts.py',
                 *sorted(ROOT.glob('mid*/casters.npy')),*sorted(ROOT.glob('mid*/extras.npy'))]:
        stamp.update(path.read_bytes())
    stamp.update(repr((keys,args.quick,hashlib.sha256(base.raw).hexdigest())).encode())
    cache=LOCAL/('bake-'+stamp.hexdigest()[:16]+'.npz')
    if cache.exists():
        with np.load(cache,allow_pickle=False) as data:
            changes={int(k):a.tobytes() for k,a in data.items()}
        print('Reused unchanged daylight bake')
    else:
        changes=daylight.bake(s,base,keys,tx,quick=args.quick)
        changes.update(planar_normals(base,{i:k for i,k in keys.items() if orig.faces[i]['disp']==-1}))
        changes[45]=overlays(base,keys,tx)
        changes.update(tx.lumps())
        np.savez(cache,**{str(k):np.frombuffer(blob,'u1') for k,blob in changes.items()})
    changes[0]=entities(base,sky)
    changes[35],repl=prop_edits(base,PACKS,replacements(base,sky))
    changes[35]=[(n,ver,ground.prune_details(blob) if n=='dprp' else blob)
                 for n,ver,blob in changes[35]]
    scene=daylight.geometry(s,keys)
    murals=sunprint.render(scene,daylight.disk)
    if pages:
        murals.update(detail.render(s,tx,pages,scene,daylight))
        murals.update(field.render(s,tx,scene,daylight))
    changes[40]=pack(base,repl,numbers()|murals)
    # Start with Valve's original BSP header and stock data. The last-point
    # pass may be compressed or unpacked, so retain every prior modified lump.
    for index in range(64):
        if index not in changes and base.lumps[index]!=orig.lumps[index]:
            changes[index]=base.lumps[index]
    write_map(orig,changes,OUTPUT)
    print(f'{time.monotonic()-started:.1f} seconds, {len(keys)} surfaces, saved {OUTPUT}')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',type=Path,default=BASE)
    parser.add_argument('--quick',action='store_true',help='Use fewer rays and allow incomplete exterior asset sets')
    build(parser.parse_args())
