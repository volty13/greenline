"""Read-only cross-finish edge survey for the Process F12 Greenline rooms.

From Greenline, use kit/python-portable/python.exe -B validation/transitions.py
Optionally pass another BSP, --native qa/release, --focus 6682, or --json.
Use --same-light to also isolate lightmap steps at identical-material edges.
Nothing is written to disk. Values are estimates on an 8-bit RGB scale.
"""
from pathlib import Path
import argparse
from collections import Counter
import hashlib
import json
import re
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/'kit')]
from edges import Survey, shared_segments
from joins import vtf_level
from source_map import VMap

DEFAULT = HERE.parents[1]/'outputs/Greenline/tf/maps/cp_process_f12.bsp'
LUMA = np.array([.2126,.7152,.0722])
WALL = {'wall','band','clerestory','overdoor','pier','pier_back','brow','pier_cap','pier_rear'}
FLOOR = {'bowl','walk_a','walk_b','floor','deck','slope','lip_a','lip_b','ramp'}
MASKED = {'grate','truss','glassclear','boothglass','frost','void'}


def category(keys, mid):
    pair = set(keys)
    if mid[2] < 430:
        return 'pit'
    if pair.intersection(MASKED):
        return 'masked'
    if 'post' in pair or 'glass' in pair:
        return 'accent'
    if pair.intersection(('clerestory','overdoor','brow')):
        return 'fascia'
    if pair.issubset(WALL):
        return 'wall'
    if pair.issubset(FLOOR) or any(t.startswith('wing_') for t in keys):
        return 'floor'
    if pair.intersection(('trim','white')) and pair.intersection(('wall','band')):
        return 'frames'
    if pair.intersection(('trim','white')):
        return 'trim'
    return 'other'


def difference(rgb):
    # Pure luma would miss green-to-white transitions of similar brightness.
    return np.maximum(abs(rgb @ LUMA),.625*abs(rgb).max(axis=-1))


def available(poly,p,direction,normal):
    """Distance to the next convex polygon boundary along an inward ray."""
    sides = np.cross(normal,np.roll(poly,-1,axis=0)-poly)
    sides *= np.sign(((poly.mean(axis=0)-poly)*sides).sum(axis=1))[:,None]
    speed = sides@direction
    exits = speed < -1e-5
    if not exits.any():
        return np.full(len(p),0.)
    left = ((p[:,None,:]-poly[None,exits,:])*sides[None,exits,:]).sum(axis=2)
    return np.maximum(0.,np.min(left/-speed[None,exits],axis=1))


def points(audit,i,j,a,b):
    """Stay on both faces even at T-junctions and tapered ramp caps."""
    length = float(np.linalg.norm(b-a))
    n = max(3,int(np.ceil(length)))
    p = a+(b-a)*((np.arange(n)+.5)/n)[:,None]
    d = np.cross(audit.n[i],b-a)
    d /= np.linalg.norm(d)
    d *= np.sign((audit.polygons[i].mean(0)-a)@d)
    if (audit.polygons[j].mean(0)-a)@d >= -.001:
        return None
    depth = np.minimum(available(audit.polygons[i],p,d,audit.n[i]),
                       available(audit.polygons[j],p,-d,audit.n[j]))
    good = depth > .25
    if not good.any():
        return None
    p = p[good]
    # Two interior samples, the outer one three times as far from the seam.
    r = np.minimum(1.25,depth[good]*.29)[:,None] * d
    return p,r


def albedo(audit,ids,world):
    """Resolve the actual VMT basetexture. Some variants share a base image."""
    v = audit.v
    sample = np.zeros((len(ids),3),float)
    material = v.tid[v.faces['tx'][ids]]
    for tid in np.unique(material):
        name = v.names[tid]
        rows = np.flatnonzero(material==tid)
        vmt = v.zip.read('materials/'+str(name)+'.vmt').decode('utf-8-sig')
        tx = re.search(r'(?im)^\s*"?\$basetexture"?\s+"?([^"\s]+)',vmt)
        if tx is None:
            raise ValueError(f'No basetexture on {name}')
        key = tx[1].lower().replace('\\','/')
        tex = vtf_level(v.zip.read('materials/'+key+'.vtf'))
        dims = np.array(tex.shape[1::-1])
        uv = audit.uv(ids[rows],world[rows])*(dims/audit.dims[ids[rows]])-.5
        floor = np.floor(uv).astype(int)
        x,y = (floor%dims).T
        x1,y1 = ((floor+1)%dims).T
        r,t = (uv-floor).T[:,:,None]
        lo = tex[y,x,:3]*(1-r)+tex[y,x1,:3]*r
        hi = tex[y1,x,:3]*(1-r)+tex[y1,x1,:3]*r
        sample[rows] = lo*(1-t)+hi*t
    return sample


def gain(audit,ids,xyz,lump):
    """Bilinear irradiance from packed RGBExp32s, with no clipping before albedo."""
    f = audit.v.faces[ids]
    ax = audit.axes[ids,2:]
    uv = (ax[:,:,:3]*xyz[:,None,:]).sum(2)+ax[:,:,3]-f['lmin']
    uv = np.clip(uv,0.,f['lsize'])
    floor = np.floor(uv).astype(int)
    x,y = floor.T
    x1,y1 = np.minimum(floor+1,f['lsize']).T
    r,t = (uv-floor).T[:,:,None]
    def tap(a,b):
        return audit.rgb[lump][f['lofs']//4+a+b*(f['lsize'][:,0]+1)]
    lo = tap(x,y)*(1-r)+tap(x1,y)*r
    hi = tap(x,y1)*(1-r)+tap(x1,y1)*r
    return ((lo*(1-t)+hi*t)/(366. if lump==53 else 333.06))**(1/2.2)


def streak(values,threshold):
    jumps = np.flatnonzero(np.diff(np.r_[False,values>=threshold,False]))
    return int(np.max(jumps[1::2]-jumps[::2],initial=0))


def calculate(audit,batches,store_color=False,exact_light=False):
    """Estimate a true step by extrapolating from each side to the seam.

    Taking the lesser of the nearby and extrapolated differences suppresses
    smoothly varying gradients and isolated dark grout. Report raw texture and
    illumination independently, since a brighter texture may cancel a darker bake.
    """
    if not batches:
        return
    starts = np.cumsum([0]+[len(p) for _,p,r in batches])
    p = np.concatenate([p for _,p,r in batches])
    r = np.concatenate([r for _,p,r in batches])
    left,right = np.repeat([q['faces'] for q,p,r in batches],np.diff(starts),axis=0).T
    if exact_light:
        # Multiplying by the same edge albedo on both sides isolates differences
        # at a shared point, even when grout or ornament spans the boundary.
        tex = albedo(audit,left,p)
        for mode,lump in [('hdr',53),('ldr',8)]:
            step = (gain(audit,left,p,lump)-gain(audit,right,p,lump))*tex
            jump = difference(step)
            for (row,_,_),lo,hi in zip(batches,starts,starts[1:]):
                span = jump[lo:hi]
                median = round(float(np.median(span)),2)
                row[mode] = dict(median=median,p90=round(float(np.percentile(span,90)),2),
                                 peak=round(float(span.max()),2),run4=streak(span,4.),
                                 run12=streak(span,12.),light_only=median)
                if mode=='hdr':
                    row['paint_only'] = None
                    row['peak_at'] = p[lo+int(np.argmax(span))].round(1).tolist()
                    row['impact'] = round(float(np.maximum(span-3.,0.).mean()*np.sqrt(len(span))),1)
                    if store_color:
                        row['_step'] = step[lo:hi]
        return
    ids = np.concatenate((left,right,left,right))
    xyz = np.vstack((p+r,p-r,p+3*r,p-3*r))
    tex = albedo(audit,ids,xyz)
    first,second,_,_ = np.split(tex,4)
    paint = difference(first-second)
    for mode,lump in [('hdr',53),('ldr',8)]:
        light = gain(audit,ids,xyz,lump)
        l1,l2,_,_ = np.split(light,4)
        only_light = difference((l1-l2)*.5*(first+second))
        one,two,three,four = np.split(np.clip(tex*light,0.,255.),4)
        near = one-two
        boundary = 1.5*near-.5*(three-four)
        jump = np.minimum(difference(near),difference(boundary))
        for (row,_,_),lo,hi in zip(batches,starts,starts[1:]):
            span = jump[lo:hi]
            row[mode] = dict(median=round(float(np.median(span)),2),
                             p90=round(float(np.percentile(span,90)),2),
                             run4=streak(span,4.),run12=streak(span,12.),
                             light_only=round(float(np.median(only_light[lo:hi])),2))
            if mode=='hdr':
                row['paint_only'] = round(float(np.median(paint[lo:hi])),2)
                loc = lo+int(np.argmax(span))
                row['peak_at'] = p[loc].round(1).tolist()
                row['impact'] = round(float(np.maximum(span-3.,0.).mean()*np.sqrt(len(span))),1)
                if store_color:
                    row['_step'] = boundary[lo:hi]


def survey(audit,side,same_light=False):
    v = audit.v
    # Compare every changed brush to its neighbors, including stock doorways.
    ids = np.flatnonzero((audit.sign==side)&(abs(audit.centers[:,0])>1900))
    i,j,a,b = shared_segments(ids,audit.polygons)
    same_plane = (audit.n[i]*audit.n[j]).sum(1)>.99999
    diff = v.mats[i]!=v.mats[j]
    mixed = (audit.custom[i]|audit.custom[j]) & same_plane & diff
    same = audit.custom[i] & audit.custom[j] & same_plane & ~diff
    hits = np.flatnonzero(mixed | (same & same_light))
    batches = []
    skipped = Counter()
    stock = []
    for h in hits:
        m,n = int(i[h]),int(j[h])
        keys = [str(audit.key[m]),str(audit.key[n])]
        row = dict(faces=[m,n],materials=keys,start=a[h].round(3).tolist(),
                   end=b[h].round(3).tolist(),length=round(float(np.linalg.norm(b[h]-a[h])),2))
        if not audit.custom[m] or not audit.custom[n]:
            if any(w=='void' or w.startswith('tools') for w in keys):
                skipped['nonrendering'] += 1
            else:
                stock.append(row)
            continue
        if min(v.faces['lofs'][m],v.faces['lofs'][n])<0:
            skipped['unlit'] += 1
            continue
        pair = points(audit,m,n,a[h],b[h])
        if pair is None:
            skipped['overlap_or_sliver'] += 1
            continue
        row['category'] = category(keys,(a[h]+b[h])*.5)
        if same[h]:
            if row['category'] in ('pit','masked'):
                skipped['same_in_pit_or_masked'] += 1
                continue
            row['same_light'] = True
        batches.append((row,*pair))
    return dict(total=int(mixed.sum()),stock=stock,skipped=dict(skipped)),batches


def poses(folder,route):
    """Use logged poses when available, otherwise infer eyes from setpos_exact routes."""
    cameras = {'wideview':np.array([2920.,848.,644.03,.956,35.997,0.]),
               'mirror':np.array([-2920.,-848.,644.03,.956,-143.998,0.])}
    records = []
    for line in route.read_text().splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        name,cmd = line.split(':',1)
        records.append(name)
        match = re.search(r'setpos_exact ([-.\d ]+);\s*setang ([-.\d ]+)',cmd)
        if match:
            eye = np.fromstring(match[1]+' '+match[2],sep=' ')
            eye[2] += 68.
            cameras[name] = eye
    log = folder/'console.log'
    if log.exists():
        shots = re.findall(r'setpos ([\d.\- ]+);setang ([\d.\- ]+)',log.read_text(encoding='latin1'))
        for label,(pos,ang) in zip(['play','wideview','mirror']+records,shots):
            if label!='play':
                cameras[label] = np.fromstring(pos+' '+ang,sep=' ')
    return cameras


def native(audit,out,folder,route):
    """Advisory screenshot comparison. Brush ownership omits static model occlusion."""
    from PIL import Image
    from visibility import brush_geometry, project
    from edge_views import samples
    geometry = brush_geometry(audit.v)
    geometry[2][audit.key=='void'] = False
    for label,eye in poses(folder,route).items():
        path = folder/(label+'.png')
        team = 'RED' if eye[0]>0 else 'BLU'
        if team not in out or not path.is_file() or label in ('outside','mid'):
            continue
        side = 1 if team=='RED' else -1
        owner = project(geometry,side,eye,width=1280)
        with Image.open(path) as frame:
            image = np.asarray(frame.convert('RGB'))
            w,h = frame.size
        for row in out[team]['edges']+out[team].get('same',[])+out[team].get('stock',[]):
            if row['length'] < 5.:
                continue
            i,j = row['faces']
            path3d = np.linspace(row['start'],row['end'],max(int(row['length']*2),24))
            uv,depth = samples(eye,path3d*[side,side,1],w,h)
            mask = (depth>2.) & ((uv>=7)&(uv<[w-7,h-7])).all(1)
            uv = uv[mask]
            if len(uv)<4:
                continue
            dx,dy = uv[-1]-uv[0]
            span = np.hypot(dx,dy)
            if span < 8.:
                continue
            d = np.array([dy,-dx])/span
            center,_ = samples(eye,audit.centers[[i]],w,h)
            if (center[0]-uv[0])@d < 0:
                d *= -1
            def owned(distance):
                x,y = ((uv+distance*d)*[owner.shape[1]/w,owner.shape[0]/h]).astype(int).T
                return owner[y,x]
            clear = (owned(2.5)==i)&(owned(-2.5)==j)
            if clear.sum()<5:
                continue
            def color(distance):
                x,y = (uv+distance*d).astype(int).T
                return image[y,x].astype(float)
            # A prop crossing the projected line, or a narrow grout groove,
            # can look like a step. Require matching direction and magnitude.
            close = color(1.5)-color(-1.5)
            wide = color(3.5)-color(-3.5)
            near = difference(close)
            far = difference(wide)
            present = clear & (near>=.56*far) & (near>=4.) & (far>=4.)
            present &= (close*wide).sum(1)>0.
            if '_step' in row:
                # Stock materials are external to the BSP. For these, report
                # only a screenshot difference without a prediction filter.
                signal = row['_step']
                slot = np.rint(np.linspace(0,len(signal)-1,len(mask))[mask]).astype(int)
                expected = signal[slot]
                scale = difference(expected)
                orientation = (expected*close).sum(1)
                norm = np.linalg.norm(expected,axis=1)*np.linalg.norm(close,axis=1)
                present &= (orientation>.5*norm) & (scale>=2.5) & (near<=2.5*scale+4.)
            length = np.linalg.norm(np.diff(uv,axis=0),axis=1)
            width = float(length[present[1:] & present[:-1]].sum())
            if width < 6.:
                continue
            row.setdefault('native',[]).append(dict(view=label,px=round(width,1),
                at=np.median(uv[present],axis=0).round().astype(int).tolist(),
                delta=round(float(np.median(near[present])),1)))
    for team in ('RED','BLU'):
        stats = out.get(team,{})
        for row in stats.get('edges',[])+stats.get('same',[]):
            row.pop('_step',None)


def position(p):
    return '('+','.join(f'{v:.1f}'.removesuffix('.0') for v in p)+')'


def describe(row):
    head = '/'.join(map(str,row['faces']))+' '+'/'.join(row['materials'])
    geometry = position(row['start'])+'..'+position(row['end'])
    if 'hdr' not in row:
        return f'{head} {geometry}'
    hdr = row['hdr']
    if row.get('same_light'):
        return (f'light   {head} {geometry}  '
                f'{hdr["median"]:5.1f}/{hdr["p90"]:5.1f} '
                f'{hdr["run4"]:3}/{hdr["run12"]:3}  '
                f'peak {hdr["peak"]:5.1f}  LDR {row["ldr"]["median"]:5.1f}')
    return (f'{row["category"]:7} {head} {geometry}  '
            f'{hdr["median"]:5.1f}/{hdr["p90"]:5.1f} '
            f'{hdr["run4"]:3}/{hdr["run12"]:3}  '
            f'{row["paint_only"]:5.1f}/{hdr["light_only"]:5.1f} '
            f'LDR {row["ldr"]["median"]:5.1f}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bsp',type=Path,nargs='?',default=DEFAULT)
    parser.add_argument('--json',action='store_true',help='Print all comparisons as JSON to stdout')
    parser.add_argument('--limit',type=int,default=5,help='Rows per category and team, default five')
    parser.add_argument('--focus',type=int,nargs='+',help='Report all contacts on these face IDs')
    parser.add_argument('--team',choices=('RED','BLU'))
    parser.add_argument('--same-light',action='store_true',
                        help='Also isolate same-material lightmap steps outside pits and masked faces')
    parser.add_argument('--native',type=Path,help='Optional native screenshot folder')
    parser.add_argument('--route',type=Path,default=HERE.parent/'qa/release.txt')
    args = parser.parse_args()
    v = VMap(args.bsp)
    audit = Survey(v)
    out = {'sha256':hashlib.sha256(v.raw).hexdigest()}
    all_batches = []
    same_batches = []
    for team,side in [('RED',1),('BLU',-1)]:
        if args.team and args.team!=team:
            continue
        stats,batches = survey(audit,side,args.same_light)
        all_batches.extend(q for q in batches if not q[0].get('same_light'))
        same_batches.extend(q for q in batches if q[0].get('same_light'))
        stats['edges'] = [q[0] for q in batches if not q[0].get('same_light')]
        if args.same_light:
            stats['same'] = [q[0] for q in batches if q[0].get('same_light')]
        out[team] = stats
    calculate(audit,all_batches,store_color=bool(args.native))
    calculate(audit,same_batches,store_color=bool(args.native),exact_light=True)
    if args.native:
        native(audit,out,args.native,args.route)
    if args.json:
        print(json.dumps(out))
        return
    print('Packed BSP',out['sha256'][:12],'| World coordinates normalized to RED')
    print('HDR median/p90, runs >=4/12 (~units), paint/light separately, LDR median. Estimates out of 255.')
    print('Masked, accent, trim and platform borders may be deliberate. Props and reflections omitted.')
    for team in ('RED','BLU'):
        if team not in out:
            continue
        stats = out[team]
        rows = stats['edges']
        print(team,stats['total'],'mixed spans,',len(rows),'sampled,',len(stats['stock']),
              'stock contacts (screen only), skipped',stats['skipped'])
        if args.same_light:
            print('Additional same-finish lightmap spans',len(stats['same']))
        if args.focus:
            selected = [q for q in rows+stats['stock']+stats.get('same',[])
                        if set(args.focus).intersection(q['faces'])]
        else:
            selected = []
            for group in ('wall','fascia','floor','frames','trim','other','accent','masked','pit'):
                ranked = sorted((q for q in rows if q['category']==group),
                                key=lambda q:-q['impact'])
                selected.extend(ranked[:args.limit])
            if args.same_light:
                selected.extend(sorted(stats['same'],key=lambda q:-q['impact'])[:args.limit])
            if args.native:
                seen = [q for q in stats['stock'] if q.get('native')]
                selected.extend(sorted(seen,key=lambda q:-max(h['px'] for h in q['native']))[:args.limit])
        for row in selected:
            print(describe(row))
            for hit in sorted(row.get('native',[]),key=lambda q:-q['px'])[:2]:
                print(f'  {hit["view"]} {hit["at"]} {hit["px"]}px at {hit["delta"]}/255')


if __name__=='__main__':
    main()
