"""Independent Greenline floor check for the paired RED and BLU reflections."""
import re
import struct
import numpy as np


RED = 'greenline/gl_bowl'
BLU = 'greenline/gl_bowl_b'


def bowl_layout(v):
    """Retain pre-split builds. Validate the BLU variant before treating its UVs as RED."""
    if BLU not in v.names:
        return None
    ids = np.flatnonzero(np.isin(v.mats, (RED,BLU)))
    variant = v.mats[ids] == BLU
    if not variant.any() or variant.all():
        raise ValueError('Both RED and BLU floor materials must be assigned')
    tx = v.faces['tx'][ids]
    dims = np.frombuffer(v.lumps[2], '<i').reshape(-1,8)[v.tid[tx],4:8]
    if not np.all(dims == dims[0]):
        raise ValueError('Bowl texture dimensions differ on BLU')
    x = v.verts[v.sidx[v.faces['first'][ids]],0]
    wrong = (x < 0) != variant
    if wrong.any():
        raise ValueError(f'Wrong team reflection on floor faces {ids[wrong][:8].tolist()}')
    # The bowl is a flat world brush in both rooms. Map the BLU axes to RED
    # and require a common projection, allowing only whole UV cycles.
    axes = v.tinfo[tx,:8].astype(float).reshape(-1,2,4)
    axes[variant,:,:2] *= -1.
    diff = axes - axes[0]
    size = dims[:,:2]
    diff[:,:,3] -= np.rint(diff[:,:,3]/size)*size
    if np.max(abs(diff)) > .0001:
        raise ValueError('Bowl UV projection differs between floor faces')
    return dict(red=int((~variant).sum()), blu=int(variant.sum()))


def cube_mips(raw):
    """RGB888 or RGBA8888 mips largest first, including the legacy sphere."""
    w,h,flags,frames,first = struct.unpack_from('<HHIHH',raw,16)
    channels = {0:4,2:3}.get(struct.unpack_from('<I',raw,52)[0])
    if (raw[:4]!=b'VTF\0' or not flags & 0x4000 or w!=h or w<2 or frames!=1 or not channels):
        raise ValueError('Expected single-frame RGB floor cubemap')
    sides = 6 if first==65535 else 7
    count = raw[56]
    if not 0 < count <= w.bit_length():
        raise ValueError('Bad floor cubemap mip count')
    offset = len(raw)
    mips = []
    for level in range(count):
        n = w >> level
        length = sides*n*n*channels
        offset -= length
        pixels = np.frombuffer(raw,'u1',count=length,offset=offset)
        mips.append(pixels.reshape(sides,n,n,channels)[:,:,:,:3])
    return mips


def border_differences(faces):
    """Estimate the discontinuity at the 12 cube edges in 8-bit RGB levels.

    Cubemap samples lie half a texel inside each edge. Extrapolate the last two
    samples in the normal direction to the shared boundary to reduce gradient bias.
    """
    def directions(u,v):
        return [(1,-v,-u),(-1,-v,u),(u,1,v),(u,-1,-v),(u,-v,1),(-u,-v,-1)]
    borders = {}
    for i,face in enumerate(faces[:6].astype('f')):
        for u,v,line in ((None,-1,1.5*face[0]-.5*face[1]),
                         (None,1,1.5*face[-1]-.5*face[-2]),
                         (-1,None,1.5*face[:,0]-.5*face[:,1]),
                         (1,None,1.5*face[:,-1]-.5*face[:,-2])):
            a,b = (directions(u or k,v or k)[i] for k in (-1,1))
            if a>b:
                a,b,line = b,a,line[::-1]
            borders.setdefault((a,b),[]).append(line)
    return np.array([abs(first-second) for first,second in borders.values()])


def check_probes(load):
    """Require a shared floor image, separate cubemaps and the correct room rotation."""
    cubes = []
    names = []
    for mat in (RED,BLU):
        data = load('materials/'+mat+'.vmt').decode('utf-8-sig').lower()
        keys = dict(re.findall(r'(?m)^\s*"?\$(basetexture|envmap)"?\s+"?([^"\s]+)',data))
        if keys.get('basetexture') != RED:
            raise ValueError(f'{mat} needs the common RED/BLU floor basetexture')
        name = keys.get('envmap','')
        if not name.startswith('greenline/') or '..' in name or name in names:
            raise ValueError('Both floor materials need distinct Greenline cubemaps')
        names.append(name)
        cubes.append(cube_mips(load('materials/'+name+'.vtf')))
    red,blu = (levels[0] for levels in cubes)
    if red.shape != blu.shape or len(cubes[0]) != len(cubes[1]):
        raise ValueError('Floor cubemap sizes differ between teams')
    # Rotation about world Z exchanges +/-X and +/-Y and turns every image
    # upside down, including the legacy Source 7.2 sphere when present.
    remap = [1,0,3,2,4,5,6][:len(red)]
    delta = max(int(np.max(abs(a[remap,::-1,::-1].astype('i2')-b))) for a,b in zip(*cubes))
    diffs = np.concatenate([border_differences(cube) for cube in (red,blu)])
    return dict(size=red.shape[1], faces=len(red), mips=len(cubes[0]), rotation_error=delta,
                border_peak=float(diffs.max()), border_p99=round(float(np.quantile(diffs,.99)),2))

