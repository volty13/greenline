"""Greenline Process F12. Complete the outdoor area around both second points.

The input is the verified, packed corridor build. Preserve the earlier geometry
and lightmaps. Carry new roof shadows over the shared choke paving and use
the current IT wall finish even when the input predates that change.
"""
from pathlib import Path
import argparse
import copy
import hashlib
import io
import json
import re
import struct
import sys
import time
import zipfile

import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from room import Atlas,VMap
from assemble import prop_edits,planar_normals,write_map
from corridors import REF,PACKED as PRIOR
from middle import STOCK,Exterior
from secondground import ground
from secondwalls import surfaces
from secondpoint import point
from second import choke

LOCAL=ROOT/'build/second'
CURRENT=LOCAL/'cp_process_f12.bsp'
PACKED=CURRENT.parent/'packed'/CURRENT.name
PACKS=('secondground','secondpoint','secondwalls','secondprops','secondglass',
       'secondtrim','secondgrove')
EXTENSIONS={'.vtf','.vmt','.vvd','.vtx','.mdl','.phy','.ani'}
VHV=re.compile(r'sp_(?:hdr_)?(\d+)\.vhv',re.I)


def manifest(pack,name,default=None):
    f=ROOT/pack/(name+'.json')
    return json.loads(f.read_text()) if f.is_file() else default


def active_packs(preview=False):
    for pack in PACKS:
        if pack=='secondwalls' or (ROOT/pack/'tf').is_dir():
            yield pack
        elif not preview:
            raise FileNotFoundError(f'Build {pack} first')


def files(packs):
    for pack in packs:
        directory=ROOT/pack/'tf'
        for part in ('materials','models'):
            for f in sorted((directory/part).rglob('*')):
                if f.is_file() and f.suffix in EXTENSIONS:
                    yield f.relative_to(directory).as_posix(),f


def replacements(packs):
    edits={}
    for pack in packs:
        for i,k in manifest(pack,'replacements',{}).items():
            assert int(i) not in edits,(pack,i)
            edits[int(i)]=k
    return edits


# The two projecting frames and their backboards are built into the stock
# world. The wall at x = +/-2656 is continuous behind all thirty surfaces.
BILLBOARDS=frozenset((
    70,71,72,73,798,1712,1799,2739,2740,2741,3204,3681,4646,4695,4696,
    124,125,126,127,797,1840,2703,2704,2705,2784,3252,3680,4643,4644,4645,
))


def select(s,base):
    keys={}
    for group in (surfaces.select(s),point.select(s),ground.select(s),
                  dict.fromkeys(manifest('secondglass','hide',[]),'hidden')):
        assert not (keys.keys() & group.keys()),keys.keys() & group.keys()
        keys.update(group)
    for i in BILLBOARDS:
        assert keys[i]=='white' and s.model[i]==0
        assert s.skins[i] in ('ibeam003b','imetal001b','metalpanel01')
        assert (s.low[i]>=[2624,1592,1264]).all() and (s.high[i]<=[2656,2008,1728]).all()
        keys[i]='hidden'
    ids=sorted(keys)
    assert np.array_equal(base.faces[ids],s.v.faces[ids]),'Overlapping earlier work'
    for i,(other,finish) in surfaces.RETURNS.items():
        assert i not in keys and keys[other]==finish and s.skins[i]==s.skins[other]
        assert s.model[i]==s.model[other]==0 and base.mats[i]=='greenline/gl_'+finish
        assert np.dot(s.v.norm[i],s.v.norm[other])>.99999
        assert abs((s.c[i]-s.c[other])@s.v.norm[i])<.01
        keys[i]=finish
    for i in surfaces.CHOKE_BASE | surfaces.CHOKE_BAND:
        assert i not in keys and s.model[i]==0 and abs(s.nrm[i,2])<.001
        assert base.mats[i] in ('greenline/gm_spandrel','greenline/gp_sun_wall')
        assert 559.97<=s.low[i,0] and s.high[i,0]<=912.03
        assert 1071.97<=s.low[i,1] and s.high[i,1]<=1680.03
        keys[i]='wall' if i in surfaces.CHOKE_BASE else 'band'
    assert all(s.v.faces[i]['lofs']>=0 or k=='hidden' for i,k in keys.items())
    return dict(sorted(keys.items()))


class Finish(Exterior):
    def __init__(self,base):
        super().__init__(base)
        self.material={}
        for owner in (surfaces,ground,point):
            for key,desc in owner.specs().items():
                assert key not in self.material or desc==self.meta[key],key
                self.meta[key]=desc
                self.material[key]=owner
        self.alias={'band':'wall','stairface':'mg_stone','sg_edge':'white'}
        self.highres=self.charts
        self.art={}
        self.pending={}
        self.lookup={}
        for key,(path,*_) in self.meta.items():
            present=np.flatnonzero(base.names==path)
            if len(present):self.lookup[key]=int(present[0])
        assert self.meta['hidden'][0]=='greenline/gl_void'

    def axes(self,s,i,k):
        if k=='hidden':return s.v.tinfo[s.v.faces[i]['tx'],:8].reshape(2,4).copy()
        return self.material[k].axes(s,i,k,*self.meta[k][3:])

    def tx(self,s,i,k,lm):
        # Choose the high-resolution charts once the first solar visibility
        # samples are available. Keep the projected lightmap axes until then.
        self.pending[i]=lm
        return int(self.v.faces[i]['tx'])

    def assign(self,s,i,k):
        lm=self.pending[i]
        old=int(self.v.faces[i]['tx'])
        flags=int(self.v.tflags[old])&~(0x800|0x10)
        a=self.axes(s,i,k)
        name=self.lawns.get(i,k)
        if i in self.charts:
            chart=self.charts[i]
            name=chart.name
            a=chart.project(a)
        return self.put(struct.pack('<16fii',*a.ravel(),*lm,flags,self.entry(name)))


IT_PANEL='materials/greenline/gp_emblem.vtf'


def it_panel(base):
    # Older corridor builds embed the relief in the porcelain itself. Keep
    # their UVs, contact shading and lighting, swapping just the shared image.
    from passages import joinery
    import textiles
    assert np.flatnonzero(base.mats=='greenline/gp_emblem').tolist()==[2711,2716]
    saved=textiles.MATROOT
    try:
        textiles.MATROOT=LOCAL/'infill/materials'
        return textiles.vtf('greenline/gp_emblem',np.rint(joinery.it_panel()),clamp=True)
    finally:
        textiles.MATROOT=saved


def pack(base,repl,assets):
    """Retain the original LZMA local records. The additions stay uncompressed
    during camera reviews. This keeps the working BSP inside the engine's
    signed file offset range without recompressing the prior map each time.
    """
    stream=io.BytesIO()
    data=memoryview(base.lumps[40])
    src=base.zip.infolist()
    seen=set()
    road_sheets=choke.pages(base)
    with zipfile.ZipFile(stream,'w',allowZip64=False) as out:
        for index,entry in enumerate(src):
            name=entry.filename
            if name in assets and (name==IT_PANEL or name in road_sheets):continue
            vhv=VHV.fullmatch(name)
            if vhv and int(vhv[1]) in repl:continue
            end=src[index+1].header_offset if index+1<len(src) else base.zip.start_dir
            a=entry.header_offset
            assert data[a:a+4]==b'PK\x03\x04' and a<end
            dest=copy.copy(entry)
            dest.header_offset=stream.tell()
            stream.write(data[a:end])
            out.filelist.append(dest)
            out.NameToInfo[name]=dest
            seen.add(name.casefold())
        out.start_dir=stream.tell()
        for name,path in sorted(assets.items()):
            assert name.casefold() not in seen,name
            seen.add(name.casefold())
            z=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0))
            z.create_system=0
            out.writestr(z,path.read_bytes())
        print('Assets',len(seen),'including',len(assets),'for the yards')
    blob=stream.getvalue()
    assert len(blob)<1_950_000_000,len(blob)
    return blob


def build(quick=False):
    start=time.monotonic()
    LOCAL.mkdir(exist_ok=True,parents=True)
    orig=VMap(REF)
    assert hashlib.sha256(orig.raw).hexdigest()==STOCK
    base=VMap(PRIOR)
    assert base.lumps[7]==base.lumps[58] and base.lumps[3]==orig.lumps[3]
    assert 'models/greenline/pcv_court.mdl' in base.zip.NameToInfo
    assert base.zip.read('models/greenline/pc_drum.mdl')==(ROOT/'passprops/tf/models/greenline/pc_drum.mdl').read_bytes()
    s=Atlas(orig)
    packs=tuple(active_packs(quick))
    repl=replacements(packs)
    assets={}
    for k,path in files(packs):
        assert k not in assets and k not in base.zip.NameToInfo,k
        assets[k]=path
    print('Second packages',packs,flush=True)
    keys=select(s,base)
    print(len(keys),'yard surfaces. Terrain',sum(orig.faces[i]['disp']!=-1 for i in keys),flush=True)
    tx=Finish(base)
    changes={}
    changes[35],edits=prop_edits(base,packs,repl)
    changes[35]=[(name,ver,ground.prune_details(blob) if name=='dprp' else blob)
                 for name,ver,blob in changes[35]]
    from second import daylight
    changes.update(daylight.bake(s,base,keys,tx,packs,assets,quick))
    changes.update(planar_normals(base,{i:k for i,k in keys.items() if orig.faces[i]['disp']==-1}))
    changes[45]=point.overlays(base,keys,tx)
    changes.update(tx.lumps())
    # The displacement atlas is a paint source. Each team gets its own
    # shaded copy with the same UVs but opposite casts from the fixed sun.
    if tx.lawns:
        for ext in ('.vtf','.vmt'):assets.pop('materials/greenline/sg_court'+ext)
    assert assets.keys().isdisjoint(tx.art)
    if not quick:
        assets.update(choke.recast(s,base,tx,keys,packs,daylight.CACHE/'approaches'))
    assets[IT_PANEL]=it_panel(base)
    if not quick:
        from second import hardware
        changes[35],lit=hardware.bake(s,base,changes[35],keys,assets)
        assert not lit.keys() & (assets.keys() | tx.art.keys())
        assets.update(lit)
    changes[40]=pack(base,edits,assets|tx.art)
    for i in range(64):
        if i not in changes and orig.lumps[i]!=base.lumps[i]:changes[i]=base.lumps[i]
    write_map(orig,changes,CURRENT)
    print(f'{time.monotonic()-start:.1f} seconds. Saved {CURRENT}',flush=True)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--quick',action='store_true',help='Use fewer samples for lighting tests')
    build(args.parse_args().quick)
