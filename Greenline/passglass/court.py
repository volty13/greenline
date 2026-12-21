"""Dry garden in the existing light court behind the lobby glazing.

Local +x runs to the viewer's right, +y away from the aperture and +z up
from the sill. The 224 by 112 opening, the parapets, the sky and the
clearance over the hidden displacements remain those of the original court.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from textiles import uv, gauss, sm, sat, mix, write_model_texture, fbm
import maple
import rockery

X0,X1=-18.,369.
NEAR,STEP,FAR=12.,244.,580.
LOW,TERRACE,HIGH,SKY=-10.,204.,392.,583.8
W=X1-X0
SUN_X,SUN_Y=.412,.453
BEAMS=(36.,126.,216.,306.)


def sun(x,y,z):
    """Visibility of the sky opening and its four physical cross members."""
    t=TERRACE-z
    sx=x-SUN_X*t
    sy=y-SUN_Y*t
    penumbra=1.+np.maximum(0.,t)*.021
    amount=sm(-penumbra,penumbra,sy-NEAR-9.)*sm(-penumbra,penumbra,sx-X0)
    amount*=sm(-penumbra,penumbra,STEP-10.-sy)
    for center in BEAMS:
        amount*=sm(-penumbra,penumbra,abs(sx-center)-5.25)
    return amount


class Shadow:
    """Project the real geometry and leaf cutouts into one sun-space mask.

    Keep separate masks for the stone and ground receivers to avoid casting
    the silhouette of a boulder back onto its own exposed face.
    """
    scale=4.
    def __init__(self):
        self.depth=Image.new('L',(1700,1664))
        self.ink=ImageDraw.Draw(self.depth)
        self.alpha=np.zeros((1664,1700),np.uint8)
        f=(np.arange(66)+.5)/66.
        q,r=np.meshgrid(f*2.,f*2.)
        row=r.astype(int)
        col=q.astype(int)
        self.ij=(row,col)
        self.frac=(q-col,r-row)

    def xy(self,x,y,z):
        # Rays travel along (+SUN_X, +SUN_Y, -1), so points on the
        # same ray must give identical coordinates at the zero plane.
        return ((x+SUN_X*z+36.)*self.scale,(y+SUN_Y*z+32.)*self.scale)

    def opaque(self,grid):
        x,y,z=np.moveaxis(np.asarray(grid),-1,0)
        q=np.stack(self.xy(x,y,z),axis=-1).tolist()
        for a,b in zip(q,q[1:]):
            for x0,x1,y0,y1 in zip(a,a[1:],b,b[1:]):
                self.ink.polygon([tuple(x0),tuple(x1),tuple(y1),tuple(y0)],fill=255)

    def foliage(self,p,tex,mask):
        # Bilinear leaf samples at the same folded-card locations used in
        # the model. A rectangle per spray would leave a solid block on the wall.
        i,j=self.ij
        u,v=self.frac
        x,y=self.xy(*np.moveaxis(p,-1,0))
        def interp(g):
            return ((1.-v)*((1.-u)*g[i,j]+u*g[i,j+1])+
                    v*((1.-u)*g[i+1,j]+u*g[i+1,j+1]))
        sx=interp(x).astype(int)
        sy=interp(y).astype(int)
        a=(interp(tex[:,:,0])*mask.shape[1]).astype(int)
        b=(interp(tex[:,:,1])*mask.shape[0]).astype(int)
        ok=(mask[b,a]>81)&(sy>=0)&(sx>=0)&(sx<self.alpha.shape[1])&(sy<self.alpha.shape[0])
        self.alpha[sy[ok],sx[ok]]=219

    def bake(self):
        blocks=np.maximum(self.alpha,np.asarray(self.depth)).astype('f')/255.
        self.near=ndimage.gaussian_filter(blocks,1.9)
        self.wide=ndimage.gaussian_filter(blocks,8.2)

    def light(self,x,y,z):
        a,b=self.xy(x,y,z)
        def read(mask):
            return ndimage.map_coordinates(mask,[b,a],order=1,mode='constant')
        soft=read(self.wide)
        return sun(x,y,z)*(1.-.81*read(self.near)-.19*soft),soft


def geometry(m,panel,solid):
    shadow=Shadow()
    maple.plant(m,shadow)
    shadow.bake()
    contact=rockery.stones(m,shadow)
    shadow.bake()
    rockery.understory(m,shadow)
    shadow.bake()
    rockery.bed(m,shadow,(X0,X1,NEAR,STEP),contact)
    for face in ('landing','cap','rear','left','right'):
        finish(m,face,shadow,panel)
    solid(m,(X0,STEP-10.,TERRACE-6.),(X1,STEP+.35,TERRACE+.43),219,.54)
    solid(m,(X0,NEAR,TERRACE-6.),(X1,NEAR+9.,TERRACE+.43),203,.54)
    for x in BEAMS:
        solid(m,(x-5.,NEAR+8.,TERRACE-5.),(x+5.,STEP-9.,TERRACE+5.),216,.51)
    solid(m,(X0,FAR-3.,HIGH-5.),(X1,FAR+3.,HIGH+.25),240,.57)

def finish(m,face,shadow,panel):
    """Fold the same limestone and coping detail around all three walls."""
    side=face in ('left','right')
    width,height=(1024,512) if face=='cap' else (512,512)
    u,v=uv(width,height)
    if side:
        along=NEAR+u*(FAR-NEAR)
        z=SKY-v*(SKY-LOW)
        y=along
        near=np.minimum(y-NEAR,FAR-y)
        foot=z-np.where(y<STEP,LOW,TERRACE)
        ao=1.-.24*gauss(near/20.)-.18*gauss(foot/16.)
        ao-=.14*gauss((y-STEP)/9.)*sm(TERRACE,TERRACE-11.,z)
        above=sm(TERRACE-7.,TERRACE+2.,z)
        if face=='left':
            light=.08+.15*sm(-12.,134.,z)+.21*above+.1*gauss((y-STEP)/110.)
            ao-=.11*gauss((y-164.)/52.)*gauss((z-80.)/55.)
        else:
            light=.13+.63*sun(X1,along,z)+.49*above
        g1,g2=along,z
    else:
        x=X0+u*W
        ao=1.-.17*gauss(np.minimum(x-X0,X1-x)/24.)
        if face=='landing':
            y=STEP+(1.-v)*(FAR-STEP)
            g1,g2=x,y
            ao-=.23*gauss((y-FAR)/16.)+.08*gauss((y-STEP)/13.)
            light=sm(-7.,7.,y-.35*(x-140.)-298.)
        else:
            lo,hi=(LOW,TERRACE) if face=='cap' else (TERRACE,HIGH)
            z=hi-v*(hi-lo)
            g1,g2=x,z
            ao-=.26*gauss((z-lo)/14.)+.082*gauss((z-hi)/4.3)
            if face=='rear':
                light=.18+.82*sm(-7.,7.,z-174.-.6*(x-154.))
            else:
                direct,penumbra=shadow.light(x,STEP,z)
                light=.04+.96*direct
                ao*=1.-.11*penumbra-.18*gauss((z-TERRACE+6.)/7.)
                ao-=.145*gauss((x-66.)/72.)*gauss((z-62.)/84.)
                ao-=.115*gauss((x-241.)/65.)*gauss((z-11.)/27.)
    base=mix((146.,168.,188.),(246.,233.,200.),light)
    grain=fbm(u,v,n=40,m=29,layers=4,p=.6,seed=521)
    base*=(1.+.017*grain)[...,None]
    if face!='landing':
        # The thin shadow line below the coping is high enough to leave the
        # pale wall behind the crown clear from either approach.
        joint=gauss((z-178.)/1.18)+.45*gauss((z-173.)/.67)
        base*= (1.-.42*joint)[...,None]
        accent=mix((113.,151.,28.),(190.,220.,43.),light)
        base=mix(base,accent,sm(180.,181.,z)*sm(197.,196.,z))

    def seam(d,period):
        dist=(d+period*.5)%period-period*.5
        return 1.-.133*gauss(dist/.58)+.047*gauss((dist+1.23)/.61)
    base*=(ao*seam(g1-(NEAR if side else X0),96.75)*seam(g2-LOW,112.))[...,None]
    tag='pg_yard_'+face
    write_model_texture(tag,base,clamp=True,plus={'$color2':'[1.1 1.1 1.06]'})
    if side:
        x=X0 if face=='left' else X1
        for y0,y1,z0 in ((NEAR,STEP,LOW),(STEP,FAR,TERRACE)):
            us=((y0-NEAR)/(FAR-NEAR),(y1-NEAR)/(FAR-NEAR))
            panel(m,tag,[[(x,y,z) for y in (y0,y1)] for z in (z0,SKY)],us,((SKY-z0)/(SKY-LOW),0.))
    elif face=='landing':
        panel(m,tag,[[(x,y,TERRACE) for x in (X0,X1)] for y in (STEP,FAR)])
    else:
        y=STEP if face=='cap' else FAR
        panel(m,tag,[[(x,y,z) for x in (X0,X1)] for z in (lo,hi)])
