"""Light from continuous folded opal strips around the Process passages."""
import math

import numpy as np

from passcove.layout import RUNS,elevation


def lenses():
    """Trace the luminous axis through the same mitres as the glazing."""
    for run in RUNS:
        for leg in run.legs:
            # Sample just below the curved tube. The outward projection of
            # the ends matters at both the inside and the outside elbows.
            a,b=(leg.edge(end,2.35,2.4*leg.diffuser_scale(end)+.45) for end in (0,1))
            span=b-a
            length=float(np.linalg.norm(span))
            for sign in (1,-1):
                rot=np.array([sign,sign,1])
                center=.5*(a+b)*rot+[0.,0.,elevation(run.name,sign)]
                yield center,leg.normal*rot,span*rot/length,length


def emitters():
    """Keep the per-metre flux constant across splayed and raked sections."""
    for origin,_,t,length in lenses():
        pieces=math.ceil(length/96)
        span=length/pieces
        for j in range(pieces):
            center=origin+((j+.5)*span-length/2)*t
            yield [*center,*(t*(span/2)),.176*(span/96.),86.,.58]


def spill(p,n):
    """Short-range reflection into the soffit, with one continuous corner wash.

    Measure distance perpendicular to the actual luminous axis in 3D. A
    ceiling following a rake must not have a level line of reflected light.
    """
    glow=np.zeros(len(p),'f')
    for origin,normal,t,length in lenses():
        half=length*.5
        extent=np.abs(t)*half+81.
        lo,hi=origin-extent,origin+extent
        select=np.flatnonzero((p[:,0]>lo[0])&(p[:,0]<hi[0])&
                              (p[:,1]>lo[1])&(p[:,1]<hi[1])&
                              (p[:,2]>lo[2])&(p[:,2]<hi[2]))
        if not len(select):continue
        disp=p[select]-origin
        depth=disp@normal
        along=np.clip(disp@t,-half,half)
        delta=disp-along[:,None]*t
        r2=np.einsum('ij,ij->i',delta,delta)
        profile=.095*np.exp(-r2/(34.*34.))+.142*np.exp(-r2/(12.*12.))
        # Fade behind the supporting wall. Nearby returns share the same
        # bounce, so cap the contribution where two strips meet.
        facing=np.clip(.75+.25*(n[select]@normal)-.6*n[select,2],0.,1.)
        add=profile*facing*np.clip((depth+2.6)/.28,0.,1.)
        glow[select]=np.maximum(glow[select],add)
    return glow


def receivers(p,n):
    """Keep coarse lighting samples outside the folded glass and its hems.

    A tall wall can have an 8-unit lightmap pitch next to a 3-unit lintel.
    The ray bias alone then starts one row inside the .65-unit glass and
    the adjacent row in air. Interpolating the two leaves a black rectangle
    below the common sill. Only move *rays* on that actual backing plane.
    Keep the mesh in the tracer so its shadow on other surfaces survives.
    """
    query=p.copy()
    reach=np.zeros(len(p),'f')
    contact=np.zeros(len(p),'f')
    for run in RUNS:
        for sign in (1,-1):
            rot=np.array([sign,sign,1])
            for raw in run.legs:
                leg=raw.mounted(run.name,sign)
                a,b=leg.a[:3]*rot,leg.b[:3]*rot
                normal=leg.normal*rot
                lo,hi=np.minimum(a,b)-.35,np.maximum(a,b)+.35
                lo[2]=min(leg.a[3],leg.b[3])-28.
                hi[2]+=7.
                # Filter without an N x 3 temporary for each short return.
                ids=np.flatnonzero((p[:,0]>=lo[0])&(p[:,0]<=hi[0])&
                                   (p[:,1]>=lo[1])&(p[:,1]<=hi[1])&
                                   (p[:,2]>=lo[2])&(p[:,2]<=hi[2]))
                if not len(ids):continue
                q=p[ids]-a
                t=q@(leg.tangent*rot)
                valid=((n[ids]@normal>.9999)&(abs(q@normal)<.21)&
                       (t>=-.18)&(t<=leg.length+.18))
                ids=ids[valid]
                if not len(ids):continue
                u=np.clip(t[valid]/leg.length,0.,1.)
                top=a[2]+(b[2]-a[2])*u
                sill=leg.a[3]+(leg.b[3]-leg.a[3])*u
                down=sill-p[ids,2]
                # Ease through the lower fold. The emitter has a wider
                # rolled channel at the top than the return underneath.
                inset=1.36*np.clip((10.-down)/6.,0.,1.)
                inset+=2.64*np.clip((9.-abs(p[ids,2]-top))/5.,0.,1.)
                reach[ids]=np.maximum(reach[ids],inset)
                # A shallow contact lobe under the satin hem, evaluated
                # in world units. Shared corners never accumulate two layers.
                shade=.092*np.exp(-((np.maximum(down,0.)/8.4)**2))
                shade*=np.clip((down+14.)/6.,0.,1.)
                contact[ids]=np.maximum(contact[ids],shade)
    query+=reach[:,None]*n
    return query,contact
