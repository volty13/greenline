"""Survey of Process F12 (revision 106). Work in RED coordinates on both ends."""
from source_map import *
from pathlib import Path
import json
BASE=Path(__file__).parent.resolve()
class Atlas:
    def __init__(self,v):
        self.v=v
        n=len(v.faces)
        self.model=np.zeros(n,int)
        self.pivot=np.zeros((n,3))
        self.typ=np.full(n,'world',dtype=object)
        self.xyz=[]
        for i,m in enumerate(v.models):
            if i==0:continue
            ent=next((x for x in v.ents if x.get('model')=='*'+str(i)),{})
            s=slice(m['first'],m['first']+m['n'])
            self.pivot[s]=np.fromstring(ent.get('origin','0 0 0'),sep=' ')
            self.typ[s]=ent.get('classname','?')
            self.model[s]=i
        self.lo=np.empty((n,3));self.hi=np.empty((n,3))
        for i,f in enumerate(v.faces):
            p=v.poly(i)+self.pivot[i]
            self.xyz.append(p)
            self.lo[i]=p.min(0); self.hi[i]=p.max(0)
        self.c=(self.lo+self.hi)*.5
        self.side=np.where(self.c[:,0]<0,-1.,1.)
        self.flip=np.stack((self.side,self.side,np.ones(n)),axis=1)
        self.ct=self.c*self.flip
        self.nrm=v.norm*self.flip
        a=self.lo*self.flip;b=self.hi*self.flip
        self.low=np.minimum(a,b);self.high=np.maximum(a,b)
        X,Y,Z=self.ct.T
        self.zone=(X>=2687.8)&(X<=4238.1)&(Y>=255.8)&(Y<=2304.2)&(Z>192)&(Z<1400)
        # Two recessed display panes at the side of last sit 4 / 8 units behind
        # the wall. The sealed equipment alcove behind them stays untouched.
        self.zone |= (X>=2772)&(X<=3116)&(Y>=248)&(Y<=252)&(abs(Z-664)<.12)&(np.char.find(v.mats,'glasswindow')>=0)
        # Include only the jambs of the recessed glass and the shallow returns
        # of the low gallery exit. The equipment room and lobby keep their art.
        self.zone |= ((X>=2768)&(X<=3120)&(Y==248)&(Z>=628)&(Z<=700)
                      &(np.char.find(v.mats,'computerwall')>=0))
        self.zone |= ((X>=2668)&(X<2688)&(Y>=320)&(Y<=512)&(Z>=576)&(Z<=720)
                      &(np.char.endswith(v.mats,'metaltrim01')))
        self.world=self.zone & (self.model==0)
        self.ids=np.flatnonzero(self.zone)
        self.skins=np.array([m.split('/')[-1] for m in v.mats])
    def rows(self,I):
        for i in I:
            if isinstance(i,np.bool_): raise ValueError('Pass explicit ids')
            f=self.v.faces[i]
            print(i,self.skins[i],*self.low[i].round().astype(int),'to',*self.high[i].round().astype(int),'/',*self.nrm[i].round(1),'s',*f['lsize'])
    def probes(self,uv,eye=(2920,847.3,641),ang=(.864,36.016),width=1672):
        pitch,yaw=np.radians(ang)
        c,s=math.cos(yaw),math.sin(yaw)
        r=np.array([s,-c,0]);f=np.array([c*math.cos(pitch),s*math.cos(pitch),-math.sin(pitch)]);up=np.cross(r,f)
        eye=np.array(eye)
        uv=np.array(uv);d=(uv/width-[.5,.28125])*(8/3)
        rays=f[None,:]+d[:,0:1]*r-d[:,1:]*up
        results=[[] for _ in uv]
        for i in np.flatnonzero((self.side>0)&(self.c[:,0]>2300)):
            if str(self.v.mats[i]).startswith(('tools/','toolspro/')):continue
            ps=self.xyz[i]
            cross=self.v.norm[i]
            dist=(ps[0]-eye).dot(cross)
            if dist>-.01:continue
            dots=rays@cross
            t=dist/np.minimum(dots,-1e-8)
            hit=eye+t[:,None]*rays
            ids=np.flatnonzero(((hit>=self.lo[i]-.05)&(hit<=self.hi[i]+.05)).all(axis=1))
            for j in ids:
                turn=np.cross(np.roll(ps,-1,axis=0)-ps,hit[j]-ps)@cross
                if np.any(turn>0.01) and np.any(turn<-.01): continue
                results[j].append((round(t[j]),int(i),hit[j].round().astype(int).tolist()))
        for pt,res in zip(uv,results):
            print(*pt,':',*[f'{i} {self.skins[i]} {h}' for _,i,h in sorted(res)[:2]])
if __name__=='__main__':
    v=VMap();s=Atlas(v)
    s.probes([(60,245),(210,360),(313,690),(290,833),(360,823),(508,437),(510,144),(740,596),(1070,590),(1091,461),(1330,456),(1390,311),(1610,430),(880,177),(1285,127),(543,210),(444,497),(1005,693),(1444,637),(433,351),(690,405),(790,874),(1004,900),(230,32),(1536,141)])
