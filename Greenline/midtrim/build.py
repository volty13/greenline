"""Standing-seam roofs, gallery outriggers and a continuous satin lime stripe."""
import os,sys,json,shutil
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
HERE=Path(__file__).resolve().parent
os.chdir(HERE)
sys.path[:0]=[str(HERE.parent),str(HERE.parent/'kit')]
from mesh import Mesh,BASE,compile_one,U,unit
from textiles import vtf,write_vmt,write_model_texture,gauss,sm,mix,uv,fbm
from mid import daylight, detail
from mid.daylight import SUN

def materials():
    # Preserve the exact porcelain grain and joint positions at either edge.
    src=(HERE.parent/'shell/tf/materials/greenline/gl_wall.vtf').read_bytes()
    wall=np.frombuffer(src,'u1')[-3*1024*1024:].reshape(1024,1024,3)
    a=np.concatenate((wall,wall),axis=0).copy()
    top=(1216-864)*4
    # One cross-section extruded along the entire facade. No vertical
    # scores or painted-in reflections. Sun and shade come from the scene.
    y=((np.arange(272,dtype='f')+.5)/272.)[:,None]
    z=y*68.
    light=.945+.063*gauss((y-.38)*2.3)-.033*gauss((y-.995)/.082)
    g=light[...,None]*np.array([158.,207.,6.])
    edge=np.minimum(z,68-z)
    g=mix([147,155,130],g,sm(.23,.66,edge))
    g+=gauss((edge-.81)/.33)[...,None]*[10,12,8]
    a[top:top+g.shape[0]]=np.clip(np.rint(g),0,255)
    name='greenline/gm_spandrel'
    vtf(name,a)
    write_vmt(name,'LightmappedGeneric',{'$basetexture':name,'$surfaceprop':'metal',
              '$envmap':'greenline/gl_atrium','$envmaptint':'[.00418 .00418 .00361]'})
    x,y=uv(512,512)
    d=(x*128+16)%32-16
    h=(y*128+64)%128-64
    gloss=gauss((d+1.23)/.33)*44.-gauss((d-.77)/.83)*74.
    gloss+=gauss((d+4.3)/3.2)*8.-gauss((d-6.)/6.)*4.-gauss(h/.29)*31.
    gloss+=gauss((h-.7)/.24)*17.+fbm(x,y,40,4,seed=314)*1.7
    a=np.clip(gloss[...,None]+[184,193,201],0,255)
    name='greenline/gm_canopy'
    vtf(name,a)
    write_vmt(name,'LightmappedGeneric',{'$basetexture':name,'$surfaceprop':'metal',
             '$envmap':'greenline/gl_atrium','$envmaptint':'[.015 .017 .021]'})
    x,y=uv(256,64)
    light=mix([85,100,111],[254,251,242],x)
    write_model_texture('gm_angle',light,clamp=True,plus={'$color2':'[1.13 1.14 1.16]'})
    # Local surface orientation on U, filtered sunlight on V. Keep the
    # shaded parts of a long seam under the same shadow as the metal sheet.
    light*=mix([.54,.63,.77],[1.,1.,1.],y)
    write_model_texture('gm_roofangle',light,clamp=True,plus={'$color2':'[1.13 1.14 1.16]'})

def panel(m,pts,c=.79):
    a=np.array(pts)
    m.grid('gm_angle',a[[0,1,3,2]].reshape(2,2,3),
           np.stack((np.broadcast_to(c,(2,2)),np.full((2,2),.50)),axis=-1))

def block(m,p,end,w,t,tone=0.):
    for axis,other in [(w,t),(t,w)]:
        for sign in (-1,1):
            q=sign*axis
            b=.53+.43*unit(q).dot(SUN)+tone
            panel(m,[p+q+other,p+q-other,end+q-other,end+q+other],np.clip(b,.085,.982))
    for pos,u in ((p,-1),(end,1)):
        panel(m,[pos+w+t,pos+w-t,pos-w-t,pos-w+t],.52+.34*u*unit(end-p).dot(SUN))

def roof(name,start,axis,slope,width,height,spacing,scene):
    m=Mesh(name)
    a=np.array(axis,dtype=float);b=np.array(slope,dtype=float)
    n=unit(np.cross(a,b))
    if n[2]<0:n=-n
    sections=[]
    def rail(p,end,w,t,tone):
        steps=int(np.ceil(np.linalg.norm(end-p)/.55))+1
        path=np.linspace(p,end,steps)
        sections.append((path,w,t,tone))
    for i in np.arange(spacing,width-.1,spacing):
        p=i*a
        rail(p,p+height*b,a*.73,n*.86,tone=.12)
    for i in (0,width):
        p=a*i
        rail(p,p+b*height,a*1.6,n*1.3,tone=.09)
    p=b*height
    rail(p-n*2.7,p+a*width-n*2.7,unit(b)*1.39,n*3.92,tone=.11)
    rail(np.zeros(3),a*width,unit(b)*1.4,n*1.33,tone=.21)
    # Folded metal flashing over the cut ends of the ribs. Follow the
    # actual facets of the two drums and the chamfer above the shutter.
    receiver=0
    if name.startswith('gm_porch'):
        receiver=3516 if start[1]<0 else 4469
        contact=[72*a,72*b]
    elif name.startswith('gm_awning'):
        receiver=8598 if start[0]>0 else 8274
        contact=[(712.-y)*a+(1024.-x)*b for x,y in
                 [(1024.,256.),(973.34,251.),(925.32,237.),(882.71,213.03),(859.,194.07)]]
    else:
        contact=[]
    for p,q in zip(contact,contact[1:]):
        d=unit(q-p)
        rail(p-.17*d+n*.67,q+.17*d+n*.67,unit(np.cross(d,n))*1.65,n*.83,.045)

    xyz=np.concatenate([path for path,*_ in sections])
    xyz+=start+(1.45-xyz@n)[:,None]*n
    detail.edge_samples(receiver,xyz)
    direct=daylight.disk(scene,xyz,np.broadcast_to(n,xyz.shape),40,spread=.0046)
    offset=0
    for path,w,t,tone in sections:
        vis=gaussian_filter1d(direct[offset:offset+len(path)],.78,mode='nearest')
        offset+=len(path)
        # A long run in full sun or shade needs only its two endpoints.
        edge=np.abs(np.diff(vis))>.002
        keep=np.r_[True,edge]|np.r_[edge,True]
        path,vis=path[keep],vis[keep]
        def strip(line,half,brightness,exposure):
            pos=line[:,None,:]+np.array([half,-half])[None,:,:]
            uv=np.empty((len(line),2,2))
            uv[...,0]=np.clip(brightness,.085,.982)
            uv[...,1]=np.asarray(exposure)[:,None]*.98+.01
            m.grid('gm_roofangle',pos,uv)
        for axis,other in ((w,t),(t,w)):
            for sign in (-1,1):
                q=axis*sign
                strip(path+q,other,.53+.43*unit(q).dot(SUN)+tone,vis)
        d=unit(path[-1]-path[0])
        for k,sign in ((0,-1),(-1,1)):
            strip(path[k]+np.array([w,-w]),t,.52+.34*sign*d.dot(SUN),[vis[k]]*2)
    assert offset==len(direct)
    return m,np.array(start)

def sunshade(side,wing,casters):
    """Cantilevered white window shades anchored to the roof edge.

    The outriggers return to the flat roof. Keep the end of the assembly
    clear of the entire 286-unit radius of the curved window jambs.
    """
    m=Mesh('gm_brise_'+('e' if side==1 else 'w')+('n' if wing==1 else 's'))
    start=np.array([side*1024.,side*wing*640.,1093.])
    x=np.array([side*1.,0.,0.])
    y=np.array([0.,side*wing*1.,0.])
    def rail(a,b,u,v,tone=.13):
        block(m,a,b,u,v,tone=tone)
        p,q=start+a,start+b
        # A closed silhouette, including the underside of each beam.
        for w,t in ((u,v),(v,u)):
            for d in (-1,1):
                aa=p+d*w+t;bb=p+d*w-t;cc=q+d*w-t;dd=q+d*w+t
                casters.extend([[aa,bb,cc],[aa,cc,dd]])
    tip=-152*x
    rail(tip-251*y,tip+320*y,8.5*x,6.25*U)
    block(m,tip-251*y+6.6*U,tip+320*y+6.6*U,8.9*x,1.4*U,tone=.26)
    block(m,tip-251*y-5.8*U-8.6*x,tip+320*y-5.8*U-8.6*x,.8*x,1.35*U,tone=.055)
    for r in (-244.,35.,313.):
        rail(tip+6.*x+r*y,196*x+r*y,6.5*y,5.25*U,.16)
        block(m,176*x+r*y,195*x+r*y,10.*y,8.55*U,tone=.04)
        block(m,188*x+r*y,192.*x+r*y,13.*y,10.5*U,tone=.12)
    assert min(abs((p+start)[1]) for p in m.pos)>375.
    return m,start

def main():
    import middle
    from room import Atlas,VMap
    BASE.mkdir(exist_ok=True)
    shutil.copyfile(HERE.parent/'kit/gameinfo.txt',BASE/'gameinfo.txt')
    materials()
    defs=[
        ('hut',[-32,-384,736],[1,0,0],[0,-1,-.5],208,156,32),
        ('porch',[-200,-1024,756.125],[1,0,0],[0,1,-.5],456,72,32),
        ('awning',[1024,-712,800],[0,1,0],[-1,0,-.5],520,165,32)
    ]
    casters=[]
    placed=[]
    survey=Atlas(VMap())
    scene=daylight.geometry(survey,middle.surfaces_for(survey))
    for side in (-1,1):
        rot=np.array([side,side,1])
        models=[roof('gm_'+name+('a' if side>0 else 'b'),rot*p,rot*a,rot*t,w,h,step,scene)
                for name,p,a,t,w,h,step in defs]
        models.extend(sunshade(side,w,casters) for w in (-1,1))
        for mesh,origin in models:
            data=mesh.finish()
            compile_one(mesh.name)
            lo=np.minimum(data['lo'],0)-.5
            hi=np.maximum(data['hi'],0)+.5
            placed.append([mesh.name,origin.tolist(),[0,-90,0],lo.tolist(),hi.tolist()])
            print(mesh.name,data['n'])
    Path('unique.json').write_text(json.dumps(placed,indent=2)+'\n')
    np.save('casters.npy',np.array(casters,'f'))

if __name__=='__main__':main()
