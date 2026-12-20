"""The plants in the Process Greenline atrium, in unfolded window coordinates."""
from math import cos,sin,pi,sqrt
import random
import numpy as np
from mesh import Mesh
from garden import xyz, WIDTH, RETURN, chart, V
from pigments import foliage_textures, lightwell

def to_world(points):
    u,z,d=np.moveaxis(np.asarray(points),-1,0)
    return xyz(u,z,d)


def grid(model,material,p,uv):
    p=np.asarray(p)
    if hasattr(model, 'side'):
        # Side windows are separated by a solid part of the original wall.
        upper=p[...,1].mean()>755.
        left,right=(22.3,107.8) if upper else (1.2,RETURN-2.85)
        if model.side<0:left,right=-right,-left
        else:left,right=WIDTH+left,WIDTH+right
        base,cap=(801.25,926.55) if upper else (626.,702.25)
    else:
        left,right=1.,WIDTH-1.
        base,cap=626.,974.
    if p[...,1].max()<base or p[...,1].min()>cap or p[...,0].max()<left or p[...,0].min()>right:
        return
    p=np.clip(p,[left,base,.69],[right,cap,10.94])
    model.grid('gd_'+material,to_world(p),uv)


class Grove:
    def __init__(self):
        self.stems=Mesh('gd_canes')
        self.leaves=Mesh('gd_canopy')
        self.ground=Mesh('gd_cushion')
        self.walls=Mesh('gd_backlight')
        self.cast=[]
        self.r=random.Random(920724)
        self.buds=[]

    def jitter(self,a=1.): return self.r.uniform(-a,a)

    def blade(self,model,O,run,rise,sway,bend,wide,tone,rows=4,curl=0.):
        """Bowed bamboo lanceolate leaf, twisted and folded along its midrib."""
        length=max(sqrt(run*run+rise*rise),1.e-6)
        if model==self.leaves and rows==4 and length>19.5:
            t=np.array([0.,.21,.48,.77,1.])
        else:
            t=np.array([0.,.31,.69,1.] if rows==4 else [0.,.48,1.])
        off=np.array([-1.,0.,1.])
        c=(run/length,rise/length)
        flex=4.*t*(1.-t)
        spine=O+np.outer(t,[run,rise,sway])+np.outer(flex,[curl,bend,-.3*sway])
        twist=self.jitter(.92)
        breadth=.5*wide*np.maximum(.035,np.power(np.maximum(np.sin(t*pi),0.),.82))*(1.15-.31*t)
        r=spine[:,None,:]+np.outer(breadth,off)[...,None]*V(-c[1],c[0],twist)
        r[:,1,2]+=.38*breadth
        r[:,:,2]=np.clip(r[:,:,2],.87,10.75)
        s,tt=np.meshgrid([.01,.5,.99],(tone+.92-.84*t)/8.)
        grid(model,'blade',r,np.stack((s,tt),axis=-1))
        if O[1]>700.:
            self.cast.append((np.vstack((r[:,0,:],r[::-1,-1,:])),.85))

    def cane(self,model,O,A,r0,r1,tone,n=7):
        """Each internode has a slight bulge below the next node."""
        theta=np.linspace(0,2*pi,n+1)
        if n>5:
            t=np.array([0.,.095,.185,1.])
            rad=np.array([r0*.97,r0*1.12,r0,r1*.97])
        else:
            t=np.array([0.,1.])
            rad=np.array([r0,r1])
        centers=O+(A-O)*t[:,None]
        # d is positive toward the player. Light falls from the left.
        turn=np.stack((-np.cos(theta),np.zeros_like(theta),np.sin(theta)),axis=-1)
        pts=centers[:,None,:]+rad[:,None,None]*turn[None,:,:]
        s,v=np.meshgrid(np.linspace(.006,.994,n+1),(tone+.96-.92*t)/8.)
        grid(model,'culm',pts,np.stack((s,v),axis=-1))
        if A[1]>699:
            self.cast.append((pts[[0,0,-1,-1],[0,n//2,n//2,0]],1.))

    def spray(self,m,origin,side,length,rise,sun,modelscale=1.,low=False):
        """Twig with alternate leaf pairs and a terminal fan."""
        dx=side*length
        dz=rise
        dd=self.jitter(3.)
        bow=self.r.uniform(2.4,6.1)*modelscale

        def central(t):
            p=origin+V(dx*t,dz*t+4*t*(1.-t)*bow,dd*t)
            p[2]=np.clip(p[2],1.2,10.)
            return p

        t=np.linspace(0,1,5)
        spine=np.array([central(q) for q in t])
        width=np.linspace(.56,.075,len(t))*modelscale
        normal=np.gradient(spine,axis=0)
        normal=np.stack((-normal[:,1],normal[:,0],np.zeros_like(normal[:,0])),axis=-1)
        normal*= (width/np.maximum(np.linalg.norm(normal,axis=-1),1.e-7))[:,None]
        tips=np.stack((spine-normal,spine+normal),axis=1)
        mid=max(0,min(7,sun-1))
        sx,sy=np.meshgrid([.178,.353],(mid+.96-.91*t)/8.)
        grid(m,'culm',tips,np.stack((sx,sy),axis=-1))
        phase=self.r.uniform(-.67,.66)
        count=self.r.randint(8,13) if not low else self.r.randint(6,10)
        for k in range(count):
            frac=.17+.83*(k/(count-1.))**.81
            O=central(frac)
            sideleaf=(-1.)**k
            droop=(frac-.4)*.68
            ang=phase+sideleaf*self.r.uniform(.38,1.31)-droop+self.jitter(.37)
            if k==count-1:ang=self.r.uniform(-.84,.12)
            size=self.r.uniform(12.,24.)*(1.-.26*frac)*modelscale
            width=size*self.r.uniform(.126,.218)
            run=cos(ang)*size*side
            reach=(sin(ang)-.425)*size
            curl=side*self.r.uniform(.24,2.1)*modelscale
            bend=self.r.uniform(1.4,4.25)*modelscale
            tone=min(7,max(0,sun+self.r.choice((-2,-1,-1,0,0,0,1,1,2))))
            self.blade(m,O,run,reach,self.jitter(5.1),bend,width,tone,4,curl)

    def trunk(self,x,xend,top,radius,d,sun,scale=1.,pier=False):
        z0=628.
        intervals=round((top-z0)/(24.*scale))
        t=np.linspace(0,1,intervals+1)
        for i in range(1,len(t)-1):t[i]+=self.jitter(.15)/intervals
        lean=self.jitter(2.9)
        warp=self.jitter(1.)
        segs=[]
        for i,q in enumerate(t):
            z=z0+(top-z0)*q
            side=x+q*(xend-x)+sin(q*pi)*lean+self.jitter(.19)
            de=d+warp*sin(q*2.5)+self.jitter(.11)
            r=radius*(1.-.58*q*q)*(1. if pier else 1.14)
            # Keep the original three-way window usable at eye height.
            if z<705.:r*=.72
            segs.append((V(side,z,de),r))
        if not pier and top>770.:
            self.buds.append([p for p,r in segs])
        for i,((o,r0),(a,r1)) in enumerate(zip(segs,segs[1:])):
            lit=min(7,max(0,sun+self.r.choice((-1,0,0,0,0,1))))
            self.cane(self.stems,o,a,r0,r1,lit,7 if radius>1.3 else 5)
            if a[1]<651:continue
            if pier and 670<a[1]<803:continue
            # A high clear understory. A few new shoots at the top of
            # the lower sight strip reprise the cover of the planting bed.
            rel=(a[1]-z0)/(top-z0)
            chance=.22 if rel<.56 else (.47 if rel<.78 else .68)
            if not pier and a[1]<749.:chance=.026
            if pier and a[1]<801.:chance=.07
            if self.r.random()>chance and i<intervals-1:continue
            n=2 if i==intervals-1 or (i>intervals*.65 and self.r.random()<.54) else 1
            sense=self.r.choice((-1,1))
            for k in range(n):
                sign=sense*(-1)**k
                reach=(self.r.uniform(9.,24.) if i<intervals-1 else self.r.uniform(5.,15.))*scale
                climb=self.r.uniform(.3,10.5)*scale
                if i==intervals-1:climb=self.r.uniform(5.,13.)*scale
                lit=min(7,max(0,sun+self.r.choice((-1,0,0,0,1,1,2))))
                self.spray(self.leaves,a,sign,reach,climb,lit,scale)

    def moss(self,x,z,w,h,d,raised=False):
        """A low dome of moss with irregular margins, then new blades and buds."""
        h*=1. if raised else .48
        t=np.linspace(0,pi*.55,6)
        q=np.linspace(0,2*pi,14)
        u,v=np.meshgrid(q,t)
        jitter=np.array([[self.jitter(.105) for k in q] for j in t])
        jitter[:,-1]=jitter[:,0]
        wave=1+jitter+.045*np.cos(5*u+.3)*np.sin(2*v)+.06*np.cos(3*u)
        xx=x+w*np.cos(u)*np.sin(v)*wave
        yy=z+h*np.cos(v)*(1+jitter)
        dd=d+3.46*np.sin(u)*np.sin(v)*wave
        cam=np.stack((xx,yy,dd),axis=-1)
        s,t=np.meshgrid(np.linspace(0.,1.,len(q)),np.linspace(.015,.77 if raised else .97,len(t)))
        grid(self.ground,'moss',cam,np.stack((s,t),axis=-1))
        for i in range(18):
            dx=self.jitter(w*.92)
            p=V(x+dx,z+h*sqrt(1.-(dx/w)**2)*.91,d+self.jitter(1.6)+.6)
            self.blade(self.ground,p,self.jitter(2.4),self.r.uniform(.76,2.55),
                       self.jitter(1.),.10,self.r.uniform(.35,1.65),self.r.randint(1,6),3)

    def corner_planting(self):
        """A low second tier which frames the window clear of the main view."""
        old=self.r
        self.r=random.Random(384731)
        # A long pale young cane catches the light on the left of the grove.
        self.trunk(147.,115.,894.,1.64,6.45,4,.93)
        for x,w,h in ((26.,10.,10.4),(43.,8.,12.7),(68.,11.,9.2),(85.,10.,14.1),
                      (277.,8.,9.5),(292.,10.,14.2),(309.,12.,11.1),(322.,7.,9.8)):
            self.moss(x,627.9,w,h,7.36,raised=True)
            for k in range(13):
                dx=self.jitter(.92)*w
                p=V(x+dx,627.9+h*.79*np.sqrt(1.-(dx/w)**2),8.+self.jitter(1.75))
                run=self.jitter(4.5)
                self.blade(self.ground,p,run,self.r.uniform(2.,4.5),self.jitter(1.7),
                           self.r.uniform(.25,.87),self.r.uniform(1.,2.15),
                           self.r.choice((2,3,4,5,5,6,6,7)),3,run*.12)
        self.r=old

    def grassy(self,x,d,stretch=1.):
        for j in range(12):
            p=V(x+self.jitter(3.),628+self.r.uniform(.1,2.4),d+self.jitter(1.4))
            reach=self.r.uniform(6.,16.)*stretch
            dx=self.jitter(8.)
            self.blade(self.ground,p,dx,reach,self.jitter(3.1),2.7,
                       self.r.uniform(.77,1.81),self.r.randint(1,7),4,dx*.14)

    def inner_layer(self):
        """A second, looser layer of younger growth around the mature shafts.

        Attach to real internodes and vary light by elevation and lateral
        location, letting some light reach the small fans in the understory.
        """
        old=self.r
        self.r=random.Random(9423)
        for i,buds in enumerate(self.buds):
            root=buds[0]
            apex=buds[-1][1]
            out=1 if i%2 else -1
            starts=[(apex-self.r.uniform(6.,25.),out),
                    (apex-self.r.uniform(43.,70.),-out)]
            if 139.<root[0]<276.:
                starts.append((self.r.uniform(755.,827.),out))
            for idx,(z,sign) in enumerate(starts):
                p=min(buds,key=lambda pos:abs(pos[1]-z))
                # Sun from the skylight rakes the uppermost new leaves. The
                # adjoining clusters remain darker even on the same trunk.
                u,z,d=p
                sunny=abs((u+.58*z)%102.-53.)<14.5 or z>883.
                tone=self.r.choice((5,6,6,7)) if sunny else self.r.choice((1,2,2,3,4))
                spread=self.r.uniform(12.,24.)
                climb=self.r.uniform(6.,16.) if idx==0 else self.r.uniform(-7.,9.)
                scale=self.r.uniform(.90,1.23)
                self.spray(self.stems,p,sign,spread,climb,tone,scale)
            # Keep the new shoots behind the crossbar and above the view lane.
            if i in (0,1,3,7,9,10,14,17,18):
                p=min(buds,key=lambda pos:abs(pos[1]-707.))
                self.spray(self.stems,p,-out,12.,6.,self.r.choice((2,4,5)),.67,True)
        self.r=old

    def garden(self):
        for args in [
            (119,114,799,1.15,3.,4), (132,135,855,1.40,6.5,4),
            (150,146,865,1.78,4.,3), (161,173,836,1.3,7.6,2),
            (176,165,881,1.95,6.8,1), (174,181,810,1.09,3.3,5),
            (190,197,891,1.38,4.,4), (202,197,843,1.08,8.,3),
            (209,207,904,1.91,7.,2), (222,229,864,1.24,3.5,3),
            (231,243,893,1.18,7.5,4), (248,239,846,1.33,4.,2),
            (258,250,796,1.4,7.,2), (267,273,843,1.22,4.1,2),
            (280,284,868,1.7,6.8,1), (293,297,860,1.3,4.,3),
            (296,302,766,1.18,7.2,4)]:
            self.trunk(*args)
        # Young saplings occupy one corner, below the main canopy.
        for start,end,top in ((96,87,683),(105,115,725),(113,108,710),(123,117,738),(131,149,708)):
            self.trunk(start,end,top,.89,self.r.uniform(3.,7.),4,.67)
        for a,w,h in [(40,12,12),(62,14,15),(84,14,13),(108,15,16),(133,15,17),
                      (159,16,16),(181,14,17),(197,11,11),(216,13,13),
                      (235,18,16),(259,13,14),(278,12,11),(298,12,11),(315,11,9)]:
            self.moss(a,627.9,w,h,self.r.uniform(4.5,6.1))
        for a in (41,57,79,92,99,112,123,136,157,161,211,228,247,261,283,311):
            self.grassy(a,self.r.uniform(3.,7.),self.r.uniform(.72,1.26))

        # A few shoots have grown through the main stand. They remain light
        # and sparse to keep the view through the lower glass open.
        self.trunk(242,255,867,1.15,3.5,3,.87)
        self.trunk(124,130,829,.95,6.6,4,.72)
        self.trunk(188,214,852,1.24,4.1,3,.81)
        self.trunk(140,113,743,.76,5.2,2,.61)
        self.inner_layer()
        self.corner_planting()

        # Inset side walls pick up the same grove through the two narrow upper lights.
        for side in (-1,1):
            for m in (self.stems,self.leaves,self.ground):m.side=side
            start=0. if side<0 else WIDTH
            turn=lambda p: start+side*p
            for i,(x,xt,top) in enumerate([(31,36,858),(43,40,879),(51,55,854),
                    (62,61,892),(71,68,874),(79,83,892),(88,93,855),(97,91,864)]):
                self.trunk(turn(x),turn(xt),top,self.r.uniform(.85,1.42),
                           self.r.uniform(3.5,7.4),self.r.randint(1,4),.62,True)
            for x in (24.,41.,61.,86.,107.):
                self.moss(turn(x),627.9,self.r.uniform(9.,14.),self.r.uniform(8.,14.),
                          self.r.uniform(4.5,6.3))
                self.grassy(turn(x),self.r.uniform(3.,7.),self.r.uniform(.57,1.))
            old=self.r
            self.r=random.Random(9423+side)
            for k,at in enumerate((35.,59.,88.)):
                self.spray(self.stems,V(turn(at),700.,5.2),side*(-1.)**k,
                           11.,-2.,self.r.choice((1,3,5)),.76,True)
            self.r=old
        # Clip both sets of shoots to their real bays using the wall plane.
        self.recesses()

    def recesses(self):
        for name,a,b,z0,z1 in (('well',.2,WIDTH-.2,703.,974.),
                                ('west',-108.6,-21.5,802.,926.),
                                ('east',WIDTH+21.5,WIDTH+108.6,802.,926.)):
            lightwell(self.cast,name,a,b,z0,z1,name!='well')
            chart(self.walls,'gd_'+name,a,b,z0,z1,.42)


def forest():
    foliage_textures()
    g=Grove()
    g.garden()
    return [g.walls,g.stems,g.leaves,g.ground]

