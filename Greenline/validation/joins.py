"""Special-case registration checks against the actual packed VTF and Studio vertices."""
import struct
import numpy as np
from source_map import u32, dec
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks


def vtf_level(raw):
    w, h = struct.unpack_from('<HH',raw,16)
    channels = {0:4,2:3}[u32(raw,52)]
    return np.frombuffer(raw, np.uint8, count=w*h*channels,
                         offset=len(raw)-w*h*channels).reshape(h,w,channels)


def base_level(v, key):
    return vtf_level(v.zip.read('materials/greenline/gl_' + key + '.vtf'))


def mullion_offsets(image, fit, xyz):
    """Localize the narrow dark strips in an actual pane texture, in world units.

    The centre band avoids the perimeter trim. Interior lines are expected at
    the 128-unit white panel pitch. The affine fit covers negative U, mirroring
    and texture overscan. Omit outer frame edges near the model extents.
    """
    h,w = image.shape[:2]
    profile = image[h//5:h*4//5,:,:2].mean(axis=(0,2))
    highpass = gaussian_filter1d(profile,3.8) - profile
    ids = find_peaks(highpass,height=6,distance=14)[0]
    coords = np.polyval(fit, (ids+.5)/w)
    interior = coords[(coords > xyz.min()+1) & (coords < xyz.max()-1)]
    return (interior+64.) % 128. - 64.


def post_check(audit, ids):
    """Trace real horizontal reveals where the post beams intersect.

    Beam webs often end inside a larger flange. Testing matching outer edges
    alone misses these intersections, particularly the two four-unit returns.
    """
    post = ids[audit.key[ids]=='post']
    if not len(post):
        return None
    wall = ids[(audit.key[ids]=='wall') & (abs(abs(audit.centers[ids,0])-3008)<.2)]
    both = np.r_[post,wall]
    texture = base_level(audit.v,'post')
    h,w = texture.shape[:2]
    # vertical UV rows at one XY position mapped back into world height
    def reveal(i, x, y, lo, hi):
        u,v = audit.axes[i,:2,:]
        v0 = v[0]*x + v[1]*y + v[3]
        if audit.key[i] == 'wall':
            module = audit.dims[i,1]*.5
            z = (np.arange(-30,31)*module-v0)/v[2]
        else:
            col = int(np.floor(u[0]*x + u[1]*y + u[3])) % w
            signal = texture[:,col,2].astype(float)
            peaks,_ = find_peaks(signal, prominence=58., distance=24)
            rows = []
            for p in peaks:
                window = np.arange(max(0,p-4),min(h,p+5))
                weight = np.maximum(0.,signal[window]-28.)
                rows.append(np.average(window+.5,weights=weight))
            z = (np.array(rows)-v0)/v[2]
        return sorted(z[(z >= lo-.1) & (z <= hi+.1)].tolist())
    # Clip each contact line to the occupied Z interval of the other convex face.
    def heights(poly,x,y):
        tangent = np.ptp(poly[:,:2],axis=0).argmax()
        q = poly[:,tangent] - (x,y)[tangent]
        hits = poly[abs(q)<.005,2].tolist()
        for k in np.flatnonzero(q*np.roll(q,1)<0.):
            a,b = poly[k-1],poly[k]
            hits.append(a[2] + (b[2]-a[2]) * q[k-1]/(q[k-1]-q[k]))
        return (min(hits),max(hits)) if hits else (1.,-1.)
    seen = set()
    bad = []
    count, pairs, worst = 0,0,0.
    origin = audit.centers * audit.flip
    for i in post:
        poly = audit.polygons[i]
        for a,b in zip(poly, np.roll(poly,1,axis=0)):
            if np.linalg.norm((a-b)[:2])>.01 or abs(a[2]-b[2])<1.:
                continue
            x,y = np.round(a[:2],3)
            plane = ((a-origin[both])*audit.n[both]).sum(axis=1)
            normals = audit.n[both] @ audit.n[i]
            match = both[(abs(plane)<.01) & (abs(normals)<.9999)]
            for j in match:
                lo,hi = heights(audit.polygons[j],x,y)
                lo,hi = max(lo,min(a[2],b[2]),540.), min(hi,max(a[2],b[2]))
                key = (min(i,j),max(i,j),x,y,round(lo,2),round(hi,2))
                if key in seen or hi-lo<1.:
                    continue
                seen.add(key)
                l = reveal(i,x,y,lo,hi)
                r = reveal(j,x,y,lo,hi)
                if not l and not r:
                    continue
                pairs += 1
                offset = None
                if len(l)==len(r):
                    offset = float(np.max(np.abs(np.array(l)-np.array(r))))
                    count += len(l)
                    worst = max(worst,offset)
                if offset is None or offset > .55:
                    bad.append(dict(pair=[int(i),int(j)],xy=[float(x),float(y)],
                                    z_left=np.round(l,2).tolist(),z_right=np.round(r,2).tolist()))
    return dict(contacts=len(seen), active=pairs, lines=count, peak=round(worst,3), issues=bad)


def glass_models(audit):
    """Read the glass meshes used by both teams from the packaged VVD, MDL and sprp."""
    v = audit.v
    _,paths,_,n,raw = v.parse_props()
    table = {}
    sheets = []
    for index in range(n):
        x,y,z,p,yaw,r,idx = struct.unpack_from('<6fH',raw,index*72)
        key = paths[idx]
        if not key.split('/')[-1][:-4].startswith(('tr_bay_','tr_canopy','tr_north','tr_south',
                                                    'tr_orchard','tr_west_','gd_glazing')):
            continue
        if key not in table:
            mdl = v.zip.read(key)
            vvd = v.zip.read(key[:-4]+'.vvd')
            if u32(vvd,48) or u32(mdl,232) != 1:
                raise ValueError(f'Unsupported body or LOD variation on {key}')
            vertices = np.frombuffer(vvd, '<f', count=12*u32(vvd,16),
                                     offset=u32(vvd,56)).reshape(-1,12)
            num,offset = struct.unpack_from('<II',mdl,204)
            mats = [dec(mdl[k+u32(mdl,k):]) for k in range(offset,offset+num*64,64)]
            body = u32(mdl,236)
            model = body+u32(mdl,body+12)
            num,off = struct.unpack_from('<II',mdl,model+72)
            table[key] = []
            for k in range(model+off,model+off+116*num,116):
                mat,_,length,first = struct.unpack_from('<4i',mdl,k)
                if mats[mat] not in ('tr_alloy','gd_falloff'):
                    table[key].append((mats[mat], vertices[first:first+length]))
        if p or r:
            raise ValueError(f'Unsupported pitched glass prop {index}')
        sign = 1 if x>0 else -1
        c,s = np.cos(np.radians(yaw)),np.sin(np.radians(yaw))
        spin = np.array([[c,-s,0],[s,c,0],[0,0,1]])
        for mat,mesh in table[key]:
            world = (mesh[:,4:7] @ spin.T + [x,y,z]) * [sign,sign,1]
            sheets.append((index,sign,key,mat,world,mesh[:,10:12]))
    errors = []
    phases = {}
    mirror_count = 0
    sight = []
    mullions = {}
    for index,sign,key,mat,points,uv in sheets:
        if not np.isfinite(uv).all() or np.max(np.abs(uv-.5))>.5001:
            errors.append(f'Out-of-range {mat} UV on {index}')
        if sign < 0:
            continue
        twins = [p for p in sheets if p[1] < 0 and p[2:4] == (key,mat)
                 and np.allclose(points,p[4],atol=.01) and np.allclose(uv,p[5],atol=.0001)]
        if len(twins)!=1:
            errors.append(f'No unique reflected mesh for {index} {mat}')
        else:
            mirror_count += 1
        if not mat.startswith('tr_'):
            continue
        # The transom slopes. Horizontal U must still interpolate across the fold.
        axis = np.ptp(points[:,:2],axis=0).argmax()
        xyz = points[:,axis]
        fit = np.polyfit(uv[:,0], xyz, 1)
        residual = float(np.max(abs(np.polyval(fit,uv[:,0])-xyz)))
        phases.setdefault(mat,[]).append(round(residual,4))
        texture = vtf_level(v.zip.read('materials/models/greenline/'+mat+'.vtf'))
        delta = mullion_offsets(texture, fit, xyz)
        peak = round(float(np.max(abs(delta))),3) if len(delta) else None
        mullions[str(index)] = dict(material=mat, lines=len(delta), peak=peak,
                                    review=peak is None or peak>.7)
        if residual>.05:
            errors.append(f'{index} {mat} shifted at the fold by {residual:.2f} units')
        if mat == 'tr_transom':
            sight.append(float(points[:,0].max()))
    # Native office doors face into the gallery at x=4223, one unit off the wall.
    door = (abs(audit.centers[:,0])-4223.)**2 < .04
    door &= (audit.key=='white') & (abs(audit.centers[:,1])<520)
    gap = None
    if door.any() and sight:
        gap = round(float(abs(audit.centers[door,0]).min()-max(sight)),3)
        if gap < .05:
            errors.append(f'Upper gallery door clips glass by {-gap:.3f} units')
    return dict(sheets=len(sheets), verified_pairs=mirror_count, residual_units=phases, mullions=mullions,
                upper_door_clearance=gap, issues=errors)

