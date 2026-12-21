"""Jacketed ducts, swept elbows and ceramic return grilles for Process."""
import numpy as np
from conduit import _path, UP
from fittings import smd
from finish import Finish,WHITE,LEAF,STEEL,SEAL,ALLOY,PEARL,LENS,LINER,X,Y,Z


def _trunk(m,axis,r,lo,hi,profile):
    # A shallow glint along the rolled shoulder and a soft reflection on
    # the underside. Sleeves appear on one end only to avoid seam overlap.
    a,b=(axis+1)%3,(axis+2)%3
    d=.055*r
    uv=np.array([[r,-r+d],[r,0],[r,r-d],[r-d,r],[0,r],[-r+d,r],
                 [-r,r-d],[-r,0],[-r,-r+d],[-r+d,-r],[0,-r],[r-d,-r],[r,-r+d]])
    ring=np.zeros((len(uv),3))
    ring[:,a]=uv[:,0]
    ring[:,b]=uv[:,1]
    reflect=np.array([.50,.65,.59,.78,.70,.65,.55,.69,.58,.68,.67,.61,.50])
    stops=np.array(sorted(profile))
    p=ring[None,:,:]*(1.+stops[:,1,None,None]/r)
    p[...,axis]=stops[:,0,None]
    m.panel(WHITE,p,reflect*stops[:,2,None],True)
    # Close both ends. A 0.15-unit hidden center avoids a zero-area fan.
    for sign,edge in ((1,p[0]),(-1,p[-1])):
        core=edge.copy()
        core[:,[a,b]]*=.002
        m.panel(PEARL,[edge,core],np.full((2,len(uv)),.515),True)
        m.box(ALLOY,core.min(0)-.022,core.max(0)+.022)
    low=np.full(3,-r)
    high=np.full(3,r)
    low[axis]=lo
    high[axis]=hi
    m.caster(low,high)


def duct(stem):
    small=stem.endswith('_small')
    m=Finish(stem.removeprefix('vent_system_'))
    if 'corner' in stem:
        r=17.88 if small else 35.30
        lo=-48.97 if small else -97.3
        # The two pieces overlap in the elbow. Keep the faces staggered.
        a=lo+(.65 if small else 1.26)
        _trunk(m,0,r,a,r,[(a,.3,.76),(a+.65,.32,1.1),(a+2.25,.25,1.1),
            (a+2.66,0,.81),(a+3.46,0,.97),(-r,0,1.03),(r-1.,0,1.),(r,0,.96)])
        _trunk(m,1,r-.10,lo,-r+4,[(lo,.43,.69),(lo+.42,.48,1.16),(lo+2.1,.48,1.04),
            (lo+2.39,0,.81),(lo+3.71,0,.98),(-r,0,.86),(-r+4,0,.81)])
        return m
    length=int(stem.split('_')[3])
    lo=-64.53 if small and length==128 else -33.15
    hi=64.37 if small and length==128 else length-(30.90 if small and length==256 else 32.26)
    r=(17.60 if small else 34.87)+(.18 if length==512 else 0.)
    seam=[(0,.66,.82),(.32,.68,1.07),(1.85,.68,1.09),
          (2.14,.20,.74),(2.47,.0,.78),(3.86,.0,.985)]
    profile=[]
    for i,y in enumerate(np.arange(lo,hi-8,64)):
        profile.extend((y+d,c,g) for d,c,g in seam)
        profile.append((min(y+55,hi-1),0,1.024))
    profile.append((hi,0,.98))
    _trunk(m,1,r,lo,hi,profile)
    return m


def grille(small):
    m=Finish('grille_s' if small else 'grille')
    w,h,b,t=(10.47,34.4,-49.3,-17.) if small else (25.96,25.96,-60.65,-31.0)
    m.box(PEARL,[-w,-h,b],[w,h,t],.95,True)
    m.box(WHITE,[-w-.27,-h-.28,b-.23],[w+.27,h+.28,b+2.95],1.05)
    m.box(SEAL,[-w+2.1,-h+2.1,b-.58],[w-2.1,h-2.1,b-.17])
    for y in np.linspace(-h+3.8,h-3.8,12 if small else 10):
        m.box(ALLOY,[-w+2.55,y-.56,b-1.11],[w-2.56,y+.56,b-.34],1.05)
    return m


def pipe(m,pts,radius,ext,shade=1.,up=Z,small=False):
    # Meridian is fixed over the bend, including the ferrules and gasket.
    turn=24 if not small else 5.2
    cen,dirs,station=_path(pts,turn)
    length=station[-1]
    collar=1.28 if small else 4.12
    a=np.array([0.,.24,.57,1.15,1.19,1.25,1.54,1.85])*collar
    rad=[ext-.12,ext,ext,ext,ext-.2,radius,radius,radius]
    light=[.68,.88,1.15,1.1,.79,.69,.93,1.]
    s=np.unique(np.r_[station,a,length-a])
    rim=np.minimum(s,length-s)
    r=np.interp(rim,a,rad)
    gain=np.interp(rim,a,light)
    c=np.stack([np.interp(s,station,p) for p in cen.T],axis=-1)
    axis=np.stack([np.interp(s,station,p) for p in dirs.T],axis=-1)
    axis/=np.linalg.norm(axis,axis=1,keepdims=True)
    # Use the constant binormal of each path, including the wall return.
    binormal=Z if np.max(np.abs(axis[:,2]))<.01 and abs(axis[-1,1])>.1 else Y
    count=12 if small else 24
    theta=np.linspace(0,2*np.pi,count+1)[None,:,None]
    normal=np.cos(theta)*binormal+np.sin(theta)*np.cross(axis,binormal)[:,None,:]
    point=c[:,None]+normal*r[:,None,None]
    p=np.asarray(binormal)
    specular=.168*np.exp(-((np.abs(normal@p)-.74)/.14)**2)
    lum=.57+.081*(normal@up)+specular
    m.panel(WHITE,point,lum*gain[:,None]*shade,True)
    for k in (0,-1):
        m.panel(ALLOY,[point[k],c[k]+normal[k]*.01],.5,True)
    # Closed, low-poly sweep for light transport only.
    if not small:
        t=np.linspace(0,2*np.pi,9)[None,:,None]
        shape=np.cos(t)*binormal+np.sin(t)*np.cross(dirs,binormal)[:,None]
        xyz=cen[:,None]+radius*shape
        for line,next_line in zip(xyz,xyz[1:]):
            for x1,x2,y1,y2 in zip(line,line[1:],next_line,next_line[1:]):
                m.shadow.extend([[x1,y1,y2],[x1,x2,y2]])


def steam(size):
    m=Finish('steam_'+str(size))
    if size==256:
        pipe(m,[[-.36,0,0],[256.47,0,0]],12.52,16.58)
    else:
        d=16.-size
        pipe(m,[[.42,0,0],[d,0,0],[d,0,d-.41]],12.72,16.92)
    return m


def separator():
    """Lobby pump equipment, including the upper loop and independent controls.

    The original hydro model is a single solid. Follow its four separate
    supports beneath each vessel and preserve the opening between the tanks.
    Local +Y faces the split stairs on both teams.
    """
    m=Finish('separator')
    primary=[.11,-.26,0.]
    secondary=[-60.64,-.26,0.]
    for sx in (-1,1):
        for sy in (-1,1):
            for center,step,size,top in [(primary,18.42,5.2,34.8),
                                        (secondary,8.94,4.52,30.2)]:
                x=center[0]+step*sx
                y=center[1]+step*sy
                m.box(PEARL,[x-size,y-size,-.23],[x+size,y+size,top],.97,True)
                m.box(ALLOY,[x-size-.38,y-size-.38,-.16],
                      [x+size+.38,y+size+.38,2.52],.84)
    m.turned(WHITE,primary,[(22.1,.05,.54),(22.1,7.23,.63),(24.65,14.4,.74),
        (28.2,21.5,.83),(32.42,29.3,.87),(34.6,31.11,.94),
        (37.,31.38,.99),(53.,32.48,1.),(82.,34.26,1.02),
        (104.9,35.71,1.06),(106.54,35.5,1.15),(108.44,33.85,1.1),
        (110.,31.4,.84),(111.5,30.8,.89),(120.78,27.56,1.04),
        (122.6,26.35,1.19),(124.86,23.28,1.24),(125.73,21.5,1.17),
        (125.82,.05,1.11)],n=48,cast=True)
    # Upper and lower rolled seals, plus one narrow lime index band.
    m.turned(ALLOY,primary,[(34.,30.4,.66),(34.9,31.58,.78),
             (36.14,31.82,1.03),(36.52,31.07,.89)],n=48)
    m.turned(LEAF,primary,[(92.45,35.1,.91),(96.55,35.42,1.13)],n=48)
    m.turned(ALLOY,primary,[(104.9,35.86,.97),(106.41,35.89,1.16),
             (107.06,35.52,.88),(108.,33.55,.76)],n=48)
    m.turned(WHITE,primary,[(124.,9.2,.65),(126.13,9.21,.89),
        (126.6,8.66,.97),(132.65,5.42,1.03),(139.23,5.2,.89),
        (139.62,4.8,1.1),(139.62,.08,.82)],n=24)
    # Small secondary pressure vessel and tall riser.
    m.turned(PEARL,secondary,[(25.5,.1,.57),(25.5,14.34,.69),(26.87,15.61,.84),
        (29.33,17.64,1.),(48.,19.46,1.),(65.6,21.18,1.06),
        (67.38,20.56,1.17),(70.41,17.84,1.08),(74.61,14.65,.91),
        (76.21,14.26,.94),(153.,14.57,1.01),(156.,15.94,.96),
        (159.33,15.79,1.16),(163.37,11.91,1.14),(164.24,8.14,.95),
        (165.,7.14,.99),(173.,4.83,1.06),(177.44,4.65,.85),
        (177.7,.06,.87)],n=36,cast=True)
    m.turned(ALLOY,secondary,[(65.12,21.45,.8),(66.68,21.51,1.11),
                              (67.22,20.25,.78)],n=36)
    m.turned(ALLOY,secondary,[(156.32,16.18,.81),(158.49,16.18,1.17)],n=36)
    # Tangential elbows cover the return above and the drain under the pump.
    pipe(m,[[.14,-.12,135.], [.14,-.12,186.57],
            [-60.13,-.12,186.57],[-60.13,-.12,173.]],3.8,4.13,small=True)
    pipe(m,[[.27,0.,24.],[.27,0.,10.5],[55.38,0.,10.5],
            [55.38,0.,23.53]],3.63,4.45,small=True)
    for x in (4.78,49.34):
        m.turned(ALLOY,[x,0.,10.51],[(-1.72,3.98,.8),(-1.42,4.29,1.1),
                                        (1.39,4.29,.91),(1.6,4.04,.71)],n=16,axis=X)
    # Pressure display on the main vessel.
    m.turned(ALLOY,[.11,30.,73.71],[(0.,10.38,.84),(5.8,10.38,.97),(6.68,9.73,1.14),
             (6.7,8.73,1.06),(6.16,8.3,.71),(6.03,.04,.62)],n=32,axis=Y)
    m.turned(LENS,[.11,36.31,73.71],[(0.,8.17,.25),(.33,8.07,.36),
             (.54,.05,.23)],n=32,axis=Y)
    # A disk under the rolled lip, tangent to the old pressure glass.
    angle=np.linspace(0,2*np.pi,33)
    rim=np.column_stack([np.cos(angle),np.zeros_like(angle),np.sin(angle)])
    wheel=np.array([rim,rim*.001])
    xy=wheel[:,:,[0,2]]
    m.grid('pc_level',smd([.11,36.88,73.71]+wheel*7.96),.5-.5*xy,loop=True,reverse=True)
    # Control pedestal with a recessed display, selector and status lights.
    for x in (43.62,71.38):
        for y in (-4.65,4.65):
            m.box(ALLOY,[x-1.42,y-1.53,-.18],[x+1.42,y+1.53,23.18],.93,True)
    m.box(WHITE,[41.58,-6.8,22.26],[73.45,7.99,68.12],1.,True)
    m.box(ALLOY,[62.39,2.65,67.98],[70.74,4.72,70.67])
    m.box(PEARL,[42.71,7.77,23.53],[72.31,9.77,66.84],1.04)
    m.box(STEEL,[45.11,9.61,48.88],[69.91,10.24,63.7])
    m.box(SEAL,[45.76,10.14,49.51],[69.27,10.48,63.07],.88)
    face=[[(x,10.54,z) for x in (69.12,45.91)] for z in (62.98,49.60)]
    m.grid('pc_water',smd(face),[[(0.,0.),(1.,0.)],[(0.,1.),(1.,1.)]],reverse=True)
    for x in (48.4,57.5,66.6):
        m.turned(ALLOY,[x,9.63,39.25],[(0.,2.85,.81),(.78,2.87,1.14),
             (.97,2.36,.63),(1.01,.04,.55)],axis=Y,n=16)
        m.box(STEEL,[x-1.44,9.61,32.66],[x+1.44,10.27,33.37])
    return m


def twin(kind,label):
    m=Finish('twin_'+kind+'_'+label)
    # The twin supply enters the wall at x=1280 and returns into the
    # landing at y=1112. Locate hardware on those actual planes, taking
    # into account the original roll and offset of both prop pivots.
    if kind=='turn_in':
        m.box(STEEL,[2.65,-4.94,-8.],[14.28,-3.92,9.],1.07)
        m.box(PEARL,[3.,-5.31,-7.65],[13.91,-4.83,8.65])
    if kind=='straight_128':
        m.box(STEEL,[-64.16,-4.87,-7.84],[-63.12,5.25,8.41])
    for sign in (-1,1):
        h=sign*3.5
        if kind.startswith('straight'):
            half=int(kind.split('_')[1])/2
            # At the jog the low pair is exactly 51 units below the high pair.
            z=h+.5
            points=[(-half-.14,0,z),(half+.14,0,z)]
        elif kind=='turn_90':
            points=[(-16,0,-9.5+h),(9.5-h,0,-9.5+h),(9.5-h,0,16)]
        elif kind=='turn_in':
            points=[(0,-9,h+.5),(9,-9,h+.5),(9,0,h+.5)]
        elif kind=='jog_64':
            points=[(-32,0,-25.5+h),(-h,0,-25.5+h),(-h,0,25.5+h),(32,0,25.5+h)]
        else:
            raise ValueError(kind)
        pipe(m,points,2.52,3.10,up=UP[label],small=True)
        if kind in ('turn_in','straight_128'):
            wall=kind=='turn_in'
            p=[8.66,-5.22,h+.5] if wall else [-63.23,0,h+.5]
            m.turned(ALLOY,p,[(0.,3.41,.84),(.46,3.40,1.13),(.67,3.17,.77),
                              (.77,2.52,.62),(.78,1.5,.51)],n=16,axis=-Y if wall else X)
    return m
