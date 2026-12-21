"""Yard-side guardrails, open mesh frames and fittings.

All barbed sections are existing solid props. The tensioned chain mesh stays
visible through the new framework. A continuous folded parapet encloses the
upper wire over the straight run and wraps the angled corner with a miter.
"""
import numpy as np
from fittings import smd, cylinder
from mesh import vertex
import finish
from metal import Metal,WHITE,LEAF,STEEL,ALLOY,PEARL,SEAL,X,Y,Z


def links(records,names):
    """Close each small roof-corner gap with a swept continuation of mp_guard.
    The terminal posts are at ±106.4 and ±302.4. The last return exists only
    on BLU. Evaluate it from the actual anchors, including the 0.25 risers.
    """
    def endpoint(i,sign):
        x,y,z,pitch,yaw,roll=records[i][:6]
        assert pitch==roll==0
        half=302.4 if '608' in names[records[i][6]] else 106.4
        a=np.radians(yaw)
        axis=sign*np.array([-np.sin(a),np.cos(a),0.])
        return np.array([x,y,z])+axis*half,axis

    def rail(i,j,si,sj):
        origin,a=endpoint(i,si)
        end,b=endpoint(j,sj)
        chord=end-origin
        length=np.linalg.norm(chord)
        assert 14.<length<33. and a@chord>0 and b@chord<0
        # Independent endpoint tangents keep the straight sections aligned
        # where an angled guard starts just off the wall's nominal corner.
        arm=length*(.50 if abs(a@b)<.1 else .27)
        p1=a*arm
        p2=chord+b*arm
        def curve(t):
            return t**3*chord+3.*t**2*(1.-t)*p2+3.*t*(1.-t)**2*p1
        class Link(Metal):
            def grid(self,key,p,uv,**opts):
                axial,radial,z=np.moveaxis(p,-1,0)
                t=axial[...,None]/length
                tangent=curve(t+.001)-curve(t-.001)
                side=np.cross(tangent,Z)
                side/=np.linalg.norm(side,axis=-1,keepdims=True)
                xyz=curve(t)-radial[...,None]*side+z[...,None]*Z
                super().grid(key,smd(xyz),uv,**opts)
        m=Link('link'+str(i))
        for z,r in ((8.,.96),(15.71,.96),(23.43,.96),(31.3,1.31)):
            profile=[(0.,r,.86),(1.6,r,1.),(1.7,r+.15,.93),(2.6,r+.15,1.),
                     (2.7,r,.99),(.28*length,r,1.),(.41*length,r,1.),
                     (.5*length,r,1.),(.59*length,r,1.),(.72*length,r,1.),
                     (length-2.7,r,.99),(length-2.6,r+.15,1.),
                     (length-1.7,r+.15,.93),(length-1.6,r,1.),(length,r,.86)]
            cylinder(m,z*Z,Y,profile,n=8,strength=1.12)
            samples=curve(np.linspace(0.,1.,5)[:,None])+z*Z
            m.rods.extend((u,v,r) for u,v in zip(samples,samples[1:]))
        return m,origin

    for i,j,si,sj in ((791,792,1,1),(792,793,-1,-1),(1025,1026,-1,-1),
                      (1028,1029,-1,-1),(1071,1072,1,-1)):
        m,origin=rail(i,j,si,sj)
        yield m,[*origin,0.,0.,0.]
        if i!=1071:
            yield m,[-origin[0],-origin[1],origin[2],0.,180.,0.]


def narrow(solid):
    m=Metal('short' if solid else 'mesh')
    if not solid:
        q=np.array([[[-124.,.15,3.8],[124.,.15,3.8]],
                    [[-124.,.15,118.],[124.,.15,118.]]])
        m.grid('mp_cable',smd(q),q[...,[0,2]]/10.25)
    for x in (-124.58,.65,124.):
        m.turn(WHITE,[(-.29,4.87,.74),(2.18,4.87,.95),(2.5,3.61,.80),
                      (4.,3.61,.92),(118,3.61,1.05),(127.5,3.61,.90),
                      (128.67,3.1,1.06),(128.7,.04,1.07)],x*X,n=12,cast=True)
        m.turn(ALLOY,[(119.,3.68,.7),(122.5,3.68,1.11)],x*X,n=12)
    m.rod([-125.,0,117.9],[124.,0,117.9],2.65)
    m.rod([-125.,0,3.8],[124.,0,3.8],2.65)
    for x in (-124.58,124.):
        m.rod([.6,.38,3.4],[x,.38,118.26],2.43)
    return m


def folded(m,p,q,start_angle=0,end_angle=0):
    # Local cross section in the binormal/height plane. Recessed underside
    # and a narrow brushed return reflect the light over the upright tubes.
    axis=np.subtract(q,p)
    axis=axis/np.linalg.norm(axis)
    normal=np.cross(Z,axis)
    profile=np.array([
        [-15.,118.,.70], [-25.,122.,.83], [-28.8,130.,.90],
        [-28.8,134.,1.16], [-28.14,136.,.73], [-28.14,139.,.68],
        [-28.9,141.,1.01], [-28.9,171.,1.05], [-27.,178.,1.09],
        [-21.,182.,1.11], [-13.,183.6,1.04], [13.,183.6,1.04],
        [21.,182.,1.11],[27.,178.,1.09],[28.9,171.,1.05],
        [28.9,141.,1.01],[28.14,139.,.68],[28.14,136.,.73],
        [28.8,134.,1.16],[28.8,130.,.90],[25.,122.,.83],[15.,118.,.70],
        [-15.,118.,.70]])
    width,height,ao=profile.T
    dv=np.gradient(profile[:,:2],axis=0)
    dv[[0,-1]]=profile[1,:2]-profile[-2,:2]
    n=dv[:,0,None]*Z-dv[:,1,None]*normal
    n/=np.linalg.norm(n,axis=1,keepdims=True)
    mid=m.shade(n,ao)
    a=p+width[:,None]*(normal+axis*start_angle)+height[:,None]*Z
    b=q+width[:,None]*(normal-axis*end_angle)+height[:,None]*Z
    m.panel(WHITE,[a,b],[mid,mid],True)
    # End plates only on the free ends. Both miter loops share vertices.
    for sign,edge,angle in [(-1,a,start_angle),(1,b,end_angle)]:
        if angle:continue
        pin=edge.mean(0)
        def inset(d,scale):return pin+scale*(edge-pin)+sign*d*axis
        m.panel(WHITE,[edge,inset(.8,.96),inset(.8,.88),inset(.31,.86)],
                np.array([[.66],[.63],[.58],[.45]]),True)
        m.panel(ALLOY,[inset(.31,.86),inset(.31,.83)],.49,True)
        loop=smd(inset(.31,.83))
        middle=smd(pin+sign*.31*axis)
        n=smd(sign*axis)
        m.pos.extend(loop)
        m.pos.append(middle)
        for r,s in zip(loop,loop[1:]):
            m.tri.append('mc_enamel\n'+''.join(vertex(p,n,(.57,.0625)) for p in (middle,r,s)))
    # One accent strip at the underside follows the turn onto the next face.
    for sign in (-1,1):
        w=sign*28.62
        u=p+w*(normal+axis*start_angle)
        v=q+w*(normal-axis*end_angle)
        m.panel(LEAF,[[u+136*Z,v+136*Z],[u+139.2*Z,v+139.2*Z]],.71)
    # Decimate the profile for the light bake without losing the closed ends.
    for j,k in zip([0,2,7,9,12,14,19,21],[2,7,9,12,14,19,21,22]):
        m.shadow.extend([[a[j],a[k],b[j]],[a[k],b[k],b[j]],
                         [a[j],a[k],a.mean(0)],[b[j],b[k],b.mean(0)]])


def post(m,x,y,h):
    m.turn(WHITE,[(h,6.6,.74),(h+3,6.6,.94),(h+4,4.45,.84),
                  (h+14,4.45,1.04),(105.,4.45,1.03),(117.,4.45,.81),
                  (117.,6.15,.85),(121.,6.15,.94)],x*X+y*Y,n=12,cast=True)
    m.turn(ALLOY,[(h+5,4.61,.94),(h+8.,4.61,1.13)],x*X+y*Y,n=12)


def boundary():
    # Coordinates relative to the centreline at y=2572,z=753. The wider
    # north section uses 512-unit sections with a central rising brace.
    m=Metal('perimeter')
    a=-88.*X
    b=1228.*X
    c=b+188.*(X+Y)
    miter=np.tan(np.pi/8)
    folded(m,a,b,end_angle=miter)
    folded(m,b,c,start_angle=miter)
    for x in (-82.,-52.,200.65,455.,713.,968.,1226.):
        post(m,x,0.,-71.15)
    for x,y in [(200.6,-53),(201,455),(713,455),(714,968),(1226,968)]:
        m.rod([x,-.15,125.3],[y,-.15,-125.6],3.24)
    # Stock 256 rises from the start of the return to the last post.
    post(m,1407.4,179.1,-71.22)
    m.rod([1227.5,-.35,-126.],[1407.4,179.1,127.],3.2)
    m.rod([-82.,0.,-68.],[1226.,0.,-68.],3.21)
    m.rod([1226.,0.,-68.],[1407.4,179.1,-68.],3.21)
    return m


def corner():
    m=Metal('perimeter_end')
    folded(m,-229.75*X,33.*X)
    post(m,28.5,.4,-128.8)
    post(m,-224.5,.4,-128.8)
    m.rod([-225.,0,-125.],[28.,0,126.6],3.21)
    m.rod([-224.5,.4,-124.9],[28.5,.4,-124.9],3.35)
    return m


def pallet():
    # The tilted cover beside each forward door is seen at arm's length.
    # Keep the measured core and its fork pockets, break up the blank deck
    # with a shallow pressed face, and darken where it meets the grass.
    m=finish.pallet()
    m.name='sy_pallet'
    for i in range(7):
        end=46.82-i*13.39
        y=np.array([end-13.25,end-12.72,end-11.84,end-1.01,end-.4,end])
        z=np.array([4.99,5.57,5.73,5.73,5.44,4.99])
        x=np.array([-37.61,-36.64,-34.,34.,36.3,37.71])
        p=y[:,None,None]*Y+z[:,None,None]*Z+x[:,None]*X
        ao=.75+.27*np.clip((47.-y)/18.,0.,1.)
        tone=np.array([.49,.62,.58,.55,.49,.42])*ao
        m.panel(WHITE,p,tone[:,None]*np.array([.55,.80,1.,1.,.82,.55]))
    return m


def barrel():
    m=Metal('cask')
    m.turn(WHITE,[(-.39,.06,.65),(-.39,27.83,.65),(.3,28.17,.71),
                  (3.4,27.75,.93),(4.4,27.7,.81),(17,28.87,1.04),
                  (29.,29.52,1.03),(59.,29.55,1.04),(75.,28.97,1.04),
                  (77.,29.74,.87),(79.73,29.74,1.12),(80.55,28.3,1.11),(80.55,25.,1.06),
                  (80.41,24.5,.91),(80.41,.03,1.23)],n=40,cast=True)
    for z in [3.,22.,49.,66.]:
        m.turn(ALLOY,[(z-1.6,27.45,.72),(z-1.1,29.8,.86),
                    (z+1.25,29.8,1.12),(z+1.75,27.45,.88)],n=40)
    m.turn(LEAF,[(54.,29.67,.96),(60.,29.67,1.14)],n=40)
    m.turn(PEARL,[(80.32,5.75,.94),(81.27,5.75,1.),(81.27,.04,1.25)],n=16)
    m.box(PEARL,[-.12,-.12,80.06],[.12,.12,81.29])
    # Cover the pull tab of barrel02 with a plated draw latch.
    m.box(PEARL,[26.1,-8.2,74.9],[32.6,6.1,80.34],1.09)
    m.box(ALLOY,[31.,-7.5,75.4],[32.98,5.47,78.5],.95)
    return m


def gasket():
    # Continue the limestone through the small partly embedded ring under
    # the ramp. The measured 16-unit aperture stays hollow and the skin
    # stays within 1.8 units of the original radial envelope. The underside
    # is lit by a cool sky bounce with warmer contact at the grass.
    m=Metal('coupling')
    angle=np.linspace(0,2*np.pi,22)
    angle+=.052*np.sin(4*angle+.8)
    d=np.cos(angle)[:,None]*X+np.sin(angle)[:,None]*Y
    profile=np.array([[.46,15.28],[-1.42,19.7],[-1.42,24.5],[-.44,27.56],
                      [1.32,28.63],[13.88,28.66],[16.19,27.94],[17.54,24.84],
                      [17.42,18.48],[15.4,15.28],[.46,15.28]])
    z,r=profile.T[:,:,None]
    wave=.23*np.sin(3.*angle+.7)+.18*np.cos(5.*angle-.3)
    xyz=(r+wave)[...,None]*d+(z+.31*np.cos(6*angle))[...,None]*Z
    up=np.array([.12055,.89572,.42801])
    dx=np.gradient(xyz,axis=1)
    dx[:,0]=dx[:,-1]=xyz[:,1]-xyz[:,-2]
    dy=np.gradient(xyz,axis=0)
    dy[0]=dy[-1]=xyz[1]-xyz[-2]
    n=np.cross(dx,dy)
    n/=np.linalg.norm(n,axis=-1,keepdims=True)
    rise=np.clip((xyz@up+8.)/35.,0.,1.)
    tint=.518+.104*(n@up)+.019*np.sin(5*angle+.42)
    tint*=.76+.24*rise
    inner=np.clip((r-15.28)/6.,0.,1.)
    tint*=.76+.24*inner
    heat=.33+.12*(1.-rise)+.068*(n@up)
    m.grid('mp_limestone',smd(xyz),np.stack([tint,heat],axis=2),loop=True)
    arc=np.linspace(0,2*np.pi,13)
    for a,b in zip(arc,arc[1:]):
        m.rods.append(([22*np.cos(a),22*np.sin(a),8.],
                       [22*np.cos(b),22*np.sin(b),8.],7.))
    return m


def service_cart():
    m=Metal('cart')
    m.box(ALLOY,[-18.7,-15.1,-.4],[18.7,22.,15.],1.,True)
    m.box(WHITE,[-18.57,-14.91,13.2],[18.57,21.81,75.],1.02,True)
    m.box(LEAF,[-18.8,-15.26,62.2],[18.8,22.17,66.1],1.03)
    m.box(PEARL,[-18.81,-15.29,72.],[18.81,22.19,86.2],1.11,True)
    m.box(ALLOY,[-13.,-15.56,41.],[13.,-14.8,44.])
    return m
