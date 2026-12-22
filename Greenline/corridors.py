"""Build the separate Process F12 connector BSP from the Greenline mid build.

The default target is private to the offline review. Nothing is installed,
the previous mid and last builds remain unmodified, and no game is started.
"""
from pathlib import Path
import argparse,hashlib,io,re,struct,sys,time,zipfile
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from room import Atlas,VMap,ORIG
from assemble import prop_edits,planar_normals,write_map
from middle import STOCK,OUTPUT as PREVIOUS
from passages import finish,foliage,inlays,light,replay
from passmarks import wayfind

LOCAL=ROOT/'build/passages'
CURRENT=LOCAL/'cp_process_f12.bsp'
PACKED=LOCAL/'packed/cp_process_f12.bsp'
REF=LOCAL/'stock.bsp'
if not REF.exists():REF=ORIG

def replacements():
    # The four interior faces of Last's existing paired EXIT signs.
    updates=dict.fromkeys((512,513,855,856),'sp_exit')
    for folder in finish.PACKS:
        for i,k in finish.manifest(folder,'replacements',{}).items():
            assert int(i) not in updates,(i,folder)
            updates[int(i)]=k
    return updates

def overlays(base,keys,tx):
    layer=bytearray(base.lumps[45])
    off=[]
    for o in range(0,len(layer),352):
        oid,ti,n=struct.unpack_from('<ihH',layer,o)
        if oid in wayfind.ids():continue
        targets=struct.unpack_from(f'<{n&0x3fff}i',layer,o+8)
        if not set(targets)&keys.keys():continue
        mat=base.names[base.tid[ti]]
        assert mat.startswith(('signs/','overlays/','concrete/stripe')),mat
        assert 'capture_zone' not in mat
        struct.pack_into('<H',layer,o+6,n&0xc000)
        off.append(oid)
    wayfind.apply(base,layer,tx)
    assert {17,21}<=set(off)
    print('Retired decorative overlays',len(off),'Repainted direction arrows',len(wayfind.ids()))
    return bytes(layer)

def entities(base):
    # Hammer IDs are not unique on this map. Use the original slot, classname
    # and old setting. Preserve names, outputs, origins and entity ordering.
    spots=set(finish.fixtures('spot'))
    glows=set(finish.fixtures('glow'))
    assert len(spots)==len(finish.fixtures('spot')) and len(glows)==10 and not spots&glows
    index=-1
    def patch(m):
        nonlocal index
        index+=1
        ent=base.ents[index]
        blk=m[0]
        if index in spots:
            assert ent['classname']=='point_spotlight' and ent['spawnflags']=='3'
            blk=re.sub(br'("renderamt"\s*)"\d+"',br'\1"0"',blk)
            blk=re.sub(br'("spawnflags"\s*)"3"',br'\1"2"',blk)
        elif index in glows:
            assert ent['classname']=='env_lightglow'
            blk=re.sub(br'("rendercolor"\s*)"[\d ]+"',br'\1"0 0 0"',blk)
        return blk
    data=re.sub(br'\{.*?\}',patch,base.lumps[0],flags=re.S)
    assert index+1==len(base.ents)
    return data

def files():
    for folder in finish.PACKS:
        root=ROOT/folder/'tf'
        for part in ('models','materials'):
            for path in sorted((root/part).rglob('*')):
                if path.is_file() and path.suffix in ('.vmt','.vtf','.mdl','.vvd','.vtx','.phy','.ani'):
                    yield path.relative_to(root).as_posix(),path

def check_paths(base):
    """Refuse ambiguous asset names before spending time on the light bake."""
    seen={key.casefold():'mid' for key in base.zip.namelist()}
    for key,path in files():
        name=key.casefold()
        if name in seen:
            raise ValueError(f'Asset {key} belongs to both {seen[name]} and {path.relative_to(ROOT)}')
        seen[name]=path.relative_to(ROOT)

def pack(base,repl,assets):
    mem=io.BytesIO()
    displays=inlays.workstation_atlas()
    def write(z,k,blob):
        assert k not in z.NameToInfo,k
        zi=zipfile.ZipInfo(k,date_time=(2026,1,1,0,0,0))
        zi.create_system=0
        z.writestr(zi,blob)
    with zipfile.ZipFile(mem,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for entry in base.zip.infolist():
            k=entry.filename
            vhv=re.fullmatch(r'sp_(?:hdr_)?(\d+)\.vhv',k,re.I)
            if vhv and int(vhv[1]) in repl:continue
            # Update both the atlas and its gain without touching the model or lighting.
            if k in displays:
                write(z,k,displays.pop(k))
            else:
                write(z,k,base.zip.read(entry))
        assert not displays, 'Observation desk material missing from the base map'
        for k,path in files():write(z,k,path.read_bytes())
        for k,v in sorted(assets.items()):write(z,k,v)
        print(len(z.NameToInfo),'packed assets',flush=True)
    return mem.getvalue()

def build(quick=False):
    started=time.perf_counter()
    LOCAL.mkdir(exist_ok=True,parents=True)
    orig=VMap(REF)
    assert hashlib.sha256(orig.raw).hexdigest()==STOCK
    base=VMap(PREVIOUS)
    check_paths(base)
    assert base.lumps[7]==base.lumps[58] and base.lumps[3]==orig.lumps[3]
    assert 'materials/greenline/gm_yard_n.vtf' in base.zip.NameToInfo
    s=Atlas(orig)
    routes=finish.survey(s)
    keys=finish.select(s,routes)
    assert {i for i in keys if orig.faces[i]!=base.faces[i]}==finish.refinished(s)
    print('Corridor surfaces',len(keys),dict(Counter(routes.values())),flush=True)
    tx=finish.Finish(base)
    changes=light.bake(s,base,keys,tx,quick=quick)
    changes[0]=entities(base)
    changes.update(planar_normals(base,keys))
    changes[45]=overlays(base,keys,tx)
    changes.update(tx.lumps())
    changes[35],repl=prop_edits(base,finish.PACKS,replacements(),manifest=finish.manifest,
                                 mirror_fn=finish.opposite)
    changes[35]=[(name,ver,foliage.prune_details(blob) if name=='dprp' else blob)
                 for name,ver,blob in changes[35]]
    changes[40]=pack(base,repl,inlays.assets(s,base)|tx.daylight|replay.assets())
    for i in range(64):
        if i not in changes and orig.lumps[i]!=base.lumps[i]:changes[i]=base.lumps[i]
    write_map(orig,changes,CURRENT)
    print(f'{time.perf_counter()-started:.1f}s. Wrote {CURRENT}',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quick',action='store_true',help='Use fewer rays during material tests')
    build(parser.parse_args().quick)
