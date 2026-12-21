"""Verify the comparison cameras against TF2's console getpos output."""
import re
from pathlib import Path
import numpy as np

QA=Path(__file__).resolve().parents[1]/'qa'

def positions(log):
    # TF2's asynchronous movie logger sometimes writes setang one line
    # before its setpos, or appends the movie notification after the ';'.
    # Check each ordered stream, including interrupted echo lines.
    vector=r'([-+0-9.]+) ([-+0-9.]+) ([-+0-9.]+)'
    # The demo cue's echo and getpos can also arrive on the same line.
    xyz=re.findall(r'^(?:GL_QA_TARGET[ \t]+)?setpos '+vector+r';',log,re.M)
    angles=re.findall(r'(?:^|;)setang '+vector,log,re.M)
    assert len(xyz)==len(angles),(len(xyz),len(angles))
    return np.asarray([a+b for a,b in zip(xyz,angles)],float)

def poses(run,route):
    commands=(QA/(route+'.txt')).read_text().splitlines()
    expected={}
    for line in commands:
        if not line.strip() or line.startswith('#'):continue
        label,text=line.split(':',1)
        assert label not in expected
        match=re.search(r'setpos_exact ([^;]+);setang ([^;]+)',text)
        coords=np.array(' '.join(match.groups()).split(),float)
        coords[2]+=68.  # getpos reports the eye, setpos_exact takes the feet.
        expected[label]=coords
    log=(QA/run/'console.log').read_text(encoding='utf-8',errors='replace')
    # Three introductory cameras precede the actual route.
    actual=positions(log)[3:]
    assert len(actual)==len(expected),(run,len(actual),len(expected))
    angles=actual[:,3:]-np.array(list(expected.values()))[:,3:]
    errors=np.column_stack([actual[:,:3]-np.array(list(expected.values()))[:,:3],
                            (angles+180)%360-180])
    bad=np.flatnonzero(np.max(np.abs(errors),axis=1)>.02)
    assert len(bad)==0,(run,[(list(expected)[i],errors[i].tolist()) for i in bad])
    return dict(zip(expected,actual))

def verify(run,recent):
    frames=poses(run,'midreview')
    routes={'mid09':'mid','midwalk09':'midwalk','freight09':'midfreight'}
    old={prior:poses(prior,route) for prior,route in routes.items() if any(item[-1]==prior for item in recent)}
    drift=0.
    for key,_,_,prior in recent:
        error=float(np.max(np.abs(frames[key]-old[prior][key])))
        assert error<.002,(key,error)
        drift=max(drift,error)
    print(f'{len(frames)} review cameras, {len(recent)} before/after pairs. Max registration difference {drift:.6f}')
