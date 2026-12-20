"""Open-air light court behind the corridor pane, local dimensions in Hammer units.

The brush yard beyond y=256 is sealed from both playable portions of the map.
Its sky ceiling is retained. The rear parapet is tall enough to hide the original
solid fence and cliff from every point of the aperture, even at grazing angles.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from textiles import uv, gauss, sm, sat, mix, write_model_texture, fbm

X0,X1=-18.,369.
NEAR,STEP,FAR=12.,244.,580.
LOW,TERRACE,HIGH,SKY=-28.,84.,392.,583.8
W=X1-X0
# Soil center, footprint, height from floor to bed, plant scale and facing.
BEDS=(
    (38.,174.,80.,48.,29.,1.96,-1),
    (178.,86.,71.,40.,21.,1.61,1),
)
GROUPS=(
    (((18.,28.,-4.1,73.,.92,5),(24.,33.,2.7,85.,1.14,6),
      (31.5,26.,2.8,51.,.74,4)),
     ((0,3,-4.,-4.,3.,5),(0,4,9.,-3.,3.,6),(0,5,-4.,1.,5.,5),
      (1,3,7.,-4.,2.,5),(1,4,13.,1.,4.,5),(1,5,-6.,-3.,-4.,4),
      (1,6,6.,2.,3.,5),(2,3,6.,1.,-2.,5),(2,4,5.,-4.,4.,4))),
    (((18.6,32.,-5.,63.,1.,4),(28.,27.,6.1,40.,.82,3)),
     ((0,2,4.,-2.,4.,4),(0,3,-6.,3.,2.,6),(0,4,11.,1.,3.,6),
      (1,2,9.,1.,1.,6),(1,3,7.,-2.,-1.,5))),
)

def geometry(m,panel,solid,planting):
    # Reuse the same leaf and culm treatments as the display inside the hall.
    # Only the curved shoots and stems are reused. The two planting beds are
    # staggered 88 units to maintain strong parallax across the window.
    cast=[]
    for i,(cx,cy,w,d,rise,s,sign) in enumerate(BEDS):
        def transform(v):
            # A different profile for each grouping.
            return (np.asarray(v)-[24.,30.,16.])*[sign*s,s,s]+[cx,cy,LOW+rise]
        class Stand:
            def grid(self,mat,p,uvs):
                # Bright rim on the stems higher up in this sunlit space.
                pos=transform(p)
                uv=np.array(uvs,copy=True)
                if mat=='gd_blade':
                    row=int(np.floor(uv[0,0,1]*8.))
                    if row<=4 and np.mean(pos[...,2])>54.:
                        uv[...,1]+=.125
                m.grid(mat,pos,uv)
        plants=[]
        planting(Stand(),plants,6918+i,*GROUPS[i])
        cast.extend([transform(p) for p in plants])
        bed(m,cx,cy,w,d,rise,i,solid,panel)
    # Room planes join exactly along the step lip, including the two
    # L-shaped side walls split at the threshold of the high terrace.
    for face in ('screed','landing','cap','rear','left','right'):
        finish(m,face,cast,panel)
    # Chamfered top edges pick up a rim of skylight. No ornamental rails,
    # glowing strips or added window dividers cross the original sightline.
    solid(m,(X0,STEP-2.,TERRACE-3.),(X1,STEP+2.,TERRACE+.43),225,.54)
    solid(m,(X0,FAR-3.,HIGH-5.),(X1,FAR+3.,HIGH+.25),240,.57)


def bed(m,x,y,w,d,rise,index,solid,panel):
    lower=LOW
    top=lower+rise
    a=x-w/2.
    b=y-d/2.
    # A recessed toe, legible bevels and a white exposed aggregate planter.
    solid(m,(a+2,b+2,lower-.12),(a+w-2,b+d-2,lower+3.1),138,.5)
    solid(m,(a,b,lower+3.),(a+w,b+d,top-.84),223,.51)
    solid(m,(a-.46,b-.46,top-.94),(a+w+.46,b+d+.46,top-.18),240,.52)
    u,v=uv(256,128)
    mask=sm(.01,.08,np.minimum(u,1.-u))*sm(.002,.124,np.minimum(v,1.-v))
    speck=fbm(u,v,n=14,m=7,layers=4,p=.65,seed=654+index)
    ground=mix((54.,83.,18.),(144.,171.,42.),sat(.56+.36*speck))
    dist=gauss((u-.505)/.24)*gauss((v-.52)/.29)
    ground*=(.73+.27*mask-.46*dist)[...,None]
    label='pg_seed'+str(index)
    write_model_texture(label,ground,clamp=True,plus={'$color2':'[1.14 1.18 1.02]'})
    panel(m,label,[[(xx,yy,top-.11) for xx in (a+.84,a+w-.84)]
                   for yy in (b+.84,b+d-.84)])


def silhouettes(polys,face,w,h):
    # Rectangular skylight above the chamber. Near leaves give crisper contact
    # shadows on the storey below, then dissolve into the architectural wash.
    image=Image.new('L',(2*w,2*h))
    draw=ImageDraw.Draw(image)
    for polygon in polys:
        x,y,z=polygon.T
        if face=='screed':
            t=z-LOW
            px=(x+.42*t-X0)/W
            py=1.-(y+.74*t-NEAR)/(STEP-NEAR)
        else:
            t=(STEP-y)/.74
            px=(x+.42*t-X0)/W
            py=(TERRACE-z+t)/(TERRACE-LOW)
        draw.polygon(list(zip(px*2*w,py*2*h)),fill=255)
    def soft(radius):
        img=image.filter(ImageFilter.GaussianBlur(radius*2))
        return np.asarray(img.resize((w,h),Image.Resampling.BOX),float)/255.
    return .25*soft(2.4)+.16*soft(7.7)


def finish(m,face,cast,panel):
    isfloor=face in ('screed','landing')
    side=face in ('left','right')
    width,height=(512,512) if face!='cap' else (512,128)
    u,v=uv(width,height)
    if side:
        along=NEAR+u*(FAR-NEAR)
        z=SKY-v*(SKY-LOW)
        y=along
        near=np.minimum(y-NEAR,FAR-y)
        foot=z-np.where(y<STEP,LOW,TERRACE)
        ao=1.-.24*gauss(near/20.)-.18*gauss(foot/16.)
        # An angled light break across each reveal. Paler than the courtyard
        # shadows below, with no mirrored copy of a physical lamp.
        light=sm(-6.,6.,z-128.-.43*(y-STEP))
        if face=='left':
            light=.34+.66*light
        else:
            light=.56+.44*sm(-12.,12.,z-11.-.81*(y-STEP))
        g1=along
        g2=z
    else:
        x=X0+u*W
        ao=1.-.17*gauss(np.minimum(x-X0,X1-x)/24.)
        if isfloor:
            start,end=(NEAR,STEP) if face=='screed' else (STEP,FAR)
            y=start+(1.-v)*(end-start)
            g1=x
            g2=y
            ao-=.23*gauss((y-end)/16.)
            ao-=.08*gauss((y-start)/13.)
            light=sm(-7.,7.,y-.35*(x-140.)-93.)
            if face=='screed':
                for cx,cy,w,d,rise,_,_ in BEDS:
                    def contact(x0,y0,r):
                        return gauss(np.maximum(abs(x-x0)-w*.5,0.)/r)*gauss(np.maximum(abs(y-y0)-d*.5,0.)/r)
                    ao-=.43*contact(cx,cy,5.1)+.09*contact(cx,cy,17.)
                    light*=1.-.64*contact(cx+rise*.42,cy+rise*.74,3.8)
        else:
            lo,hi=(LOW,TERRACE) if face=='cap' else (TERRACE,HIGH)
            z=hi-v*(hi-lo)
            g1=x
            g2=z
            ao-=.2*gauss((z-lo)/14.)+.082*gauss((z-hi)/4.3)
            light=sm(-7.,7.,z-11.-.48*(x-167.))
            if face=='rear':
                light=.18+.82*sm(-7.,7.,z-174.-.6*(x-154.))
        if face in ('screed','cap'):
            ao*=1.-silhouettes(cast,face,width,height)
    base=mix((174.,193.,213.),(254.,250.,238.),light)
    if isfloor:
        base*=.98
        base+=np.random.default_rng(952).normal(0.,1.16,size=base.shape[:2])[...,None]
    else:
        # The same single band turns both rear corners, including its joints.
        stripe=sm(125.,126.,z)*sm(164.,163.,z)
        accent=mix((123.,165.,21.),(191.,226.,23.),light)
        base=mix(base,accent,stripe)
    def joint(d,period):
        dist=(d+period*.5)%period-period*.5
        return 1.-.139*gauss(dist/.68)+.047*gauss((dist+1.3)/.61)
    base*=(ao*joint(g1-X0,96.75)*joint(g2-LOW,112.))[...,None]
    tag='pg_yard_'+face
    write_model_texture(tag,base,clamp=True,plus={'$color2':'[1.34 1.31 1.25]'})
    if side:
        x=X0 if face=='left' else X1
        for y0,y1,z0 in ((NEAR,STEP,LOW),(STEP,FAR,TERRACE)):
            us=((y0-NEAR)/(FAR-NEAR),(y1-NEAR)/(FAR-NEAR))
            panel(m,tag,[[(x,y,z) for y in (y0,y1)] for z in (z0,SKY)],us,((SKY-z0)/(SKY-LOW),0.))
    elif isfloor:
        z=LOW if face=='screed' else TERRACE
        panel(m,tag,[[(x,y,z) for x in (X0,X1)] for y in (start,end)])
    else:
        y=STEP if face=='cap' else FAR
        panel(m,tag,[[(x,y,z) for x in (X0,X1)] for z in (lo,hi)])
