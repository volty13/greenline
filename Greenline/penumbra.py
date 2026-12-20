"""Fine, continuous solar illumination on the portal walls, side ramps and returns.
Keep the engine's coarse baked lightmaps for broad sky fill and contact occlusion.
Project the high-frequency part of the window masks in real-world coordinates.
"""
from pathlib import Path
import numpy as np
from dataclasses import dataclass
import inspect,hashlib
import textiles
from sun import roof,within,step

def side_sun(current,x,y,z):
    """Project the same two frame bars across the floor, incline and far wall."""
    near=np.minimum(y,2560.-y)
    dz=z-480.
    # Match the existing z480 floor exactly at the foot of the incline.
    line=x+.09*(near-1000.)-.325*dz
    mullion=within(line,3597.,3632.,3.8)
    transverse=within(y-.40*dz+.065*(x-3424),819.,831.,3.2)
    light=.93*(1.-.86*np.maximum(mullion,transverse))
    # Stop in the shade of the upper gallery. Soften the join to the
    # existing octagonal skylight away from the face of each ramp.
    weight=within(x,3575.,3810.,37.)*within(near,600.,883.,34.)
    return current+(light-current)*weight

@dataclass(frozen=True)
class Panel:
    name:str
    finish:str
    axis:int  # constant axis. Inclined panels have x and y gradients as well.
    offset:float
    u0:int
    v0:int
    w:int
    h:int
    rate:int=4
    dx:float=0.
    dy:float=0.
    @property
    def fill(self):
        return {'porcelain':.56,'floor':.73,'ramp':.84,'wall':.83,'white':.8}[self.finish]
    def mask(self,u,v):
        # Corresponding projected sunlight functions in sun.lighting.
        if self.axis==2:
            x,y=u,v
            z=self.offset+x*self.dx+y*self.dy
            if self.name=='cap_entry':
                k=y+.257*(x-3200.)
                slat=within(k,1228.,1250.,2.1)*step(x-3263.,2.1)
                cross=within(x-.103*(y-1200.),3273.,3302.,2.2)*step(k-1234.,2.)
                return step(1293-y,3.8)*step(x-3194,4.2)*(1.-.85*np.maximum(slat,cross))
            left=np.minimum(y,2560.-y)
            lit=roof(x,y,z)*(1.-.8*step(abs(y-1280.)-687,75))
            side=within(x,3160,3750,12)*step(970-left,14)*step(left-616,18)
            cut=1.-.83*within((x-.48*y+.25*z)%238,42,76,5)
            lit=np.maximum(lit,side*cut*.85*step(620.-z,42.))
            return side_sun(lit,x,y,z)
        if self.axis==0:x,y=np.broadcast_to(np.float32(self.offset),u.shape),u
        else:x,y=u,np.broadcast_to(np.float32(self.offset),u.shape)
        z=-v
        if self.finish=='porcelain':
            return side_sun(roof(x,y,z),x,y,z)*.61
        if self.axis==0:
            along=y-.4*z
            return within((along+84)%417,34.,297.,7.)*(1.-.83*within((along+84)%417,167.,196.,4.8))*.95
        left=np.minimum(y,2560-y)
        along=x+.68*z+.16*(left-620.)
        stripes=within((along+65)%364,58,208,7.)*(1.-.87*within((along+65)%364,141,163,4.1))
        return stripes*(.66+.22*step(z-902.,180.))
    def uv(self,s,i):
        a=np.zeros((2,4),'f')
        a[0,int(self.axis==0)]=1.
        if self.axis==2:a[1,1]=1.
        else:a[1,2]=-1.
        a[:,3]=[-self.u0,-self.v0]
        a[:,:3]*=s.flip[i]
        a[:,3]+=a[:,:3]@s.pivot[i]
        return a*self.rate
    def render(self,tex):
        w,h=self.w*self.rate,self.h*self.rate
        out=np.empty((h,w,3),'u1')
        if self.rate==2:
            n=len(tex)//2
            tex=tex.astype('f').reshape(n,2,n,2,3).mean((1,3))
        a=np.arange(w)+self.u0*self.rate
        b=np.arange(h)+self.v0*self.rate
        u=(a.astype('f')+.5)/self.rate
        ambient=np.array({'wall':(.91,.935,.96),'porcelain':(.91,.904,.969),'white':(.845,.867,.89),
                          'ramp':(.83,.848,.907),'floor':(.8,.81,.851)}[self.finish],'f')
        sun=np.array([.348,.279,.205],'f')
        denom=ambient+self.fill*sun
        for r in range(0,h,64):
            rows=b[r:r+64]
            v=(rows.astype('f')+.5)/self.rate
            x,y=np.broadcast_arrays(u[None,:],v[:,None])
            base=tex[rows[:,None]%len(tex),a[None,:]%len(tex)]
            lit=self.mask(x,y)
            ratio=(ambient+lit[...,None]*sun)/denom
            out[r:r+len(rows)]=np.clip(np.rint(base*ratio),0,255)
        return out

# Origins are aligned to the corresponding porcelain or metal panel module.
# Panel extents include a rim for interpolation and mipmap filtering.
PANELS=[
    Panel('clerestory','wall',1,640,2048,-1280,2048,512,2),
    Panel('pier','wall',1,640,3328,-896,256,512),
    # The ribs on either side of the pipe wall have just two original lightmap
    # samples across their widths. Carry the pattern over their flanges too.
    Panel('pier_back','wall',1,632,3328,-896,256,512),
    Panel('pier_cap','white',1,636,3200,-1024,512,512,2),
    Panel('pier_rear','white',1,604,3200,-1024,512,512,2),
    Panel('pier_liner','white',1,622,3328,-768,256,256,2),
    Panel('near_clad','white',1,642,2880,-1280,128,1024,2),
    Panel('near_web','white',1,678,2880,-1280,128,1024,2),
    Panel('far_clad','white',1,642,3968,-1280,128,1024,2),
    Panel('far_web','white',1,678,3968,-1280,128,1024,2),
    Panel('upright_a','white',0,4004,576,-1280,512,1024,2),
    Panel('upright_b','white',0,4004,1472,-1280,512,1024,2),
    Panel('overdoor','wall',0,4040,512,-1280,2048,512,2),
    Panel('return_e','porcelain',0,3768,512,-608,512,128),
    Panel('return_w','porcelain',0,3768,1536,-608,512,128),
    Panel('return_n','porcelain',1,1920,2816,-608,1024,128),
    Panel('return_s','porcelain',1,640,2816,-608,1024,128),
    Panel('plinth_a','porcelain',1,1120,3328,-608,512,128),
    Panel('plinth_b','porcelain',1,1440,3328,-608,512,128),
    Panel('wing_a','ramp',2,896,3584,608,256,256,4,0.,-.5),
    Panel('wing_b','ramp',2,-384,3584,1696,256,256,4,0.,.5),
    Panel('wing_c','ramp',2,2048,2912,608,256,512,4,-.5,0.),
    Panel('wing_d','ramp',2,2048,2912,1600,256,512,4,-.5,0.),
    Panel('wing_e','ramp',2,-1252,3552,224,512,256,4,.5,0.),
    Panel('wing_f','ramp',2,-1252,3552,2080,512,256,4,.5,0.),
    # White side mouldings share the same light projection as the adjacent slope.
    Panel('cap_a','white',2,896,3584,608,256,256,2,0.,-.5),
    Panel('cap_b','white',2,-384,3584,1696,256,256,2,0.,.5),
    Panel('cap_c','white',2,2048,2912,608,256,512,2,-.5,0.),
    Panel('cap_d','white',2,2048,2912,1600,256,512,2,-.5,0.),
    Panel('cap_entry','white',2,-1120,3168,1152,256,256,2,.5,0.),
    Panel('lip_a','floor',2,576,3328,384,1024,512,2),
    Panel('lip_b','floor',2,576,3328,1792,1024,512,2),
    Panel('walk_a','floor',2,576,3584,512,512,512,4),
    Panel('walk_b','floor',2,576,3584,1408,512,512,4)
]
SHEETS={p.name:p for p in PANELS}
def select(s,i,k):
    x,y,z=s.ct[i]; nx,ny,nz=s.nrm[i]
    left=min(y,2560.-y)
    if k=='white' and .85<nz<.92 and abs(z-528.)<.01:
        if abs(ny)>.3:return 'cap_a' if y<1280 else 'cap_b'
        if nx>.3:return 'cap_c' if y<1280 else 'cap_d'
        if nx<-.3 and 3200<x<3400:return 'cap_entry'
    if k=='white' and s.low[i,2]>=575.99 and s.high[i,2]<=1216.01:
        # A few mirrored cuts end 1/256 unit off a whole coordinate.
        # Snap the classification only, retaining the actual face and UVs.
        x,left=round(x,2),round(left,2)
        if abs(ny)>.99 and s.low[i,0]>=3308 and s.high[i,0]<=3604 and s.high[i,2]<=956:
            if left in (636,640):return 'pier_cap'
            if left in (600,604,608):return 'pier_rear'
            if left in (620,624) and z==640:return 'pier_liner'
        if abs(ny)>.99 and x in (2924,4020) and left in (640,644,676,680):
            return ('near_' if x==2924 else 'far_')+('clad' if left<=644 else 'web')
        if abs(nx)>.99 and 4000<=x<=4040 and 640<=left<=1000 and s.high[i,1]-s.low[i,1]<=40:
            return 'upright_a' if y<1280 else 'upright_b'
    if k=='ramp':
        if abs(ny)>.3:return 'wing_a' if y<1280 else 'wing_b'
        if nx>.3 and abs(z-528.)<.01:return 'wing_c' if y<1280 else 'wing_d'
        if x>3500:return 'wing_e' if y<1280 else 'wing_f'
    if k=='wall':
        if abs(ny)>.99 and left==632 and 3340<x<3570 and z==768:return 'pier_back'
        if abs(ny)>.99 and min(y,2560.-y)==640:
            if z>=960:return 'clerestory'
            if 3328<x<3584 and 576<z<832:return 'pier'
        if nx<-.99 and x==4040 and z>=960:return 'overdoor'
    if k=='porcelain' and z<=576:
        if abs(nx)>.99 and x==3768:return 'return_e' if y<1280 else 'return_w'
        if abs(ny)>.99:
            if y==1920:return 'return_n'
            if y==640:return 'return_s'
            if y==1120:return 'plinth_a'
            if y==1440:return 'plinth_b'
    if k=='floor' and nz>.995 and z==576 and s.low[i,0]>=3584 and s.high[i,0]<=4096:
        if s.low[i,1]>=640 and s.high[i,1]<=1024:return 'walk_a'
        if s.low[i,1]>=1452 and s.high[i,1]<=1920:return 'walk_b'
    if k=='floor' and nz>.995 and z==576 and 3328<=s.low[i,0]<3810 and s.high[i,0]>=3536:
        if s.low[i,1]>=384 and s.high[i,1]==640:return 'lip_a'
        if s.low[i,1]==1920 and s.high[i,1]<=2304:return 'lip_b'

def make(out,root,texture):
    # Reuse the exact coating shader, highlights and material response for the adjacent panels.
    src=Path(__file__).read_bytes()+inspect.getsource(roof).encode()
    refs={}
    for p in PANELS:
        if p.finish not in refs:refs[p.finish]=texture(p.finish)
        ref=refs[p.finish]
        old='greenline/gl_'+p.finish
        key='greenline/gl_'+p.name
        stamp=root/(p.name+'.sha')
        mat=root/(key+'.vtf')
        digest=hashlib.sha256(src+ref.tobytes()+p.name.encode()).hexdigest()
        if not (mat.is_file() and stamp.is_file() and stamp.read_text()==digest):
            tex=p.render(ref)
            textiles.vtf(key,tex,clamp=True)
            stamp.write_text(digest)
        out['materials/'+key+'.vtf']=mat.read_bytes()
        out['materials/'+key+'.vmt']=out['materials/'+old+'.vmt'].replace(old.encode(),key.encode())

