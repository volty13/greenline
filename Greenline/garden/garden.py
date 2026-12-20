"""Build the bamboo lightwell. Run from Greenline/garden with the kit interpreter."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
import json
import struct
from math import sqrt
import numpy as np
from mesh import Mesh, BASE, compile_one
from pigments import frame_textures

ORIGIN = np.array([3830.,1280.,688.])
WIDTH = 344.
RETURN = 92*sqrt(2.)
BEVEL = sqrt(2.)-1.
PANES = np.linspace(0,WIDTH,6)
GLAZE = 11.6
LIP = 13.25
V = lambda *a: np.array(a,float)


def xyz(u,z,d):
    """Fold an elevation around both piers, mitering tangent points for each depth."""
    u,z,d=np.broadcast_arrays(np.asarray(u),np.asarray(z),np.asarray(d))
    x=3840.-d
    y=1280.-(u-WIDTH*.5)*(1.+2.*d*BEVEL/WIDTH)
    dx=np.maximum(-u,u-WIDTH)
    t=dx-BEVEL*d*(1.-dx/RETURN)
    x=np.where(dx>0,3840.+(t-d)/sqrt(2.),x)
    y=np.where(dx>0,1280.+np.sign(172.-u)*(172.+(t+d)/sqrt(2.)),y)
    return np.stack((x,y,z),axis=-1)-ORIGIN


def chart(mesh, mat, u0, u1, z0, z1, d, s0=0., s1=1., t0=1., t1=0.):
    u,z=np.meshgrid((u0,u1),(z0,z1))
    s,t=np.meshgrid((s0,s1),(t0,t1))
    mesh.grid(mat, xyz(u,z,d), np.stack((s,t),axis=-1))


def fittings(m,gl):
    """Extruded graphite mullions, rubber seals, polished edge caps and glazing."""
    def rail(a,b,h,w,vert=False,start=9.9,cap=LIP,ends=()):
        # UV x travels from the hidden seal around to the outside of the frame.
        # Chamfered horizontal sills have a slightly broader band of reflected sky.
        corners=[(-1,start),(-1,cap-.66),(-.78,cap-.09),(-.68,cap),
                 (.68,cap),(.80,cap-.09),(1.,cap-.66),(1.,start)]
        samples=[0.,.144,.242,.300,.700,.758,.856,1.]
        seg=np.array([a,b])[:,None]
        wds=h+np.array([k[0] for k in corners])[None,:]*w*.5
        ds=np.array([k[1] for k in corners])[None,:]
        p=xyz(wds,seg,ds) if vert else xyz(seg,wds,ds)
        s,t=np.meshgrid(samples,([1.,0.] if vert else [.999,.001]))
        mat='gd_batten' if vert else 'gd_sill'
        m.grid(mat,p,np.stack((s,t),axis=-1),reverse=not vert)
        for i in ends:
            # Cover end grain exposed on the chamfered returns.
            cover=np.stack((p[i,:4],p[i,4:][::-1]))
            es,et=np.meshgrid([.02,.16,.28,.53],[.31,.545])
            m.grid(mat,cover,np.stack((es,et),axis=-1))

    def lintel(a,b,h,w,start=.08,cap=LIP,ends=()):
        rail(a,b,h,w,start=start,cap=cap,ends=ends)

    # Central panes and the continuous wrap at the foot of the installation.
    for a,b in [(0,WIDTH),(-RETURN+.8,0),(WIDTH,WIDTH+RETURN-.8)]:
        ends=(0,) if a<0 else ((1,) if b>WIDTH else ())
        lintel(a,b,624.8,5.6,ends=ends)
        lintel(a,b,702.65,5.8,ends=ends)
    lintel(0,WIDTH,974.1,6.1)
    lintel(-2.95,0.,974.1,6.1,ends=(0,))
    lintel(WIDTH,WIDTH+2.95,974.1,6.1,ends=(1,))
    for i,u in enumerate(PANES):
        # The corner is split down the arris so it stays flush on the chamfer.
        if i not in (0,5):
            rail(627.15,700.,u,4.35,True)
            rail(705.4,971.3,u,4.35,True)
        else:
            rail(627.15,700.,u,5.,True,start=.02)
            rail(705.3,971.2,u,6.,True,start=.02)
    for side in (-1,1):
        turn=lambda a: a+WIDTH if side==1 else -a
        for k in (19.15,69.,110.95,RETURN-2.95):
            rail(627.2,700.,turn(k),4.4 if k==69. else 4.9,True,
                 start=9.95 if k==69. else .03)
        a,b=sorted((turn(21.3),turn(108.8)))
        lintel(a,b,801.45,5.4,ends=(0,1))
        lintel(a,b,926.55,5.4,ends=(0,1))
        for k in (a+2.55,b-2.55):
            rail(804,924,k,4.85,True,start=.05)
        # The opaque backlight is at d=.42. Both open edges of the exterior
        # mullion must end on the garden side of that panel to keep its
        # graphite profile from showing as dotted lines in the upper room.
        rail(804,924,(a+b)*.5,4.85,True,start=1.65)
        # Interior view into the original control booth remains open below.
        for start,end in ((.05,19.1),(110.9,RETURN-1.)):
            u0,u1=sorted((turn(start),turn(end)))
            chart(m,'gd_lining',u0,u1,627.25,699.95,.35,0.,.75)
        chart(gl,'gd_mirror',a,b,802.45,925.55,GLAZE,0.,.33,.79,.21)
        # Narrow contact shade along the porcelain returns and lower plinth.
        chart(gl,'gd_falloff',a,b,792.6,798.82,.18)
        chart(gl,'gd_falloff',a,b,929.15,931.3,.18,0.,1.,0.,1.)
        for edge,outer in ((a,a-2.8),(b,b+4.4)):
            u,z=np.meshgrid([edge,outer],[798.8,929.25])
            s,t=np.meshgrid([0.,1.],[0.,1.],indexing='ij')
            gl.grid('gd_falloff',xyz(u,z,.18),np.stack((s,t),axis=-1))
        u,z=np.meshgrid([turn(2.94),turn(7.85)],[705.53,977.13])
        s,t=np.meshgrid([0.,1.],[0.,1.],indexing='ij')
        gl.grid('gd_falloff',xyz(u,z,.18),np.stack((s,t),axis=-1))
        c,d=sorted((turn(0),turn(RETURN-1.)))
        chart(gl,'gd_veil',c,d,625.4,701.5,GLAZE,.2,.6)
    for a,b in ((0,16.4),(327.6,344.)):
        chart(m,'gd_lining',a,b,627.35,699.95,.35)
    chart(gl,'gd_mirror',0,WIDTH,704.,973.,GLAZE)
    chart(gl,'gd_veil',0,WIDTH,625.4,701.5,GLAZE)
    for a,b in [(0.,WIDTH),(-RETURN+.8,0.),(WIDTH,WIDTH+RETURN-.8)]:
        chart(gl,'gd_falloff',a,b,614.26,622.1,.175)
    chart(gl,'gd_falloff',0.,WIDTH,977.13,980.1,.175,0.,1.,0.,1.)


def run():
    frame=Mesh('gd_fitting')
    glass=Mesh('gd_glazing')
    fittings(frame,glass)
    frame_textures()
    meshes=[frame,glass]
    if '--frame-only' not in sys.argv:
        from grove import forest
        meshes.extend(forest())
    entries=[]
    for m in meshes:
        meta=m.finish()
        lo=np.minimum(meta['lo'],0.)
        hi=np.maximum(meta['hi'],0.)
        print(m.name, len(m.tri),'tris',np.round(lo,2),np.round(hi,2),flush=True)
        compile_one(m.name)
        mdl=(BASE/'models/greenline'/(m.name+'.mdl')).read_bytes()
        bounds=np.array(struct.unpack_from('<6f',mdl,104)).reshape(2,3)
        print('  mdl bounds',bounds.round(2).ravel(),flush=True)
        # StudioMDL rotates raw SMD axes +90 degrees around Z.
        rot=np.array([[-hi[1],lo[0],lo[2]],[-lo[1],hi[0],hi[2]]])
        assert np.allclose(rot,bounds,atol=.025),(rot,bounds)
        entries.append([m.name,ORIGIN.astype(int).tolist(),[0,-90,0],
                        np.floor(lo-.1).astype(int).tolist(),np.ceil(hi+.1).astype(int).tolist()])
    if '--frame-only' not in sys.argv:
        Path('props.json').write_text(json.dumps(entries,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    run()

