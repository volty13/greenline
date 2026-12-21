"""Second's fixed pedestal, pad and yard overlays on Process F12 (revision 106).

Everything on the deck uses the actual six planes of trigger_capture_area
177/180. There are no changes to capture entities, player collision or solids.
"""
import struct
import numpy as np

ORIGIN=(1664.,2176.,768.)
_SIZE={
    'sq_pad': (2048,2048,4.),
    'sq_front_red': (1024,1024,4.),
    'sq_front_blu': (1024,1024,4.),
    'sq_back': (1024,1024,4.),
    'sq_shell': (512,2048,4.),
    'sq_edge': (256,256,2.),
    'sq_under': (256,256,2.),
    'sq_panel': (1024,1024,4.),
    'sq_service': (256,512,4.),
}
# The physical centre and span of each original projection in RED coordinates.
# Keep one tower ID per end and the original exit numbers.
_INK={
      0:('sq_1',6163,(2624.,2432.,838.),(112,148)),
    151:('sq_1',10256,(2624.,2432.,838.),(112,148)),
    173:('sq_2',6889,(2624.,1804.,838.),(112,148)),
    152:('sq_2',9871,(2624.,1804.,838.),(112,148)),
     26:('sq_9',7252,(1808.,1376.,1232.),(161,222)),
     25:('sq_8',9347,(1808.,1376.,1232.),(161,222)),
}
_OFF={
    # Disable the logos on faces 1840 and 1799. yards.py hides the structures.
    86,88,
    # Factory paint and oversized logos on the skyline and exterior walls.
    1,27,28,38,39,40,41,42,43,44,48,54,55,56,57,58,59,60,84,87,92,93,
    94,95,96,98,99,100,149,150,153,154,155,156,174,175,176,177,178,
    179,180,182,183,184,185,209,
    # Stock stains, backlit equipment signage and the four local pickup patches.
    45,52,82,83,89,97,103,104,105,106,113,148,
}


def specs():
    d={k:('greenline/'+k,w,h,r,r) for k,(w,h,r) in _SIZE.items()}
    d.update({k:('greenline/'+k,512,512,1.,1.) for k,*_ in _INK.values()})
    return d


def select(s):
    # The diamond pedestal has small separate brush models for the underside
    # bracing and the narrow service door. Work in folded world coordinates.
    lo,hi=np.array([1408.,1976.,384.]),np.array([1920.,2376.,900.])
    mask=((s.low>=lo-.1)&(s.high<=hi+.1)).all(1)&(s.v.faces['disp']==-1)
    mask&=~np.char.startswith(s.v.mats,'tools')
    mask&=~((s.skins=='ground_04')&(s.nrm[:,2]>.5))
    result={}
    for i in np.flatnonzero(mask).tolist():
        name=s.skins[i]
        nx,ny,nz=s.nrm[i]
        x,y,z=s.ct[i]
        if nz>.9999 and abs(z-768.)<.01:
            k='sq_pad'
        elif name=='metaldoor001':
            k=('sq_front_red' if s.side[i]>0 else 'sq_front_blu') if nx<0 else 'sq_back'
        elif name=='steeldoor001':
            k='sq_service'
        elif name.startswith('concretewall') and abs(y-2272.)<.1 and ny>.99 and s.high[i,0]-s.low[i,0]>150:
            k='sq_panel'
        elif (name.startswith('concretewall') or name=='metaltrim01') and s.high[i,2]-s.low[i,2]>=40.:
            k='sq_shell'
        elif nz<-.5 or (740.<z<760. and s.model[i]):
            k='sq_under'
        else:
            k='sq_edge'
        result[i]=k
    assert len(result)==380,len(result)
    for i in (3720,3721,3863,3864):
        assert s.skins[i]=='metaldoor001'
        result[i]='sq_back'
    assert result[1232]==result[1267]=='sq_pad'
    assert not {3198,3199}.intersection(result)
    return result


def axes(s,i,k,sw,sh):
    """Provide one consistent world UV per family, with brush pivot included."""
    nx,ny,nz=s.nrm[i]
    a=np.zeros((2,4),'f')
    u0=v0=0.
    center=np.array(ORIGIN)
    if k=='sq_pad':
        a[0,0]=sw
        a[1,1]=-sh
        u0=v0=1024.
    elif k=='sq_shell':
        a[0,:2]=[-ny*sw,nx*sw]
        a[1,2]=-sh
        center[2]=832.
        u0=256.
    elif k in ('sq_front_red','sq_front_blu','sq_back','sq_service','sq_panel'):
        center=s.ct[i]
        a[0,:2]=[-ny*sw,nx*sw]
        a[1,2]=-sh
        w,h,_=_SIZE[k]
        u0,v0=w*.5,h*.5
    elif abs(nz)>.5:
        a[0,0]=sw
        a[1,1]=-sh
    else:
        a[0,:2]=[-ny*sw,nx*sw]
        a[1,2]=-sh
    a[:,3]=[u0,v0]-a[:,:3]@center
    a[:,:3]*=s.flip[i]
    a[:,3]+=a[:,:3]@s.pivot[i]
    return a


def retired():
    return set(_OFF)


def repainted():
    return set(_INK)


def overlays(base,keys,tx):
    """Change only the pre-audited exterior signs, preserving every receiver."""
    from passmarks.wayfind import axes as frame
    src=base.lumps[45]
    layer=bytearray(src)
    touched=set()
    for o in range(0,len(src),352):
        oid,ti,n=struct.unpack_from('<ihH',src,o)
        if oid not in _INK and oid not in _OFF:
            continue
        assert n&0x3fff and not str(base.names[base.tid[ti]]).startswith('greenline/'),oid
        touched.add(oid)
        if oid in _OFF:
            struct.pack_into('<H',layer,o+6,n&0xc000)
            continue
        k,receiver,center,span=_INK[oid]
        assert (receiver,)==struct.unpack_from(f'<{n&0x3fff}i',src,o+8)
        u,v,normal=frame(src,o)
        assert np.allclose(v,[0,0,-1]) and np.allclose(u,np.cross([0,0,1],normal))
        red=base.poly(receiver)[0][0]>0
        anchor=np.array(center)*([1,1,1] if red else [-1,-1,1])
        raw=base.lumps[6][ti*72:ti*72+68]+struct.pack('<i',tx.entry(k))
        struct.pack_into('<h',layer,o+4,tx.put(raw))
        struct.pack_into('<3f',layer,o+328,*anchor)
        w,h=span
        for j,(sx,sy) in enumerate(((-1,-1),(-1,1),(1,1),(1,-1))):
            struct.pack_into('<2f',layer,o+280+12*j,sx*w*.5,sy*h*.5)
    assert touched==retired()|repainted()
    return bytes(layer)
