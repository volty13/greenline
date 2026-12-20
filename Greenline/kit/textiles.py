from pathlib import Path
import struct as st
from PIL import Image
import numpy as np
from scipy import ndimage as ndi
from source_map import ROOT
MATROOT=Path.cwd()/'tf/materials'
MODEL='models/greenline/'
def write_vmt(name,shader,keys):
    file=MATROOT/(name+'.vmt');file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text('"'+shader+'"\n{\n'+''.join('\t"'+str(k)+'" "'+str(v)+'"\n' for k,v in keys.items())+'}\n',encoding='ascii')
def vtf(name,data,clamp=False,mip=True):
    path=MATROOT/(name+'.vtf');path.parent.mkdir(exist_ok=True,parents=True)
    if not isinstance(data,Image.Image): data=Image.fromarray(np.uint8(np.clip(data,0,255)))
    w,h=data.size
    assert (w&(w-1))==0 and (h&(h-1))==0
    alpha=data.mode=='RGBA'
    flags=(12 if clamp else 0)|(8192 if alpha else 0)|(0 if mip else 0x300)
    # VTF 7.2 without low-res thumbnail, uncompressed colour.
    levels=[data.tobytes()]
    while mip and max(data.size)>1:
        data=data.resize(tuple(max(1,a//2) for a in data.size),Image.Resampling.BOX)
        levels.append(data.tobytes())
    header=bytearray(80)
    st.pack_into('<4sIIIHHIHH',header,0,b'VTF\0',7,2,80,w,h,flags,1,0)
    st.pack_into('<3f',header,32,0.28,0.28,0.28)
    st.pack_into('<fIBIBBH',header,48,1.,0 if alpha else 2,len(levels),13,0,0,1)
    path.write_bytes(bytes(header)+b''.join(levels[::-1]))
    return path
def sat(x):return np.clip(x,0.,1.)
def sm(a,b,x):
    t=sat((x-a)/(b-a))
    return t*t*(3-2*t)
def gauss(x):return np.exp(-x*x)
def mix(a,b,x):
    return np.asarray(a,np.float32)+(np.asarray(b,np.float32)-np.asarray(a,np.float32))*np.asarray(x,np.float32)[...,None]
def color(x,values):
    return np.stack([np.interp(x,[k for k,_ in values],[v[i] for k,v in values]) for i in range(3)],axis=-1).astype('f')
def uv(w,h):
    return np.meshgrid((np.arange(w,dtype='f')+.5)/w,(np.arange(h,dtype='f')+.5)/h)
def noise(x,y,n,m=None,seed=0):
    m=m or n
    arr=np.random.default_rng(seed).random((m,n),dtype='f')
    a=np.stack([y*m,x*n])
    return ndi.map_coordinates(arr,a,order=1,mode='grid-wrap')
def fbm(x,y,n=4,m=None,layers=5,p=.54,seed=130):
    m=m or n
    r=0.
    for i in range(layers):
        r=r+(noise(x,y,n<<i,m<<i,seed+i)*2-1)*p**i
    return r
def write_model_texture(name,a,alpha=False,plus=None,clamp=False):
    key=MODEL+name
    vtf(key,a,clamp)
    params={'$basetexture':key,'$model':'1','$nocull':1}
    if alpha:params.update({'$alphatest':1,'$alphatestreference':0.43})
    params.update(plus or {})
    write_vmt(key,'UnlitGeneric',params)
