"""Paint the six Process freight shells in their own local coordinates.

One continuous enamel finish per folded side. Identification, corner colour
and the leaf are part of the metal itself, with no floating decal geometry.
"""
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import map_coordinates
from mid import daylight, detail
from textiles import write_model_texture,sm

WHITE,LIME,INK,LEAF,FOG,SILVER=range(6)
# The cool half of the sky remains in shade, including the green door.
# The same paints are warmer in direct sunlight.
SHADED=np.array([[184,197,209],[117,160,17],[24,56,59],[52,96,55],
                 [139,180,158],[156,173,187]],'f')
LIT=np.array([[245,239,222],[181,221,22],[37,75,72],[68,129,50],
             [199,226,179],[223,229,226]],'f')

@lru_cache(None)
def face(size,weight=640,width=100):
    font=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',size)
    font.set_variation_by_axes([weight,width])
    return font

class Paint:
    """Small vector drawing surface expressed in Source units, upright Y."""
    def __init__(self,w,h,bounds):
        self.w,self.h=w,h
        self.left,self.low,right,high=bounds
        self.top=high
        self.scale=np.array((2*w/(right-self.left),2*h/(high-self.low)))
        self.mask=Image.new('L',(2*w,2*h),WHITE)
        self.draw=ImageDraw.Draw(self.mask)
    def xy(self,x,y):
        return ((x-self.left)*self.scale[0],(self.top-y)*self.scale[1])
    def poly(self,color,vertices):
        self.draw.polygon([self.xy(*v) for v in vertices],fill=color)
    def box(self,color,x0,y0,x1,y1):
        self.poly(color,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)])
    def text(self,color,x,y,cap,word,weight=640,width=100,spacing=0,center=False):
        font=face(int(round(self.scale[1]*cap/.71)),weight,width)
        if center:
            length=sum(font.getlength(l)/self.scale[0] for l in word)+spacing*(len(word)-1)
            x-=length/2.
        for letter in word:
            self.draw.text(self.xy(x,y),letter,font=font,fill=color,anchor='ls')
            x+=font.getlength(letter)/self.scale[0]+spacing
    def leaf(self,x,y,size,main,accent):
        # Paired curved blades separated by a tapering cut, each with a
        # different tangent at the root. The same mark fits a lock plate.
        def curve(a,b,c,d):
            t=np.linspace(0,1,37)[:,None]
            return ((1.-t)**3*a+3*t*(1.-t)**2*b+3*t*t*(1.-t)*c+t**3*d)
        for col,a,b,c,d,e,f in [
                (accent,(.37,.05),(-.02,.08),(-.02,.43),(.015,.68),(.29,.64),(.49,.43)),
                (main,(.425,.04),(.43,.58),(.6,.9),(.994,.99),(.993,.59),(.91,.17))]:
            path=np.vstack((curve(a,b,c,d),curve(d,e,f,a)))
            self.poly(col,path*size+[x,y])
    def render(self,illumination,relief):
        labels=np.asarray(self.mask)
        # 2x2 subpixel coverage for the silhouette and small type.
        shade=SHADED[labels].reshape(self.h,2,self.w,2,3).mean((1,3))
        light=LIT[labels].reshape(self.h,2,self.w,2,3).mean((1,3))
        color=shade+illumination[...,None]*(light-shade)
        return np.clip(np.rint(color*relief[...,None]),0,255).astype('u1')

def interpolate(values,u,v):
    """Sample a rectilinear grid with irregularly spaced supports."""
    y,x=np.broadcast_arrays(v[:,None],u[None,:])
    return map_coordinates(np.asarray(values,'f'),[y,x],order=1,mode='nearest')

class Livery:
    def __init__(self,name,prop,tri,base,top):
        self.name=name
        self.origin=np.array(prop[:3],'f')
        self.rotation=np.array([1.,1.,1.] if prop[4]==0 else [-1.,-1.,1.],'f')
        self.base,self.top=base,top
        self.tri=tri
        self.bay='05' if self.origin[1]>0 else '07'
        self.serial=self.bay+('1' if top else '2' if base else '3')
        self.walls=np.zeros((1024,2048,3),'u1')
        self.ends=np.zeros((1024,1024,3),'u1')
        self.built=set()

    def flank(self,art,d):
        # Local +X is the lock end, with the colour continuing onto the
        # matching door. The stack reads as one large mark over a quiet base.
        r=-d
        def sweep(x,tilt,span,color):
            art.poly(color,[(r*x,0),(r*(x+span),0),(r*(x+span+tilt),150),(r*(x+tilt),150)])
        if self.top:
            sweep(64,84,252,LIME)
            sweep(48,84,8,LEAF)
            if d<0:
                # The hut sits flush to this side up to world X 176
                # (local X -88). Centre the type on the exposed white
                # panel between that return and the green stripe. The car
                # below already carries the leaf and the bay number.
                art.text(INK,0,65,21,'GREENLINE',690,91,1.2,True)
            else:
                art.leaf(-62,48,57,LEAF,LIME)
                art.text(INK,7,63,26,'GREENLINE',690,89,1.3)
        elif self.base:
            # At the two stacking rails use the same world-space X.
            # The origin of the upper container sits 16 units farther in.
            sweep(125.52,-78,212,LIME)
            sweep(109.52,-78,8,LEAF)
            art.box(FOG,-234*r,5,50*r,12)
            code=-196 if r>0 else 110
            art.text(INK,code,101,8,'GLNU  '+self.serial+'  427',620,85,.6)
            art.box(INK,code,94,code+52,95)
            for x in range(9):
                art.box(INK,code+x*2.7,87,code+1+x*2.7,91)
        else:
            sweep(76,84,226,LIME)
            sweep(60,84,8,LEAF)
            art.leaf(-65,58,50,LEAF,LIME)
            art.text(INK,2,70,25,self.bay,660,85,1.)
            art.box(FOG,-234*r,5,52*r,10)

    def door(self,art,d):
        # Midnight glass on the inward end stays transparent-looking. The
        # outward pair uses a lime right door and white maintenance panel.
        if d>0:
            art.box(LIME,.0,0,65,152)
            art.leaf(-36.5,91,22,LEAF,LIME)
            art.text(INK,25.5,94,15,self.bay,700,82,.35,True)
            art.box(INK,16,90,35,90.88)
            art.text(INK,25.5,85,2.7,'GLNU '+self.serial,630,86,.1,True)
            art.box(LIME,-65,5,0,15)
            art.box(LEAF,-65,16.3,0,18.3)
        else:
            art.box(LIME,-65,5,65,18)
            art.leaf(-36.5,91,22,LEAF,LIME)
            art.text(INK,25.5,94,15,self.bay,700,82,.35,True)
        # Small load plate clear of the lower hinge and locking rod.
        art.box(INK,-35.8,34,-15.8,46)
        art.text(WHITE,-33.5,40.5,2.7,'22G1',700,96,.2)
        for k,r in enumerate((13.,9.,15.)):
            art.box(WHITE,-33.5,36.+k*1.1,-33.5+r,36.4+k*1.1)

    def enamel(self,m,kind,d,pts,n,gain):
        """Map artwork and world-space daylight directly onto the mesh."""
        normal=n*self.rotation
        if kind=='side':
            atlas,tag=self.walls,'skin'
            w,h=2016,480
            sx,sy=16,(16 if d<0 else 528)
            limits=(-233.55,5.,233.55,144.)
            ax,ay=-d*pts[...,0],pts[...,2]
            origin=np.array([0.,65.12*d,0.])
            right,up=np.array([-d,0.,0.]),np.array([0.,0.,1.])
        elif kind=='deck':
            atlas,tag=self.ends,'cap'
            w,h=992,320
            sx,sy=16,16
            limits=(-233.55,-65.,233.55,65.)
            ax,ay=pts[...,0],pts[...,1]
            origin=np.array([0.,0.,149.82])
            right,up=np.array([1.,0.,0.]),np.array([0.,1.,0.])
        else:
            atlas,tag=self.ends,'cap'
            w,h=480,624
            sx,sy=16 if d>0 else 528,368
            limits=(-60.,6.8,60.,142.65)
            ax,ay=d*pts[...,1],pts[...,2]
            origin=np.array([234.03*d,0.,0.])
            right,up=np.array([0.,d,0.]),np.array([0.,0.,1.])
        left,bottom,rightmost,top=limits
        u=(ax-left)/(rightmost-left)
        v=(top-ay)/(top-bottom)
        uv=np.stack(((sx+u*w)/atlas.shape[1],(sy+v*h)/atlas.shape[0]),axis=-1)
        m.mesh.grid(self.name+'_'+tag,pts[...,[1,0,2]]*[1,-1,1],uv)
        # Both lock doors share the same chart. Construct it from a single
        # leaf mirrored around the central gasket to retain edge shading.
        if (kind,d) in self.built:return
        self.built.add((kind,d))
        assert np.min(np.diff(u,axis=1))>0. and np.max(np.diff(v,axis=0))<0.
        horiz=(np.arange(w,dtype='f')+.5)/w
        vert=(np.arange(h,dtype='f')+.5)/h
        if kind=='door':
            horiz=.5+np.sign(u.mean()-.5)*np.abs(horiz-.5)
        ix=np.interp(horiz,u[0],np.arange(u.shape[1]))
        iy=np.interp(vert,v[::-1,0],np.arange(len(v))[::-1])
        profile=interpolate(gain,ix,iy)
        art=Paint(w,h,limits)
        if kind=='side':self.flank(art,d)
        elif kind=='door':self.door(art,d)
        # The deck retains the white enamel base with just the pressed
        # seams, sunlight and contact shadows. Its sockets are separate.
        height=top-bottom
        width=rightmost-left
        dot=normal@daylight.SUN
        if dot>0:
            ny,nx=round(height*1.75),round(width*1.75)
            # Shadow projection uses the same solar disk and clock position
            # as the surrounding paving. Self-occlusion uses the metal relief.
            px=((np.arange(nx)+.5)/nx*width+left)[None,:,None]
            py=(top-(np.arange(ny)+.5)/ny*height)[:,None,None]
            p=self.origin+(origin+px*right+py*up)*self.rotation
            vis=detail.cast_fine(daylight,self.tri,p.astype('f'),normal)
            sun=interpolate(vis,(np.arange(w)+.5)/w*nx-.5,(np.arange(h)+.5)/h*ny-.5)
            sun*=min(1.,.52+.58*dot)
        else:
            sun=np.zeros((h,w),'f')
        if kind=='deck':
            # Small specular shoulders on the raised seams, no mirror shine.
            sun=.22+.78*sun
            relief=np.clip(.99+.72*(profile-1.),.52,1.24)
        else:
            relief=np.clip(.997+.72*(profile-1.),.45,1.19)
            relief*=1.-.065*sm(.76,1.,vert)[:,None]
        rect=art.render(sun,relief)
        atlas[sy-16:sy+h+16,sx-16:sx+w+16]=np.pad(rect,((16,16),(16,16),(0,0)),mode='edge')

    def save(self):
        for suffix,atlas in [('skin',self.walls),('cap',self.ends)]:
            write_model_texture(self.name+'_'+suffix,atlas,clamp=True,
                                plus={'$noshadow':'1','$color2':'[1.19 1.18 1.16]'})
        assert len(self.built)==(4 if self.top or self.base else 5)
