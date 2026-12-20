"""Small offline CPU render for comparing the assembled SMDs before map integration."""
from pathlib import Path
import numpy as np
from PIL import Image
import struct
import json
import sys
import math
from collections import defaultdict

def triangles():
    mats=defaultdict(list)
    for name,o,a,lo,hi in json.loads(Path('props.json').read_text()):
        src=Path('stems',name+'.smd').read_text().split('triangles\n')[1].splitlines()
        for i in range(0,len(src)-1,4):
            mats[src[i]].extend(src[i+1:i+4])
    result={}
    for k,data in mats.items():
        d=np.fromstring('\n'.join(data),sep=' ',dtype='f').reshape(-1,3,9)
        d[:,:,:3]=d[:,:,1:4]+np.array([3830.,1280.,688.])
        d[:,:,3]=d[:,:,7]
        d[:,:,4]=1.-d[:,:,8]
        result[k]=d[:,:,:5]
    return result

def texture(k):
    src=Path('tf/materials/models/greenline/'+k+'.vtf').read_bytes()
    w,h=struct.unpack_from('<HH',src,16)
    c=4 if struct.unpack_from('<I',src,52)[0]==0 else 3
    return np.frombuffer(src,dtype='u1')[-w*h*c:].reshape(h,w,c)

def project(p,cam,yaw,elev,f,x0,y0):
    x,y,z=(p[:,:,:3]-np.array(cam,dtype='f')).transpose(2,0,1)
    co=math.cos(math.radians(yaw))
    si=math.sin(math.radians(yaw))
    cp=math.cos(math.radians(elev))
    sp=math.sin(math.radians(elev))
    right=si*x-co*y
    up=cp*z+sp*(x*co+y*si)
    depth=cp*(x*co+y*si)-sp*z
    return np.stack((f*right/depth+x0,y0-f*up/depth,1./depth,p[:,:,3]/depth,p[:,:,4]/depth),axis=-1)

def draw(buf,depth,tex,d):
    """Vectorized scan conversion grouped by triangle bounding-box pixel count."""
    h,w=depth.shape
    xlo=np.maximum(0,np.floor(d[:,:,0].min(axis=1)).astype(int))
    ylo=np.maximum(0,np.floor(d[:,:,1].min(axis=1)).astype(int))
    xhi=np.minimum(w,np.ceil(d[:,:,0].max(axis=1)).astype(int))
    yhi=np.minimum(h,np.ceil(d[:,:,1].max(axis=1)).astype(int))
    area=(xhi-xlo)*(yhi-ylo)
    order=np.argsort(area)
    order=order[(xhi[order]>xlo[order]) & (yhi[order]>ylo[order])]
    counts=np.cumsum(area[order])
    n=0
    while n<len(order):
        nxt=max(n+1,np.searchsorted(counts,counts[n]+330000))
        chosen=order[n:nxt]
        n=nxt
        tri=np.repeat(chosen,area[chosen])
        j=np.arange(len(tri))-np.repeat(np.cumsum(area[chosen])-area[chosen],area[chosen])
        dx=xhi[tri]-xlo[tri]
        xx=xlo[tri]+j%dx
        yy=ylo[tri]+j//dx
        a,b,c=d[:,0],d[:,1],d[:,2]
        q=b-a
        r=c-a
        x=xx+.5-a[tri,0]
        y=yy+.5-a[tri,1]
        det=q[:,0]*r[:,1]-q[:,1]*r[:,0]
        good=abs(det)>1.e-6
        det=np.where(good,det,1.)
        s=(x*r[tri,1]-y*r[tri,0])/det[tri]
        t=(q[tri,0]*y-q[tri,1]*x)/det[tri]
        inside=good[tri] & (s>=0.) & (t>=0.) & (s+t<=1.)
        tri=tri[inside]
        xx=xx[inside]
        yy=yy[inside]
        attrs=a[tri,2:]+s[inside,None]*q[tri,2:]+t[inside,None]*r[tri,2:]
        z=attrs[:,0].astype('f')
        np.maximum.at(depth,(yy,xx),z)
        visible=z==depth[yy,xx]
        xx=xx[visible]
        yy=yy[visible]
        attrs=attrs[visible]
        uv=attrs[:,1:]/attrs[:,0,None]
        th,tw,c=tex.shape
        u=np.minimum(tw-1,np.maximum(0,(uv[:,0]*tw).astype(int)))
        v=np.minimum(th-1,np.maximum(0,(uv[:,1]*th).astype(int)))
        rgb=tex[v,u,:3]
        if c==4:
            alpha=tex[v,u,3:4].astype('f')/255.
            buf[yy,xx]=rgb*alpha+buf[yy,xx]*(1.-alpha)
        else:
            buf[yy,xx]=rgb

def render(models,stem,cam,yaw,elev,mag,x0,y0,w,h,ss=2):
    depth=np.zeros((h*ss,w*ss),'f')
    buf=np.full((h*ss,w*ss,3),0,dtype='u1')
    buf[:]=[234,230,224]
    # Placeholder color for the still-visible control room behind the low glass.
    buf[round(h*ss*.745):round(h*ss*.926)]=[187,214,99]
    for k in sorted(models,key=lambda k:k in ('gd_mirror','gd_veil')):
        p=models[k]
        d=project(p,cam,yaw,elev,mag*ss,x0*ss,y0*ss)
        draw(buf,depth,texture(k),d)
    Image.fromarray(buf).resize((w,h),Image.Resampling.LANCZOS).save('stems/'+stem+'.png')

if __name__=='__main__':
    models=triangles()
    render(models,'atrium',(2919.045,834.573,641),35.997,.882,627*3,45.,818.,1050,900)
    if '--front' in sys.argv:
        render(models,'front',(3300.,1280.,784.),0.,0.,1300,640.,480.,1280,960)

