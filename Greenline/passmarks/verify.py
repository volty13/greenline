"""Verify the paired overlays against both local BSPs without launching TF2.

The optional --preview plate shows the real UV projection on the receiver
walls without materials, shadows, props or scene lighting.
"""
import argparse
from pathlib import Path
import struct
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from passmarks import wayfind as way
from middle import Exterior
from room import Atlas,VMap
from validation.assets import check_vtf

# Standing views at choke from second, upper IT, and the lower lobby.
EYES={'pw_choke':(828,1600,612),'pw_divider':(1536,1516,772),'pw_lobby':(2306,972,644)}
SHAPE=np.array([[-1,-1],[1,-1],[1,1],[-1,1]])


def check_view(s,eye,points,receiver):
    """Intersect the approach rays against the actual brush triangles."""
    lo=np.minimum(eye,points.min(0))
    hi=np.maximum(eye,points.max(0))
    keep=((s.lo<=hi+.01).all(1)&(s.hi>=lo-.01).all(1)
          &np.isin(s.typ,['world','func_brush','func_illusionary','func_door'])
          &~np.char.startswith(s.skins,'tools'))
    faces=[]
    tris=[]
    for i in np.flatnonzero(keep):
        p=s.xyz[i]
        for j in range(1,len(p)-1):
            tris.append(p[[0,j,j+1]])
            faces.append(i)
    a,b,c=np.array(tris).transpose((1,0,2))
    rays=(points-eye)[:,None,:]
    d1,d2=b-a,c-a
    cross=np.cross(rays,d2)
    det=(d1*cross).sum(2)
    inv=np.divide(1.,det,out=np.zeros_like(det),where=abs(det)>1.e-7)
    e=eye-a
    f=np.cross(e,d1)
    u=(e*cross).sum(2)*inv
    v=(rays*f).sum(2)*inv
    t=(d2*f).sum(1)*inv
    valid=(t>.0005)&(u>=-.00001)&(v>=-.00001)&(u+v<=1.00001)
    t[~valid]=np.inf
    assert np.allclose(t.min(1),1.) and (np.array(faces)[t.argmin(1)]==receiver).all(),receiver


def preview(sheet,route,index,eye,border,corners,rgba):
    from PIL import Image,ImageDraw
    view=Image.new('RGB',(480,220),(136,150,151))
    center=corners.mean(0)
    look=center-eye
    look=look/np.linalg.norm(look)
    right=np.cross(look,[0,0,1.])
    right=right/np.linalg.norm(right)
    cam=np.stack([right,np.cross(look,right),look])
    def project(p):
        view=(p-eye)@cam.T
        return view[:,:2]*(530./view[:,2:])+[240,110]
    dr=ImageDraw.Draw(view)
    dr.polygon([tuple(p) for p in project(border)],(222,224,220),outline=(95,116,112))
    # Fit the inverse homography from the screen quadrilateral to U,V.
    eq=[]
    uv=((SHAPE+1)*.5)*way.SIZE
    for (x,y),(u,v) in zip(project(corners),uv):
        eq.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
    coeff=np.linalg.solve(eq,uv.ravel())
    front=Image.frombytes('RGBA',way.SIZE,rgba)
    mark=front.transform(view.size,Image.Transform.PERSPECTIVE,coeff,Image.Resampling.BICUBIC)
    view.paste(mark,mask=mark.getchannel('A'))
    dr.text((8,8),route.key+' / '+('RED' if index%2==0 else 'BLU'),(51,62,65))
    sheet.paste(view,(480*(index%2),220*(index//2)))


def verify(base,source,sheet):
    tx=Exterior(base)
    layer=bytearray(base.lumps[45])
    for oid in way.ids():
        # Test after bulk retirement, exactly as in the assembly step.
        off=oid*way.RECORD
        assert struct.unpack_from('<i',layer,off)[0]==oid
        struct.pack_into('<H',layer,off+6,0)
    way.apply(base,layer,tx)
    old=np.frombuffer(base.lumps[45],'u1').reshape(-1,way.RECORD)
    new=np.frombuffer(layer,'u1').reshape(-1,way.RECORD)
    assert set(np.flatnonzero((old!=new).any(1)))==way.ids()
    assert np.array_equal(old[:,8:280],new[:,8:280])
    for index,route in enumerate(way.ROUTES):
        f=way.HERE/'tf/materials/greenline'/f'{route.key}.vtf'
        texture=f.read_bytes()
        assert check_vtf(texture,f.name)[:2]==way.SIZE
        assert f'greenline/{route.key}' in f.with_suffix('.vmt').read_text()
        for j,(oid,_,face) in enumerate((route.red,route.blue)):
            off=oid*way.RECORD
            u,v,n=way.axes(layer,off)
            center=np.array(struct.unpack_from('<3f',layer,off+328))
            eye=np.array(EYES[route.key])*[(-1)**j,(-1)**j,1]
            assert (eye-center)@n>0 and np.allclose(source.v.norm[face],n)
            span=[struct.unpack_from('<2f',layer,off+280+12*k) for k in range(4)]
            assert np.allclose(np.ptp(span,axis=0),route.span)
            corners=center+((SHAPE*.5)*route.span)@np.stack([u,v])
            if route.key=='pw_lobby':
                from passcove.layout import RUNS
                header=next(r for r in RUNS if r.name=='court').legs[0]
                opening=source.lo[face,2]
                gaps=[corners[:,2].min()-opening,header.a[3]-corners[:,2].max()]
                assert np.allclose(gaps,16,atol=.1),('LAST placard clearance',gaps)
            samples=np.vstack([corners,center,(corners+np.roll(corners,1,axis=0))*.5])
            check_view(source,eye,samples,face)
            if sheet is not None:
                preview(sheet,route,index*2+j,eye,source.xyz[face],corners,
                        texture[-4*way.SIZE[0]*way.SIZE[1]:])
    print(base.path.name,'6 placements, 54 sightlines, intact UV bases and target lists')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    sheet=None
    if args.preview:
        from PIL import Image
        sheet=Image.new('RGB',(960,660))
    stock=VMap(ROOT/'build/passages/stock.bsp')
    source=Atlas(stock)
    verify(stock,source,None)
    verify(VMap(ROOT/'build/cp_process_f12.bsp'),source,sheet)
    if sheet is not None:
        output=ROOT/'build/passages/marks'
        output.mkdir(exist_ok=True)
        sheet.save(output/'projection.png')
