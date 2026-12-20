"""Read the actual packed Last surfaces. Compare edge UVs, baked RGB and mirrored faces.

Run from Greenline with kit/python-portable/python.exe -B validation/edges.py build/cp_process_f12.bsp
Use --summary validation/summary.json for totals or --json validation/edges.json
to keep all candidates. Nothing is written by default.
Measurement uses Source units for world distance and native texels for UV errors.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'kit')]
from source_map import VMap
from visibility import brush_geometry
from joins import post_check, glass_models, base_level
from reflections import BLU, bowl_layout, check_probes


# Visible joint repeats in Source units, as distinct from the full grain/finish repeats.
PITCH = dict(wall=(128,128), floor=(128,128), deck=(128,128), bowl=(128,128), band=(128,128), lime=(128,128),
             skirt=(128,128), ramp=(32,32), porcelain=(32,32), ceiling=(64,64),
             slope=(32,32), brow=(128,128), glass=(64,128), grate=(64/12,8), shutter=(0,8))
GROUPS = ({'lime','wall','band','skirt','brow'}, {'floor','deck','bowl','ramp','slope','porcelain','ceiling'})
LABELS = ['RED', 'BLU']
SUN_PITCH={'clerestory':128,'pier':128,'pier_back':128,'overdoor':128,
           'lip_a':128,'lip_b':128,
           **{'walk_'+s:128 for s in 'ab'},**{'wing_'+s:32 for s in 'abcdef'},
           **{'return_'+s:32 for s in 'ewns'},**{'plinth_'+s:32 for s in 'ab'}}
for panel,period in SUN_PITCH.items():
    PITCH[panel]=(period,period)
    GROUPS[int(panel not in ('clerestory','pier','pier_back','overdoor'))].add(panel)
DENSITY={'bowl':2.,'grate':8.,'clerestory':2.,'overdoor':2.,'lip_a':2.,'lip_b':2.}


def material_id(name):
    if name == BLU:
        return 'bowl'
    return str(name).removeprefix('greenline/gl_')


def shared_segments(face_ids, polygons):
    """Match collinear overlapping spans, including T junctions and split brush edges."""
    start = np.vstack([polygons[i] for i in face_ids])
    end = np.vstack([np.roll(polygons[i], -1, axis=0) for i in face_ids])
    face = np.repeat(face_ids, [len(polygons[i]) for i in face_ids])
    length = np.linalg.norm(end - start, axis=1)
    ok = length > .05
    start, end, face, length = start[ok], end[ok], face[ok], length[ok]
    direct = (end - start) / length[:, None]
    # Two clockwise brush windings run in opposite directions along a shared edge.
    offset = start - np.array([3456., 1280., 640.])
    perp = offset - (offset*direct).sum(1)[:, None] * direct
    line = np.column_stack((direct*1000., perp))
    opposite = np.column_stack((-direct*1000., perp))
    # Seed with a generous angular tolerance, then check exact endpoint distances.
    tree = cKDTree(line)
    matches = cKDTree(opposite).sparse_distance_matrix(tree, 2.75, output_type='coo_matrix')
    i, j = matches.row, matches.col
    ok = (i < j) & (face[i] != face[j])
    i, j = i[ok], j[ok]
    dot = lambda a, b: np.einsum('ij,ij->i', a, b)
    lo = np.maximum(0., dot(end[j] - start[i], direct[i]))
    hi = np.minimum(length[i], dot(start[j] - start[i], direct[i]))
    a = start[i] + lo[:,None] * direct[i]
    b = start[i] + hi[:,None] * direct[i]
    def distance(p):
        r = p - start[j]
        return np.linalg.norm(r - dot(r, direct[j])[:,None] * direct[j], axis=1)
    ok = (hi-lo > .05) & (distance(a) < .02) & (distance(b) < .02)
    return face[i[ok]], face[j[ok]], a[ok], b[ok]


class Survey:
    def __init__(self, v):
        self.v = v
        raw, self.centers, _ = brush_geometry(v)
        self.sign = np.where(self.centers[:,0] < 0, -1., 1.)
        self.flip = np.stack((self.sign, self.sign, np.ones_like(self.sign)), axis=1)
        self.polygons = [p*f for p, f in zip(raw, self.flip)]
        self.n = v.norm * self.flip
        self.key = np.array([material_id(k) for k in v.mats])
        self.custom = np.char.startswith(v.mats, 'greenline/') & (self.key != 'void')
        local = np.array([v.poly(i)[0] - p[0] for i, p in enumerate(raw)])
        axes = v.tinfo[v.faces['tx'], :16].astype(float).reshape(-1,4,4)
        axes[:, :, 3] += (axes[:, :, :3] * local[:, None, :]).sum(axis=2)
        axes[:, :, :3] *= self.flip[:,None,:]
        self.axes = axes
        self.dims = np.frombuffer(v.lumps[2], '<i').reshape(-1,8)[v.tid[v.faces['tx']], 4:6]
        self.brow_phase = 0.
        if np.any(self.key=='brow'):
            # Detect narrow repeated grout in the packed fascia independently
            # of the broad metallic trim stripe and the projected shadows.
            rows = base_level(v,'brow').mean(axis=(1,2))
            self.brow_phase = (np.argmax(gaussian_filter1d(rows,2.4)-rows)+.5)/4.
        self.rgb = {}
        for fld in (53,8):
            b = np.frombuffer(v.lumps[fld], np.uint8).reshape(-1,4)
            self.rgb[fld] = np.ldexp(b[:,:3].astype('f'), b[:,3:4].view(np.int8))

    def uv(self, i, p):
        a = self.axes[i,:2,:]
        return np.einsum('nij,nj->ni',a[:,:,:3],p) + a[:,:,3]

    def sample(self, fld, i, p):
        f = self.v.faces[i]
        a = self.axes[i,2:,:]
        uv = np.einsum('nij,nj->ni',a[:,:,:3],p) + a[:,:,3] - f['lmin']
        uv = np.clip(uv, 0., f['lsize'])
        low = np.floor(uv).astype(np.int32)
        high = np.minimum(low+1, f['lsize'])
        weight = uv - low
        def at(x,y):
            return self.rgb[fld][f['lofs']//4 + x[:,0] + y[:,1]*(f['lsize'][:,0]+1)]
        a = at(low,low) * (1.-weight[:,0:1]) + at(high,low) * weight[:,0:1]
        b = at(low,high) * (1.-weight[:,0:1]) + at(high,high) * weight[:,0:1]
        linear = a * (1.-weight[:,1:2]) + b * weight[:,1:2]
        # Reference 366 is gl_bowl's nominal neutral irradiance in the current bake.
        # This is a relative estimate. The optional capture pass checks actual RGB.
        return np.clip((linear / (366. if fld == 53 else 333.06)) ** (1./2.2) * 225.,0.,255.)

    def details(self, row, i, j, a, b):
        return dict(pair=[int(i[row]),int(j[row])], types=[str(self.key[i[row]]), str(self.key[j[row]])],
                    start=a[row].round(2).tolist(), end=b[row].round(2).tolist(),
                    length=round(float(np.linalg.norm(b[row]-a[row])),2))

    def survey(self, side):
        ids = np.flatnonzero(self.custom & (self.sign == side))
        i,j,a,b = shared_segments(ids, self.polygons)
        dot = np.einsum('ij,ij->i', self.n[i], self.n[j])
        coplanar = dot > .99999
        same = self.key[i] == self.key[j]
        length = np.linalg.norm(b-a, axis=1)
        ua, ub = self.uv(i,a), self.uv(i,b)
        va, vb = self.uv(j,a), self.uv(j,b)
        cross = np.cross(self.axes[ids,0,:3],self.axes[ids,1,:3])
        determinant = abs(np.einsum('ij,ij->i',cross,self.n[ids]))
        collapsed = ids[determinant < .001].tolist()
        # Compare absolute phase modulo a *single* texture cycle count per span.
        da = ua-va
        wrap = np.rint(da/self.dims[i]) * self.dims[i]
        uv = np.maximum(abs(da-wrap),abs(ub-vb-wrap)).max(1)
        failures = []
        for k in np.flatnonzero(coplanar & same & (uv > .05)):
            failures.append(dict(**self.details(k,i,j,a,b),texels=round(float(uv[k]),3)))
        # Different materials can share the same grout grid. Across a fold compare
        # only coordinates varying along the common edge, allowing a rotated axis.
        grid = []
        grid_checked = 0
        for k in np.flatnonzero(~(coplanar & same) & (length >= 8)):
            u, w = self.key[i[k]], self.key[j[k]]
            if u not in PITCH or w not in PITCH or (u != w and not any(u in g and w in g for g in GROUPS)):
                continue
            # Density is the physical paint pitch in the file. A custom face
            # projection may stretch that pitch, so do not divide by its axes.
            p = np.array([ua[k],ub[k]]) / DENSITY.get(u,4.)
            q = np.array([va[k],vb[k]]) / DENSITY.get(w,4.)
            if u == 'brow': p[:,1]-=self.brow_phase
            if w == 'brow': q[:,1]-=self.brow_phase
            ax = np.argmax(abs(p[1]-p[0]))
            bx = np.argmax(abs(q[1]-q[0]))
            if not PITCH[u][ax] or not PITCH[w][bx]:
                continue
            if min(abs(p[1,ax]-p[0,ax]), abs(q[1,bx]-q[0,bx])) < .1:
                continue
            if np.dot(p[1]-p[0],p[1]-p[0]) > 1.01*(p[1,ax]-p[0,ax])**2:
                continue  # Oblique tile edge, both axes cross this span.
            if np.dot(q[1]-q[0],q[1]-q[0]) > 1.01*(q[1,bx]-q[0,bx])**2:
                continue
            grid_checked += 1
            sense = np.sign((p[1,ax]-p[0,ax])*(q[1,bx]-q[0,bx]))
            period = min(PITCH[u][ax], PITCH[w][bx])
            difference = p[:,ax] - sense*q[:,bx]
            phase = np.max(abs(difference - np.rint(difference[0]/period)*period))
            if phase > .55:
                grid.append(dict(**self.details(k,i,j,a,b),coplanar=bool(coplanar[k]),
                                 phase=round(float(phase),3), pitch=period))
        # Sample shared lightmaps at one world unit intervals. A difference on a
        # coplanar edge between identical materials is independent of the albedo.
        rows = np.flatnonzero(coplanar & same & (length >= 4) &
                              (self.v.faces['lofs'][i] >= 0) & (self.v.faces['lofs'][j] >= 0))
        samples = np.ceil(length[rows]).astype(int)
        col = np.repeat(rows, samples)
        offset = np.repeat(np.cumsum(samples)-samples, samples)
        frac = ((np.arange(len(col)) - offset + .5)/np.repeat(samples,samples))[:,None]
        xyz = a[col] + (b[col]-a[col])*frac
        illum = {}
        for key, fld in [('HDR',53),('LDR',8)]:
            dx = abs(self.sample(fld,i[col],xyz) - self.sample(fld,j[col],xyz)) @ [.2126,.7152,.0722]
            labels = []
            starts = np.cumsum(samples)-samples
            for k, start, num in zip(rows,starts,samples):
                diff = dx[start:start+num]
                if diff.max() < 12.:
                    continue
                count = np.count_nonzero(diff > 12.)
                if count < 4:
                    continue
                labels.append(dict(**self.details(k,i,j,a,b), peak=round(float(diff.max()),1),
                                   mean=round(float(diff.mean()),1), extent=int(count),
                                   at=xyz[start+diff.argmax()].round(1).tolist()))
            illum[key] = dict(samples=len(col), p95=round(float(np.quantile(dx,.95)),2),
                              p99=round(float(np.quantile(dx,.99)),2),
                              issues=sorted(labels,key=lambda q:-q['extent']*q['peak']))
        group_sizes = Counter(self.key[i[coplanar & same]].tolist())
        return dict(faces=len(ids), shared_spans=len(i), coplanar_same=int((coplanar&same).sum()),
                    collapsed=collapsed,post=post_check(self,ids),
                    by_surface=dict(group_sizes), uv_failures=failures, grid_checked=grid_checked,
                    grid_issues=sorted(grid,key=lambda q:-q['length']), light=illum)

    def mirrors(self):
        # BSP splitting is asymmetric. Test a point in every canonical face in
        # each direction by exact containment on the other team's physical plane.
        results = []
        for sign in (1,-1):
            main = np.flatnonzero(self.custom & (self.sign == sign))
            mirror = np.flatnonzero(self.custom & (self.sign == -sign))
            pos = self.centers * self.flip
            plane = np.column_stack((self.n * 1000., np.einsum('ij,ij->i',self.n,pos)))
            slots = cKDTree(plane[mirror]).query_ball_point(plane[main],.15)
            lo = np.array([p.min(0) for p in self.polygons])-.15
            hi = np.array([p.max(0) for p in self.polygons])+.15
            issues = []
            matched = []
            for slot, i in zip(slots,main):
                p = pos[i]
                cand = mirror[slot]
                ok = np.all((p >= lo[cand]) & (p <= hi[cand]),axis=1)
                other = []
                for j in cand[ok]:
                    q = self.polygons[j]
                    turns = np.cross(np.roll(q,-1,axis=0)-q,p-q) @ self.n[j]
                    if turns.min() >= -.03 or turns.max() <= .03:
                        other.append(int(j))
                same = [j for j in other if self.key[i] == self.key[j]]
                if same:
                    matched.append((i,same[0]))
                else:
                    issues.append(dict(face=int(i), key=str(self.key[i]), at=p.round(1).tolist(),
                                       other=other, types=self.key[other].tolist()))
            i,j = np.array(matched).T
            # Some original mirrored models differ by 1/16 unit on a normal.
            # Compare projected U/V at a common anchor and the two derivatives
            # in its tangent plane. A mirrored texture can happen to agree at
            # the midpoint while scrolling in the opposite direction.
            offset = self.uv(i,pos[i]) - self.uv(j,pos[i])
            error = abs(offset - self.dims[i] * np.rint(offset / self.dims[i])).max(axis=1)
            normal = self.n[i,None,:]
            delta = self.axes[i,:2,:3] - self.axes[j,:2,:3]
            along = delta - normal*(normal*delta).sum(axis=2,keepdims=True)
            drift = np.linalg.norm(along,axis=2).max(axis=1)
            phase = [dict(pair=[int(i[k]),int(j[k])],key=str(self.key[i[k]]),texels=round(float(error[k]),3),
                          drift_per_unit=round(float(drift[k]),5))
                     for k in np.flatnonzero((error > .05) | (drift > .001))]
            results.append(dict(total=len(main),matched=len(i),unmatched=issues,phase=phase))
        return results

    def boundary(self):
        """Check room-selection edge cases independently of center-point assignments."""
        p = self.centers*self.flip
        x,y,z = p.T
        floor = np.array([q[:,2].min() for q in self.polygons])
        outer = self.custom & (floor >= 1263.9) & ((x < 3000)|(x > 3840)|(y < 860)|(y > 1700))
        # Two gallery windows have different physical recess depths in the original.
        # Compare actual glass in parallel planes, not only exact coordinate matches.
        panes = np.flatnonzero(np.isin(self.key,['frost','glassclear','boothglass']) |
                               (np.char.find(self.key,'/glass/glasswindow')>=0))
        mismatch = []
        for i in panes:
            if not self.custom[i]:
                continue
            n = self.n[i]
            close = panes[(self.sign[panes]!=self.sign[i]) & ((self.n[panes]@n)>.99999)]
            offset = (p[close]-p[i])@n
            match = []
            for idx in np.flatnonzero(abs(offset)<8.1):
                j = close[idx]
                projected = p[i]+n*offset[idx]
                q = self.polygons[j]
                turns = np.cross(np.roll(q,-1,axis=0)-q,projected-q)@n
                if turns.min() >= -.03 or turns.max() <= .03:
                    match.append((abs(offset[idx]),int(j)))
            if match:
                depth,other = min(match)
                if self.key[i]!=self.key[other]:
                    mismatch.append(dict(pair=[int(i),int(other)],recess=round(float(depth),2)))
        return dict(exterior_roof=np.flatnonzero(outer).tolist(), mismatched_windows=mismatch)


def describe(p):
    return f'#{p["pair"][0]}/#{p["pair"][1]} {"/".join(p["types"])} {p["start"]}..{p["end"]}'


def summary(report):
    """Keep enough numeric context to compare builds without archiving all candidates."""
    result = {'sha256':report['sha256']}
    if 'glass' in report:
        result['glass'] = report['glass']
    if 'boundary' in report:
        result['boundary'] = report['boundary']
    if 'reflections' in report:
        result['reflections'] = report['reflections']
    if 'captures' in report:
        result['visible_candidates_before_prop_masking'] = dict(Counter(q['view'] for q in report['captures']))
    for team in LABELS:
        d = report[team]
        m = d['mirror']
        row = {k:d[k] for k in ('faces','shared_spans','coplanar_same','grid_checked')}
        row['coplanar_uv_errors'] = len(d['uv_failures'])
        row['grid_offsets'] = len(d['grid_issues'])
        row['mirror_equal_material'] = m['matched']
        row['mirror_uv_errors'] = len(m['phase'])
        row['mirror_other_material'] = [q['face'] for q in m['unmatched'] if q['other']]
        if 'collapsed' in d:
            row['collapsed_uv'] = len(d['collapsed'])
        if d.get('post'):
            row['post'] = {k:v for k,v in d['post'].items() if k != 'issues'}
            row['post']['misaligned'] = len(d['post']['issues'])
        result[team] = row
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bsp', type=Path)
    parser.add_argument('--json', type=Path)
    parser.add_argument('--summary', type=Path)
    parser.add_argument('--limit',type=int,default=0,help='Examples per category, e.g. --limit 3')
    parser.add_argument('--frames',type=Path,help='Optional directory with console.log and native PNG captures')
    parser.add_argument('--route',type=Path,default=HERE.parent/'qa/coverage.txt')
    args = parser.parse_args()
    v = VMap(args.bsp)
    audit = Survey(v)
    out = {'sha256':hashlib.sha256(v.raw).hexdigest()}
    print(f'{args.bsp.name} sha256 {out["sha256"][:12]} | coordinates normalized to RED')
    split = bowl_layout(v)
    if split:
        probes = check_probes(v.zip.read)
        out['reflections'] = {**split, **probes}
        print(f'Bowl: {split["red"]} RED and {split["blu"]} BLU faces share UVs, '
              f'cubemap rotation error {probes["rotation_error"]}/255, '
              f'border p99 {probes["border_p99"]}/255, peak {probes["border_peak"]}/255')
    mirrors = audit.mirrors()
    glass = out['glass'] = glass_models(audit)
    print(f'Glass: {glass["verified_pairs"]} mirrored mesh pairs, door clearance '
          f'{glass["upper_door_clearance"]} units, issues {glass["issues"]}')
    bars = glass["mullions"]
    review = [f'{k} {v["material"]} {v["peak"]}' for k,v in bars.items() if v["review"]]
    print(f'Mullions: {sum(v["lines"] for v in bars.values())} interior lines on {len(bars)} RED panes, '
          f'{len(review)} panes to review for offsets over 0.7 units or missing lines')
    for desc in review[:args.limit]:
        print('  Pane',desc)
    bounds = out['boundary'] = audit.boundary()
    print(f'Boundary review: {len(bounds["exterior_roof"])} exterior roof faces, '
          f'{len(bounds["mismatched_windows"])} different recessed window materials')
    errors = len(glass["issues"])
    for team,m,sign in zip(LABELS,mirrors,(1,-1)):
        data = audit.survey(sign)
        data['mirror'] = m
        out[team] = data
        errors += len(data['uv_failures']) + len(m['phase']) + len(data['collapsed'])
        print(f'{team}: {data["faces"]} visible-material faces, {data["shared_spans"]} common spans; '
              f'{len(data["uv_failures"])}/{data["coplanar_same"]} coplanar UV errors, '
              f'{len(data["grid_issues"])}/{data["grid_checked"]} grid offsets')
        unlike = [q['face'] for q in m['unmatched'] if q['other']]
        print(f'  Mirror: {m["matched"]}/{m["total"]} matching material, {len(m["phase"])} texture offsets, '
              f'{len(unlike)} counterparts with another material')
        print(f'  Collapsed axes: {len(data["collapsed"])}')
        p = data['post']
        if p:
            print(f'  Post: {len(p["issues"])}/{p["active"]} misaligned contacts with painted lines, '
                  f'worst paired offset {p["peak"]} units')
        for q in data['uv_failures'][:args.limit]:
            print('  UV', describe(q),q['texels'],'texels')
        for q in data['grid_issues'][:args.limit]:
            print('  Grid',describe(q), q['phase'], 'units')
        hdr = data['light']['HDR']
        print(f'  HDR edge brightness: p95 {hdr["p95"]}, p99 {hdr["p99"]} of 255, '
              f'{len(hdr["issues"])} spans with >12 levels for >=4 units')
        for q in hdr['issues'][:args.limit]:
            print(f'  {describe(q)}, peak {q["peak"]}, >12 for {q["extent"]} units')
    if args.frames:
        from edge_views import inspect
        out['captures'] = inspect(audit, out, args.frames, args.route)
        shots = out.get('reflections',{}).get('captures',{})
        if shots:
            samples = sum(q['samples'] for q in shots.values())
            longest = max(q['longest_run_over_7'] for q in shots.values())
            print(f'Cubemap seams: {samples} boundary samples in {len(shots)} views, '
                  f'longest run over 7/255 was {longest} px')
        print(f'{len(out["captures"])} projected light changes corroborated in native RGB, before prop masking')
        for q in out['captures'][:args.limit]:
            print(f'  {q["view"]} {q["at"]}, faces {q["pair"]}, {q["span"]} px at {q["delta"]}/255')
    if args.json:
        args.json.write_text(json.dumps(out,indent=2) + '\n', encoding='utf8')
    if args.summary:
        args.summary.write_text(json.dumps(summary(out),indent=2) + '\n', encoding='utf8')
    return int(bool(errors))


if __name__ == '__main__':
    sys.exit(main())

