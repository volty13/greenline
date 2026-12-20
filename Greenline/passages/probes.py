"""Soft bounce on moving players and pickups in the newly painted rooms."""
import numpy as np
from sun import decode,encode
from passages.finish import fixtures

def samples(base,channel):
    data=np.frombuffer(base.lumps[channel],'u1').reshape(-1,28)
    ranges=np.frombuffer(base.lumps[channel-4],'<u2').reshape(-1,2).astype(int)
    ids=np.flatnonzero(ranges[:,0])
    rows=np.concatenate([np.arange(ranges[i,1],ranges[i].sum()) for i in ids])
    leaves=base.leaves[np.repeat(ids,ranges[ids,0])]
    assert np.array_equal(rows,np.arange(len(data)))
    a=leaves['mins'].astype(float)
    p=a+(leaves['maxs']-a)*data[:,24:27]/255.
    return data,p

def floor_below(s,keys,p):
    """Choose the topmost walking surface below each ambient sample.

    This separates the inside from a yard across its threshold and distinguishes
    upper/lower landings without changing a rectangular block of the skyline.
    """
    owner=np.full(len(p),-1,int)
    nearby=np.flatnonzero((abs(p[:,0])<5072)&(abs(p[:,1])<3152)&
                          (p[:,2]>465)&(p[:,2]<962))
    loc=p[nearby]
    top=loc[:,2]-400.
    mask=(s.v.norm[:,2]>.5)&(s.hi[:,2]>412)&(s.lo[:,2]<962)&(s.v.faces['area']>.1)
    mask&=np.isin(s.typ,['world','func_brush','func_detail'])
    mask&=~np.char.startswith(s.skins,'tools')
    for i in np.flatnonzero(mask):
        if keys.get(i)=='hidden' or s.skins[i]=='no_entry':continue
        region=((loc[:,:2]>=s.lo[i,:2]-.01)&(loc[:,:2]<=s.hi[i,:2]+.01)).all(axis=1)
        test=np.flatnonzero(region&(loc[:,2]>=s.lo[i,2]-.05)&(s.hi[i,2]>=top))
        if not len(test):continue
        xyz=s.xyz[i]
        x,y,z=loc[test].T
        a,b=xyz[:,:2].T
        u,v=(np.roll(xyz,-1,axis=0)-xyz)[:,:2].T
        d=u*(y[:,None]-b)-v*(x[:,None]-a)
        inside=(d>=-.005).all(axis=1)|(d<=.005).all(axis=1)
        n=s.v.norm[i]
        level=(xyz[0]@n-n[0]*x-n[1]*y)/n[2]
        eligible=inside&(level<=z+.05)&(level>top[test])
        ok=test[eligible]
        top[ok]=level[eligible]
        owner[nearby[ok]]=i
    return owner

def in_rooms(s,keys,p):
    owner=floor_below(s,keys,p)
    return np.isin(owner,[i for i,k in keys.items() if k in ('floor','mg_stone','grate','trim','white')])

def fill(s,base,keys,tri):
    from passages.light import area
    out={};last=None
    for channel in (55,56):
        data,xyz=samples(base,channel)
        values=data.copy()
        if last is None or not np.array_equal(last,xyz):
            last=xyz
            selected=np.flatnonzero(in_rooms(s,keys,xyz))
            assert 200<len(selected)<6000
            centers=xyz[selected]
            # Source ambient cubes are ordered +X, -X, +Y, -Y, +Z, -Z.
            normals=np.repeat(np.eye(3,dtype='f'),2,axis=0)
            normals[1::2]*=-1.
            p=np.repeat(centers.astype('f'),6,axis=0)
            n=np.tile(normals,(len(centers),1))
            taps=area(tri,p,n,fixtures('emit'),False).reshape(-1,6,3)
            sky,room,lamp=taps.transpose(2,0,1)
            open_space=np.clip(room.mean(1)*1.95,.18,1.)
            overhead=1.-np.exp(-lamp*1.55)
            cool=np.clip(sky.mean(1)*4.,0.,1.)
            # Keep the original directionality. Fill from the new light
            # ceiling and floor while retaining shadow behind machinery.
            gain=(.55+.45*open_space[:,None]+.17*overhead)
            bounce=gain[...,None]*np.array([.193,.207,.218])
            bounce+=overhead[...,None]*[.046,.036,.014]
            bounce+=cool[:,None,None]*[.002,.010,.038]
            # Probes along the outer ramp already receive open sky.
            outside=(abs(centers[:,0])>=550)&(abs(centers[:,0])<930)&(abs(centers[:,1])>=1310)
            bounce[outside]*=.62
        # A narrow part of the old mid and last volume extends across
        # the physical threshold into the new rooms. Use the original
        # energy once at every selected position, even on that overlap.
        original_data=np.frombuffer(s.v.lumps[channel],'u1').reshape(-1,28)
        assert np.array_equal(data[:,24:],original_data[:,24:])
        original=decode(original_data[selected,:24].copy().reshape(-1,4)).reshape(-1,6,3)
        color=original*.9+bounce
        values[selected,:24]=encode(color.reshape(-1,3)).reshape(-1,24)
        out[channel]=values.tobytes()
        print(f'{len(selected)} room probes on channel {channel}, mean intensity '
              f'{original.mean():.3f} -> {color.mean():.3f}')
    return out
