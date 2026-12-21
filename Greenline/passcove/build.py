"""Folded lime clerestories for Process, fitted to the wall runs in layout.py.

From Greenline, use kit/python-portable/python.exe -B passcove/build.py.
All coordinate distances, including the luminous lip, are in Hammer units.
"""
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
WORK = BASE/'build/passages/cove'
sys.path[:0] = [str(BASE), str(BASE/'kit')]

# Horizontal sections use (distance from wall, distance down from top).
# Keep the prop origin in the visible leaf, a little out from the wall.
GLASS = .65
PITCH = 128
SPAN = 1024


def finishes():
    from textiles import uv, gauss, sm, fbm, color, mix, write_model_texture
    # Same frosted glass as the long galleries at Last. A restrained leaf
    # shadow reads on the long runs without competing with wayfinding.
    from trim.glazing import silhouette, sample
    u, v = uv(2048, 256)
    x, y = u*SPAN, v*128.
    light = .24+.129*v+.052*gauss((y-100.)/44.)
    for k in (42, 419, 805, 1170):
        light += gauss((x-k)/149.)*(.173+.052*gauss((y-64.)/54.))
    shadow=sample(silhouette(SPAN,128,
            [(88,87,.43,4.),(584,105,-.36,5.),(872,66,-.41,3.)],
            [(87,87,4.78,46,6,.83),(88,82,-.5,72,8,.75),
             (585,104,3.54,77,8,.9),(872,62,3.85,87,9,.78)],763,2.4),x,y)
    light -= .066*shadow
    ray = x-.47*y
    light += .058*sm(65., 115., ray)*sm(342., 294., ray)*gauss((y-77.)/47.)
    light += .012*fbm(u, v, 16, 3, 3, .53, 284)
    # A thin compressed gasket with a reflected edge. World-anchored UVs
    # put each joint on the same datum as the painted course below it.
    d = (x+PITCH/2) % PITCH-PITCH/2
    light += .008*np.sin(1.7*np.floor(x/PITCH))+.014*sm(42., 0., x % PITCH)
    light -= .18*gauss(d/.49)
    light += .087*gauss((d-.92)/.41)
    light -= .069*gauss(y/12.)+.052*gauss((y-128.)/2.8)
    base = color(light, [(0., (62,82,1)), (.25, (99,136,2)), (.5, (135,175,3)),
                         (.75, (181,214,4)), (1., (228,246,7)), (1.2, (254,255,41))])
    wash = .36*gauss((y-1.7)/13.)+.61*gauss((y-1.7)/4.3)
    rgb = mix(base, (239.,252.,36.), wash)
    rgb += np.random.default_rng(763).normal(0., .72, v.shape)[..., None]
    rgb *= (1.09, 1.08, .94)
    rgb[..., 1] += 3.
    write_model_texture('pcv_lime', rgb, clamp=True, plus={'$color2': '[1.20 1.22 1.0]'})

    # Index the folds by finish rather than number of material slots. The
    # polished radius gets a fine highlight, with darker turned-under hems.
    u, v = uv(128, 128)
    alloy = color(v, [(0., (43,50,45)), (.18, (79,88,82)), (.35, (114,121,111)),
                      (.52, (159,164,151)), (.74, (205,204,192)), (1., (242,239,223))])
    alloy += (2.5*np.sin(3.2*u)+1.4*np.cos(11.*u))[..., None]
    write_model_texture('pcv_satin', alloy, clamp=True)
    u, v = uv(128, 64)
    opal = color(v, [(0., (176,188,47)), (.28, (222,229,79)),
                     (.65, (246,238,137)), (1., (254,248,184))])
    write_model_texture('pcv_opal', opal, clamp=True, plus={'$color2': '[1.10 1.08 1.0]'})


def profile(height):
    """Clockwise around the closed section, starting at its upper back."""
    seam = (-.09, 0.)
    # Each edge ends at (depth, drop), followed by its two finish samples.
    # Roll the lip back towards the lens to mask its brightest face head-on.
    yield seam, None, None
    for d, y, a, b in (
        (3.45, 0., .42, .69), (3.69, .08, .81, .97), (3.8, .26, .94, .79),
        (3.8, 1.55, .74, .57), (3.68, 1.76, .52, .31),
        (3.49, 1.76, .22, .13), (3.40, 1.66, .18, .23),
        (3.40, 1.08, .19, .11), (3.21, 1.08, .09, .26),
    ):
        yield (d, y), 'pcv_satin', (a, b)
    # Curved opal diffuser. Its luminous centre sits 2.35 units in front
    # of the wall and 2.4 below the top of the installation.
    for d, y, a, b in (
        (3.21, 1.89, .04, .20), (3.09, 2.15, .20, .45),
        (2.88, 2.32, .45, .79), (2.35, 2.40, .79, .99),
        (1.77, 2.32, .99, .78), (1.53, 2.14, .78, .44),
        (1.44, 1.92, .44, .23), (1.44, 1.47, .23, .10),
    ):
        yield (d, y), 'pcv_opal', (a, b)
    for d, y, a, b in ((1.15, 1.47, .9, .74), (1.02, 1.91, .8, .62),
                        (GLASS, 2.05, .6, .69)):
        yield (d, y), 'pcv_satin', (a, b)

    # Keep the wash a physical distance from the lamp even on short strips.
    # Stretch only the dimmer middle zone to fit this particular wall.
    transition = min(24., height*.39)
    stops = [(2.05, 2.05), (transition, 24.), (height-6., 122.), (height-1.28, 127.5)]
    for (_, t), (drop, end) in zip(stops, stops[1:]):
        yield (GLASS, drop), 'pcv_lime', (t/128., end/128.)

    for d, rise, a, b in (
        (.91, 1.28, .12, .23), (1.02, 1.19, .17, .36),
        (1.15, 1.19, .74, .98), (1.22, 1.07, .96, .83),
        (1.22, .28, .81, .70), (1.10, .09, .70, .52), (.91, 0., .48, .33),
        (-.09, 0., .43, .14),
    ):
        yield (d, height-rise), 'pcv_satin', (a, b)
    yield seam, 'pcv_satin', (.18, .12)


def end_triangles(points):
    """Triangulate the outer sheet and re-entrant folded lip in section."""
    def cross(a, b, c):
        v, w = b-a, c-a
        return v[0]*w[..., 1]-v[1]*w[..., 0]
    ring = list(range(len(points)))
    while len(ring) > 2:
        for i, current in enumerate(ring):
            indices = [ring[i-1], current, ring[(i+1) % len(ring)]]
            a, b, c = points[indices]
            if cross(a, b, c) < 1.e-7:
                continue
            others = points[[j for j in ring if j not in indices]]
            if ((cross(a,b,others) >= -1.e-7) & (cross(b,c,others) >= -1.e-7)
                    & (cross(c,a,others) >= -1.e-7)).any():
                continue
            yield indices
            ring.pop(i)
            break
        else:
            raise ValueError('Folded edge does not close')


def chart(leg):
    """Grip the same 128-unit joints as the course of painted wall below."""
    d=leg.tangent
    start=float(leg.edge(0,GLASS)@d)
    stop=float(leg.edge(1,GLASS)@d)
    first=(start-5.)%PITCH+5.
    count=1+int((SPAN-5.-(stop-start)-first)//PITCH)
    assert count>0
    phase=int((leg.a[:2]@leg.normal[:2])//PITCH)
    first+=PITCH*(phase%count)
    return first/SPAN,(stop-start+first)/SPAN


def section(leg,end):
    p=leg.b if end else leg.a
    for (depth,drop),mat,uv in profile(p[2]-p[3]):
        # A ventilation trunk passes through the glass at the back of the
        # forward room. Keep the whole luminous section just above the duct.
        if drop<=2.4:drop*=leg.diffuser_scale(end)
        yield leg.edge(end,depth,drop),mat,uv


def fixture(run):
    from mesh import Mesh,vertex
    assert re.fullmatch('[a-z0-9_]{1,39}',run.name)
    mesh=Mesh('pcv_'+run.name)
    pivot=run.pivot()
    closed=np.array_equal(run.legs[0].a,run.legs[-1].b)
    for j,leg in enumerate(run.legs):
        ends=[list(section(leg,k)) for k in (0,1)]
        crop=chart(leg)
        for i in range(1,len(ends[0])):
            _,mat,uv=ends[0][i]
            assert ends[1][i][1:]==(mat,uv)
            # Pitched roofs use a trapezoid. Only the centre of the glazing
            # stretches with the rake. The opal tube stays the same diameter.
            points=np.array([[edge[k][0] for edge in ends] for k in (i-1,i)])-pivot
            u=crop if mat=='pcv_lime' else (.03,.97)
            mesh.grid(mat,points,np.stack(np.meshgrid(u,uv),-1),reverse=True)
        for end in (0,1):
            # Two mitred walls share all vertices at the fold, including
            # inside the diffuser. No face or silver border runs across it.
            if closed or (not end and j) or (end and j!=len(run.legs)-1):
                continue
            p=leg.a if not end else leg.b
            ring=np.array([v[0] for v in ends[end][:-1]])
            mesh.pos.extend(ring-pivot)
            outline=np.column_stack(((ring-p[:3])@leg.normal,p[2]-ring[:,2]))
            n=(2*end-1)*leg.tangent
            uv=[.03,.31]+[.94,.36]*(outline-outline.min(0))/np.ptp(outline,axis=0)
            verts=[vertex(q-pivot,n,k) for q,k in zip(ring,uv)]
            for row in end_triangles(outline):
                mesh.tri.append('pcv_satin\n'+''.join(verts[k] for k in (row if end else row[::-1])))
    return mesh


def validate(tri,run):
    """Check the compiled solid including the joins around every corner."""
    from scipy.spatial import cKDTree
    original=[]
    prev=None
    for i,leg in enumerate(run.legs):
        ends=np.asarray([[p for p,_,_ in section(leg,k)] for k in (0,1)])
        if i:assert np.max(np.abs(prev-ends[0]))<.0001,(run.name,i)
        if i==0:first=ends[0]
        prev=ends[1]
        original.extend(ends[:,:-1].reshape(-1,3))
    if np.array_equal(run.legs[0].a,run.legs[-1].b):
        assert np.allclose(first,prev)
    pts=tri.reshape(-1,3).astype(float)
    ref=np.array(original)
    assert cKDTree(pts).query(ref)[0].max()<.002,run.name
    assert cKDTree(ref).query(pts)[0].max()<.002,run.name
    # Compare edges by vertex indices so UV splits in StudioMDL do not
    # turn a clean mitre into a false positive at four-decimal precision.
    vertices=np.unique(np.round(ref,5),axis=0)
    faces=cKDTree(vertices).query(pts)[1].reshape(-1,3)
    edges=Counter((a,b) for face in faces for a,b in zip(face,np.roll(face,1)))
    bad=[k for k,num in edges.items() if num!=1 or edges[k[::-1]]!=1]
    assert not bad,(run.name,len(bad),vertices[list(bad[0])])
    assert len(edges)==len(faces)*3


def build(runs, sample=False):
    scratch = WORK/('sample' if sample else 'release')
    (scratch/'tf').mkdir(exist_ok=True, parents=True)
    shutil.copyfile(BASE/'kit/gameinfo.txt', scratch/'tf/gameinfo.txt')
    os.chdir(scratch)
    from passglass import build as glass
    from passcove.layout import elevation
    from props import prop_leaves
    from room import VMap
    glass.TEMP = scratch
    stock = None if sample else VMap(BASE/'build/passages/stock.bsp')
    finishes()
    entries, casters = [], []
    names = set()
    for run in runs:
        name=run.name
        mesh=fixture(run)
        assert mesh.name not in names
        names.add(mesh.name)
        origin=run.pivot()
        angles=[0,-90,0]
        tri=glass.place(glass.compile_private(mesh),origin,angles)
        validate(tri,run)
        cloud = tri.reshape(-1, 3) - origin
        lo = np.floor(cloud.min(0)-.12).astype(int)
        hi = np.ceil(cloud.max(0)+.12).astype(int)
        for side in (1, -1):
            rot = [side, side, 1]
            shift = [0., 0., elevation(name,side)]
            if stock is not None:
                box = np.sort((np.stack((lo, hi))+origin)*rot+shift, axis=0)
                assert prop_leaves(stock, *box), (name, side, box)
            casters.append(tri*rot+shift)
        entries.append([mesh.name, origin.tolist(), angles, lo.tolist(), hi.tolist()])

    for path in (scratch/'tf').rglob('pcv_*'):
        if path.suffix not in ('.vmt', '.vtf', '.mdl', '.vtx', '.vvd'):
            continue
        if path.suffix == '.vtf':
            glass.check_vtf(path.read_bytes(), path.name)
        if path.suffix in ('.mdl', '.vtx', '.vvd') and path.name.split('.')[0] not in names:
            continue
        if not sample:
            dest = HERE/path.relative_to(scratch)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
    target = scratch if sample else HERE
    (target/'props.json').write_text(json.dumps(entries, indent=2)+'\n', encoding='utf8')
    np.save(target/'casters.npy', np.concatenate(casters).astype('f'))
    print(len(entries), 'runs per side,', sum(len(r.legs) for r in runs)*2, 'continuous sections')


if __name__ == '__main__':
    from passcove.layout import RUNS
    build(RUNS,sample='--sample' in sys.argv)
