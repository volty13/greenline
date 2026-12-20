import sys, math
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.ndimage import map_coordinates
from PIL import Image
sys.path.insert(0,str(Path(__file__).parent.parent/'kit'))
from source_map import VMap
ref=Path(__file__).parent.parent.parent/'outputs/Process concepts'
def rgb(concept=False):
    p=ref/('02-Greenline-Last.png' if concept else 'Original-Last.png')
    return np.array(Image.open(p).convert('RGB')).astype('float32')

def frame(cam):
    p,y=np.radians(cam[3:5]);c,s=np.cos(p),np.sin(p);u,v=np.cos(y),np.sin(y)
    return np.array([[v,-u,0],[s*u,s*v,c],[c*u,c*v,-s]])

def project(cam,xyz,wh=(2560,1440)):
    projected=(np.array(xyz)-cam[:3])@frame(cam).T
    scale=wh[1]*2/3*(cam[5] if len(cam)>5 else 1)
    return projected[...,:2]/projected[...,2:3]*[scale,-scale]+np.array(wh)/2

def invert(cam,uv,axis=2,plane=480,wh=(1672,941)):
    center=np.array(wh)/2
    scale=wh[1]*2/3*(cam[5] if len(cam)>5 else 1)
    xy=((np.array(uv)-center)/[scale,-scale]).reshape(-1,2)
    rays=np.column_stack([xy,np.ones(len(xy))])@frame(cam)
    return np.array(cam[:3])+rays*((plane-cam[axis])/rays[:,axis])[:,None]

def fit(anchors,wh=(2560,1440),cam=(2930,820,640,2.,35.),loss='soft_l1',s=1):
    data=np.array(anchors)
    def residual(camera):return (project(camera,data[:,:3],wh)-data[:,3:]).ravel()
    result=least_squares(residual,cam,loss=loss,f_scale=s,x_scale='jac',xtol=1e-12)
    err=residual(result.x).reshape(-1,2)
    print('fit',result.x.round(5),'RMSE',np.sqrt(np.mean(err**2)))
    print(np.column_stack([data,err]).round(2))
    return result.x
original=[
    [3200,1388,480,801,990],[3200,1172,480,1055,1074],
    [3392,1388,576,1060,794],[3392,1172,576,1304,813],
    [3392,1172,480,1304,974],[3444,1120,576,1423,812],[3444,1120,480,1423,969],
    [3008,1152,480,539,1316],[3040,1200,480,609,1208],[3296,992,480,1534,1102],
    [3488,992,480,1660,988],[3584,896,480,1872,979],[3200,896,480,1748,1307],
    [3840,1460,1216,1320,201],[3604,1696,1216,1018,176],[3840,1108,1216,1637,84],
    [3916,1032,928,1740,403],[3856,1092,800,1656,535],[3672,1034,486,1668,912],
    [2944,1048,576,250,1155]
]
concept_pixels=[
    (522,651),(695,708),(697,521),(852,534),(852,647),(928,534),(928,646),
    (341,829),(396,793),(1002,728),(1088,651),(1221,647),(1132,856),
    (867,134),(665,121),(1068,63),(1138,262),(1084,353),(1089,598),(184,787)
]
concept=[[a,b,c,u,v] for (a,b,c,*_), (u,v) in zip(original,concept_pixels)]

def edge_pairs():
    def path(*points):
        return list(zip(points,points[1:]))
    return (
      path((3008,1152,790),(3008,1152,480),(2944,1088,480))+
      path((2944,1048,725),(2944,1048,576))+
      path((3200,1388,480),(3392,1388,576))+
      path((3200,1172,480),(3392,1172,576),(3392,1172,480),(3444,1120,480),(3444,1120,576))+
      path((3040,1200,480),(3200,1200,480),(3200,1360,480),(3040,1360,480))+
      path((3200,744,480),(3200,896,480),(3296,992,480),(3488,992,480),(3584,896,480),(3584,744,480))+
      path((3444,1120,576),(3444,1024,480),(3680,1024,480))+
      path((3672,1114,566),(3672,1034,486))+
      path((3252,1696,1216),(3604,1696,1216),(3840,1460,1216),(3840,1100,1216))+
      path((3252,1676,1248),(3596,1676,1248),(3820,1452,1248),(3820,1108,1248))+
      path((3496,1472,1344),(3566,1640,1264),(3574,1640,1264),(3784,1430,1264))+
      path((3856,1092,800),(3916,1032,800),(3916,1032,928),(3856,1092,928),(3856,1092,800))+
      path((3840,1440,624),(3840,1120,624),(3840,1120,704),(3840,1440,704),(3840,1440,624))+
      path((3840,1108,1216),(3840,1108,576)))

def edges_fit(arr,cam,max_offsets=(6,4,3,2,1.5,1.5,1.5),verbose=False):
    wh=arr.shape[1::-1]
    lines=np.array(edge_pairs(),float)
    frac=np.linspace(.04,.96,100)[None,:,None]
    points=lines[:,0:1]*(1-frac)+lines[:,1:]*frac
    gray=arr.mean(axis=2)
    for r in max_offsets:
        screen=project(cam,lines,wh)
        normals=np.diff(screen,axis=1)[:,0,::-1]*[1,-1]
        norms=np.linalg.norm(normals,axis=1)
        normals/=norms[:,None]
        uv=project(cam,points,wh)
        delta=np.arange(-r,r+.01,.25)
        sample=uv[:,:,None]+normals[:,None,None,:]*(delta[None,None,:,None])
        vals=map_coordinates(gray, (sample-.5).transpose(3,0,1,2)[::-1],order=1,mode='nearest')
        score=np.abs(vals[:,:,4:]-vals[:,:,:-4])
        sel=np.argmax(score,axis=2)
        top=np.take_along_axis(score,sel[:,:,None],axis=-1)[:,:,0]
        ok=(top>16)&(uv[...,0]>10)&(uv[...,1]>10)&(uv[...,0]<wh[0]-10)&(uv[...,1]<wh[1]-10)
        weight=(np.clip(top,0,40)/40)**.5*(np.clip(norms[:,None],20,300)/100)**.25
        edge_offset=delta[sel+2]
        def loss(cam):
            errors=np.sum((project(cam,points,wh)-uv)*normals[:,None],axis=2)-edge_offset
            return (errors*weight)[ok]
        result=least_squares(loss,cam,loss='soft_l1',f_scale=r*.2,x_scale='jac')
        cam=result.x
        if verbose:print(r,cam.round(5),round(np.sqrt(np.mean(loss(cam)**2)),3),ok.sum())
    return cam
if __name__=='__main__':
    np.set_printoptions(suppress=True,linewidth=150)
    cam=fit(original)
    cam=edges_fit(rgb(),cam,verbose=True)
    edges_fit(rgb(),[*cam,1],verbose=True)
    target=fit(concept,wh=(1672,941),cam=cam,s=3)
    print('concept camera from matching edges',edges_fit(rgb(True),target,max_offsets=[8,6,6,5]))
