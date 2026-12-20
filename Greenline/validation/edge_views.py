"""Read native game captures to rank possible baked-light splits by screen-space contrast.

The GPU can obscure a triangle behind a static model or translucent surface. The
brace of depth and pixel checks is deliberately advisory, never a pass/fail gate.
"""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from visibility import brush_geometry, project


def camera_axes(pose):
    pitch,yaw = np.radians(pose[3:5])
    c,s = np.cos(yaw),np.sin(yaw)
    cp,sp = np.cos(pitch),np.sin(pitch)
    return np.array([[s,-c,0], [sp*c,sp*s,cp], [cp*c,cp*s,-sp]])


def samples(pose, points, width, height):
    frame = camera_axes(pose)
    pt = (points-pose[:3]) @ frame.T
    screen = [width/2,height/2] + pt[:,:2] * [width*.375,-width*.375] / np.maximum(2.,pt[:,2:3])
    return screen,pt[:,2]


def reflection_lines(pose, floor, luma):
    """Test actual pixel changes at projected floor cubemap face boundaries.

    On horizontal floors a reflection flips Z, leaving the absolute ray
    components unchanged. A cube edge is therefore the line |a|=|b|>=|c|.
    Scan along those lines and compare the two nearest straddling pixels.
    """
    h,w = luma.shape
    frame = camera_axes(pose)
    focal = w*.375
    jumps = []
    longest = 0
    for a,b,c in ((0,1,2),(1,2,0),(2,0,1)):
        for sign in (-1,1):
            x,y,z = frame[:,a] - sign*frame[:,b]
            if max(abs(x),abs(y))<1e-6:
                continue
            if abs(x)>=abs(y):
                j = np.arange(h)
                i = np.floor(w/2-((h/2-j-.5)*y+focal*z)/x-.5).astype(int)
                dx,dy = 1,0
            else:
                i = np.arange(w)
                j = np.floor(h/2+((i+.5-w/2)*x+focal*z)/y-.5).astype(int)
                dx,dy = 0,1
            inside = (i>=8)&(j>=8)&(i<w-8)&(j<h-8)
            i,j = i[inside],j[inside]
            ray = np.column_stack((i+.5+dx*.5-w/2,h/2-j-.5-dy*.5,
                                   np.full(len(i),focal))) @ frame
            keep = (abs(ray[:,a])>=abs(ray[:,c])) & (ray[:,2]<-.01)
            for step in (-6,0,6):
                keep &= floor[(j+step*dy)*floor.shape[0]//h,(i+step*dx)*floor.shape[1]//w]
            # Do not score floor tile cuts as a reflection discontinuity.
            world = pose[:2]+ray[:,:2]*(480.-pose[2])/np.minimum(ray[:,2:3],-.01)
            keep &= np.min(abs((world+64.)%128.-64.),axis=1)>1.2
            if not keep.any():
                continue
            delta = luma[j+dy,i+dx]-luma[j,i]
            jumps.extend(abs(delta[keep]).tolist())
            for bright in (delta>7.,delta< -7.):
                edges = np.flatnonzero(np.diff(np.r_[False,keep&bright,False]))
                longest = max(longest,int(np.max(edges[1::2]-edges[::2],initial=0)))
    if jumps:
        return dict(samples=len(jumps), p95=round(float(np.quantile(jumps,.95)),2),
                    longest_run_over_7=longest)
    return None


def inspect(audit, report, root, route):
    route_names = [s.split(':')[0] for s in route.read_text().splitlines() if s and not s.startswith('#')]
    labels = ['play','wideview','mirror'] + route_names
    log = (root/'console.log').read_text(encoding='latin1')
    lines = re.findall(r'setpos ([\d.\- ]+);setang ([\d.\- ]+)', log)
    data = brush_geometry(audit.v)
    entries = []
    for label, (eye,angle) in zip(labels,lines):
        file = root/(label+'.png')
        if label in ('play','mid','outside') or not file.exists():
            continue
        pose = np.fromstring(eye+' '+angle,sep=' ')
        sign = 1 if pose[0] > 0 else -1
        team = 'RED' if sign == 1 else 'BLU'
        hdr = report[team]['light']['HDR']['issues']
        owner = project(data, sign, pose=pose, width=768)
        with Image.open(file) as im:
            w,h = im.size
            native = np.asarray(im)[:,:,:3]
            luma = native @ np.array([.2126,.7152,.0722],dtype='f')
        if 'reflections' in report:
            floor = (owner>=0)&(audit.key[owner]=='bowl')
            probe = reflection_lines(pose,floor,luma)
            if probe:
                report['reflections'].setdefault('captures',{})[label] = probe
        for q in hdr:
            i,j = q['pair']
            path = np.linspace(q['start'],q['end'],max(32,int(q['length']*2)))
            uv,z = samples(pose, path*[sign,sign,1],w,h)
            mask = (z > 2) & ((uv > 9) & (uv < [w-9,h-9])).all(axis=1)
            if mask.sum() < 5:
                continue
            uv = uv[mask]
            delta = uv[-1]-uv[0]
            span = np.linalg.norm(delta)
            if span < 11.:
                continue
            unit = np.array([delta[1],-delta[0]]) / span
            center,_ = samples(pose,audit.centers[[i]],w,h)
            if np.dot(center[0]-uv[0], unit) < 0:
                unit *= -1
            def owned(k):
                xy = ((uv+k*unit) * [owner.shape[1]/w,owner.shape[0]/h]).astype(int)
                return owner[xy[:,1],xy[:,0]]
            clear = (owned(4.)==i) & (owned(-4.)==j)
            if clear.sum() < 4:
                continue
            def brightness(step):
                xy = (uv+step*unit).astype(int)
                return luma[xy[:,1],xy[:,0]]
            difference = np.stack([brightness(r)-brightness(-r) for r in (1.8,2.7,3.8,5.1)])
            score = np.median(difference,axis=0)
            match = (np.sign(difference[1])==np.sign(difference[-1]))
            # Reject a normal smooth gradient on a broad sunlit surface.
            sharp = abs(difference[1]) >= .75*abs(difference[-1])
            # Compare the sign of the physical lighting change against display luma.
            world = path[mask]
            rowi = np.full(len(world),i)
            rowj = np.full(len(world),j)
            predicted = (audit.sample(53,rowi,world) - audit.sample(53,rowj,world)) @ [.2126,.7152,.0722]
            light = np.minimum(brightness(3.),brightness(-3.))
            confirmed = (predicted * score > 0) & (abs(predicted) > 5.) & (light > 93.)
            visible = clear & match & sharp & confirmed & (abs(score)>=7)
            if visible.sum() < 4:
                continue
            size = np.linalg.norm(np.diff(uv,axis=0),axis=1)
            seen = np.sum(size[visible[1:] & visible[:-1]])
            if seen < 6.:
                continue
            k = np.flatnonzero(visible)
            peak = k[np.argmax(abs(score[k]))]
            entries.append(dict(view=label, pair=[i,j], key=q['types'][0], span=round(float(seen),1),
                                delta=round(float(np.median(abs(score[k]))),1), at=uv[peak].round().astype(int).tolist(),
                                world=path[mask][peak].round(1).tolist()))
    return sorted(entries,key=lambda r: -r['span']*r['delta'])
