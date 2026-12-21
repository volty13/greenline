"""Signal mast and matching porcelain receiver on the opposite ridge."""
import numpy as np
from metal import Metal,WHITE,LEAF,STEEL,ALLOY,PEARL,LENS,X,Y,Z


def mast():
    m=Metal('mast',[0.,0.,0.])
    # The four columns land on the original 256-unit square footprint.
    bases=np.array([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]])
    levels=[0,224,445,643,837,1010,1186,1330]
    widths=[127.,105.,84.,64.,47.,34.,24.,16.]
    for v in bases:
        p=v*127.
        m.box(ALLOY,p+[-17,-17,-1],p+[17,17,14],1.03,True)
        m.turn(WHITE,[(10.,16.,.86),(17.,16.,.94),(25.,13.,1.02),
                      (33.,13.,1.05),(35.,9.2,.86)],p,n=12)
        m.turn(LEAF,[(18.,15.95,.96),(22.,14.64,1.05)],p,n=12)

    for i,(lo,hi) in enumerate(zip(levels,levels[1:])):
        r=9.6-.73*i
        for j,(u,v) in enumerate(zip(bases,np.roll(bases,1,axis=0))):
            a=u*widths[i]+Z*lo
            b=u*widths[i+1]+Z*hi
            c=v*widths[i+1]+Z*hi
            d=v*widths[i]+Z*lo
            m.rod(a,b,r,WHITE,1.08,n=12)
            m.rod(b,c,r*.76,WHITE,1.05,n=8)
            # Single alternating diagonals keep the sunlit skyline open.
            ends=(a,c) if (i+j)%2 else (d,b)
            m.rod(*ends,r*.52,PEARL,1.10,n=8)
            m.turn(LEAF if i in (0,3) else ALLOY,
                   [(-12.,r*1.04,.82),(-8.,r*1.29,.94),(8.,r*1.29,1.13),
                    (12.,r*1.04,.85)],b,n=12)
    # Opposing ceramic sector antennas, with a tucked-back shadow gap.
    for z,offset,h,b in [(583.,105.,80.,18.),(1106.,47.,53.,12.)]:
        for side in (-1,1):
            c=[side*offset,0.,z]
            for h0 in (z-16.,z+16.):
                w=np.interp(h0,levels,widths)
                m.rod([side*w,-w,h0],[side*w,w,h0],5.4,WHITE)
                m.rod([0.,0.,h0],[side*offset,0.,h0],6.,ALLOY)
            m.turn(WHITE,[(-h,.08,.76),(-h,b-.3,.95),(-h+5,b,1.),
                    (h-5,b,1.08),(h,b-.4,1.05),(h,.08,1.13)],c,n=12,cast=True)
            m.turn(LEAF,[(h-22,b+.16,.90),(h-13,b+.16,1.11)],c,n=12)
        m.turn(WHITE,[(-28.,.04,.68),(-28.,10.,.79),(-26.,14.,.95),(26.,14.,1.05),
                      (28.,10.,.96),(28.,.04,1.08)],z*Z,n=10,cast=True)
    m.turn(WHITE,[(1318.,19.,.9),(1330.,33.,1.02),(1352.,28.,1.07),
                  (1360.,13.,.90),(1440.,13.,1.09),(1444.,5.,1.02),
                  (1511.,4.,.99),(1515.,.04,1.16)],n=16)
    m.rods.append((1330.*Z,1515.*Z,10.))
    m.turn(LEAF,[(1362.,13.3,1.),(1390.,13.3,1.14)],n=16)
    return m


def dish():
    m=Metal('reflector',[0.,133.,0.])
    # Dress the pedestal and articulated cradle separately from the reflector.
    # No solid part is swapped. The old dish points 30 degrees above horizontal.
    k=np.array([0.,-np.sqrt(.75),.5])
    c=np.array([0.,-65.8,250.8])
    m.turn(WHITE,[(-1.,.04,.63),(-1.,43.,.65),(4.,43.,.86),(7.,42.,1.02),
                  (68.,33.4,1.),(76.,33.5,.81),(78.,35.,.96),
                  (95.,35.,1.1),(101.,34.,.89),(104.,.06,1.04)],n=28,cast=True)
    m.turn(LEAF,[(13.,41.8,1.),(23.,40.8,1.06)],n=28)
    m.box(WHITE,[-49.2,-29.,95.],[49.2,21.,106.],1.05,True)
    m.box(PEARL,[-32.,-21.,99.],[32.,20.81,194.],1.03,True)
    # Two cheeks support the receiver hinge. The hinge pin terminates in
    # separate satin collars either side of the pedestal.
    for sign in (-1,1):
        x=42.*sign
        m.box(WHITE,[x-8.,-29.6,103.],[x+8.,28.,189.],1.04,True)
    m.turn(WHITE,[(-61.,.1,.85),(-61.,51.,.85),(-57.,57.,1.05),
                  (57.,57.,1.05),(61.,51.,.92),(61.,.1,1.)],191.*Z,X,n=28,cast=True)
    m.turn(ALLOY,[(-65.,.05,1.),(-65.,12.,.99),(-61.,14.,.9),
                  (61.,14.,.9),(65.,12.,.99),(65.,.05,1.)],
           192.*Z+36.*Y,X,n=20)
    m.turn(ALLOY,[(-134.,35.,.79),(-104.,36.,.89),(-81.,43.,1.),
                 (-67.,53.,.95),(-14.,53.,.86),(-8.,39.,.86)],c,k,24,True)
    # The independently drawn inner and outer arcs meet at a rolled lip.
    # The broad porcelain backing fits over the original stiffening ribs.
    inner=[(2.2,.02,.78),(3.8,28.,.88),(6.8,56.,.97),(11.3,85.,1.05),
           (17.1,112.,1.06),(24.8,138.,1.03),(33.2,161.,1.04),
           (42.9,181.,1.05),(50.4,193.,1.06)]
    outside=[(50.4,193.,.96),(49.,195.,1.04),(43.,195.,1.07),(40.,194.,.84),
             (39.,193.,.72),(19.,192.,.9),(16.,189.,1.),(14.,180.,1.04),
             (5.,147.,1.05),(-8.,100.,1.03),(-19.,42.,.9),(-19.,.04,.73)]
    # Wind from the rim inwards on the sunward receiver face.
    m.turn(WHITE,inner[::-1],c,k,n=64)
    m.turn(WHITE,outside[::-1],c,k,n=64)
    m.turn(LEAF,[(28.,192.63,1.02),(33.,192.9,1.08)],c,k,n=64)
    m.turn(ALLOY,[(-19.1,45.,.85),(0.,46.,1.05),(2.8,51.,.86),
                  (5.8,51.,1.03),(6.1,.04,1.02)],c,k,n=36)
    # Long radial gussets cross the rear arc between the rim and hub.
    # Cap them individually to keep the back shallow and preserve their
    # silhouette when seen from the lower yard. The deep edge sits just
    # aft of the straight line between the two mounting stations.
    for theta in 2*np.pi*np.arange(12)/12:
        spoke=np.cos(theta)*X+np.sin(theta)*np.cross(k,X)
        side=np.cross(k,spoke)
        radius=np.array([45.,52.,64.,104.,146.,165.,180.,187.])[:,None,None]
        depth=(radius-48.)*.554-60.
        height=np.maximum(3.,np.interp(radius,[45,100,147,180,187],
                             [-14.,-4.,9.,17.,19.])-depth)
        widths=np.array([-4.69,-4.69,-3.64,3.64,4.69,4.69])[None,:,None]
        lip=np.array([0.,1.42,0.,0.,1.42,0.])[None,:,None]
        lip=lip+height*np.array([1.,0.,0.,0.,0.,1.])[None,:,None]
        xyz=c+radius*spoke+(depth+lip)*k+widths*side
        outward=.554*spoke-k
        outward/=np.linalg.norm(outward)
        normals=np.array([-side,-side+.54*outward,outward-.15*side,
                          outward+.15*side,side+.54*outward,side])
        normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
        gain=np.array([.74,.94,1.01,1.06,1.06,1.04,.95,.8])[:,None]
        m.panel(WHITE,xyz,m.shade(normals,gain))
    m.turn(PEARL,[(-65.,50.9,.76),(-62.,54.5,.96),(-55.,54.5,1.03),
                  (-53.,51.8,.72)],c,k,n=36)
    # One feed horn with three steel spokes and a tapered receiver.
    for a in 2*np.pi*np.arange(3)/3:
        radial=np.cos(a)*X+np.sin(a)*np.cross(k,X)
        m.rod(c+149.*radial+19.06*k,c+18.55*radial+180.*k,8.35,WHITE,n=16)
    m.turn(WHITE,[(161,.04,.89),(163,12.,1.),(174.,19.,.93),
                  (175.,36.8,1.05),(209.,36.8,1.03),(213.,21.,.88),
                  (217.,14.,1.09),(232.,13.,1.07),(232.,2.1,.8),
                  (351.,2.1,1.02),(351.,.04,1.05)],c,k,28)
    m.turn(LEAF,[(198.,37.,.93),(204.,37.,1.1)],c,k,28)
    m.rods.extend([(c+165*k,c+218*k,35.),(c+219*k,c+351*k,2.1)])
    # Decimated concave bowl casts the correct footprint on the roof.
    theta=np.linspace(0,2*np.pi,25)
    d=np.cos(theta)[:,None]*X+np.sin(theta)[:,None]*np.cross(k,X)
    rings=[c,c+100.*d+2*k,c+195.*d+36*k]
    for i in range(len(theta)-1):
        a,b=rings[1][i:i+2]
        u,v=rings[2][i:i+2]
        m.shadow.extend([[c,a,b],[a,b,u],[b,u,v]])
    return m
