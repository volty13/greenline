"""Compare both texture and lighting at shared edges, including sun charts."""
from pathlib import Path
import argparse
import sys
import struct
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from room import Atlas,VMap
from sun import decode
from stitch import weights
from validation.edges import shared_segments
from passages import finish,inlays
from corridors import CURRENT,REF

class Sample:
    def __init__(self,s,bsp,channel):
        self.v=bsp
        self.s=s
        self.cache={}
        self.vectors=bsp.tinfo[bsp.faces['tx'],:16].astype(float).reshape(-1,4,4)
        self.light=decode(np.frombuffer(bsp.lumps[channel],'u1').reshape(-1,4))
        self.base=316. if channel==53 else 285.

    def texture(self,i):
        name=self.v.mats[i]
        if name not in self.cache:
            data=self.v.zip.read('materials/'+str(name)+'.vtf')
            w,h=struct.unpack_from('<HH',data,16)
            channels={2:3,0:4}[struct.unpack_from('<I',data,52)[0]]
            self.cache[name]=np.frombuffer(data,'u1')[-w*h*channels:].reshape(h,w,channels)
        return self.cache[name]

    def at(self,i,points):
        face=self.v.faces[i]
        t=self.vectors[i]
        uv=(points-self.s.pivot[i])@t[:,:3].T+t[:,3]
        grid=self.texture(i)
        h,w=grid.shape[:2]
        x,y=(uv[:,:2]-.5).T
        a=np.floor(x).astype(int);b=np.floor(y).astype(int)
        u=(x-a)[:,None];v=(y-b)[:,None]
        color=(1-v)*((1-u)*grid[b%h,a%w,:3]+u*grid[b%h,(a+1)%w,:3])
        color+=v*((1-u)*grid[(b+1)%h,a%w,:3]+u*grid[(b+1)%h,(a+1)%w,:3])
        ids,mix=weights(uv[:,2:]-face['lmin'],np.tile(face['lsize'],(len(x),1)).astype(int),
                        np.full(len(x),face['lofs']//4,int))
        radiance=np.einsum('ijk,ij->ik',self.light[ids],mix)
        return np.minimum(255.,color*.866*(radiance/self.base)**(1/2.2))

def inspect(s,keys,bsp,channel):
    sampler=Sample(s,bsp,channel)
    ids=[i for i in keys if not s.model[i] and keys[i] not in ('hidden','telemetry')]
    # Stripe height changes have their own textures. Where two versions
    # meet on a flat wall the actual colours should still agree, including
    # at the short returns above the lobby staircase on either team.
    wall=set(inlays.RIBBONS)|{'wall','band'}
    pairs=[]
    for a,b,p,q in zip(*shared_segments(np.array(ids),s.xyz)):
        length=np.linalg.norm(q-p)
        if length<1. or s.v.norm[a]@s.v.norm[b]<.99999:continue
        if keys[a]!=keys[b] and not (keys[a] in wall and keys[b] in wall):continue
        n=max(8,int(np.ceil(length)))
        xyz=p+((np.arange(n)+.5)/n)[:,None]*(q-p)
        delta=np.max(abs(sampler.at(a,xyz)-sampler.at(b,xyz)),axis=1)
        mid,p95=np.percentile(delta,[50,95])
        pairs.append((float(mid),float(p95),int(a),int(b),int(round(length))))
    return sorted(pairs,reverse=True)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('bsp',type=Path,nargs='?',default=CURRENT)
    args.add_argument('--ldr',action='store_true')
    args.add_argument('--limit',type=int,default=16)
    a=args.parse_args()
    s=Atlas(VMap(REF))
    routes=finish.survey(s)
    keys=finish.select(s,routes)
    report=inspect(s,keys,VMap(a.bsp),8 if a.ldr else 53)
    print('Compared',len(report),'continuous joins. Median over 4/255:',sum(m>4 for m,_,_,_,_ in report))
    for med,peak,i,j,length in report[:a.limit]:
        print(f'{med:5.2f} p95 {peak:5.2f} /255 | {i:5} {j:5} {length:4}u {routes[i]} {keys[i]}')
