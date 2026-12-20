"""Glazing openings on the outdoor court of cp_process_f12 revision 106."""
import json
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent.resolve()
sys.path.insert(0,str(HERE.parent))
from room import Atlas,VMap

# center of original opening, yaw, width, height, recess, panes
# Studio geometry faces -Y, local X is measured along each window.
WINDOWS = (
    ('mw_wing', (1216., 640.,992.), 270, 768,160,166,11),
    ('mw_wing_far',(1216.,-640.,992.), 270, 768,160,166,11),
    ('mw_terrace',(-64.,1024.,944.),0,384,128,140,7),
    ('mw_skylight',(1216.,1024.,1184.),0,256,64,110,6),
    ('mw_return',(464.,-1616.,944.),90,768,128,140,13),
    ('mw_house',(32.,384.,552.),90,184,56,132,4),
    ('mw_wrap',(-360.,1128.,944.),315,208*np.sqrt(2),128,140,5),
    ('mw_oriel_a',(164.,988.,944.),315,72*np.sqrt(2),128,140,2),
    ('mw_oriel_b',(248.,952.,944.),0,96,128,140,2),
    ('mw_oriel_c',(332.,988.,944.),45,72*np.sqrt(2),128,140,2),
)

def miter(points,label,w):
    """Keep adjacent bay frames joined at every depth on 45 degree corners."""
    p=np.asarray(points).copy().astype(float)
    a,b={'mw_terrace':(1,1),'mw_wrap':(1,-1),'mw_return':(0,-1),
         'mw_oriel_a':(-1,-1),'mw_oriel_b':(1,-1),'mw_oriel_c':(1,0)}.get(label,(0,0))
    u=p[...,0]/w
    slope=(a+(b-a)*u)*(np.sqrt(2)-1.)
    if label.startswith('mw_oriel'):
        # A single open room across the three angled lights. Normal-offset
        # miters alone cross each other behind the central 96u section.
        _,center,yaw,_,_,depth,_=next(spec for spec in WINDOWS if spec[0]==label)
        left,right={'mw_oriel_a':(128.+depth*(np.sqrt(2)-1),233.),
                    'mw_oriel_b':(233.,300.),'mw_oriel_c':(300.,362.)}[label]
        rear=np.stack((left+(right-left)*u-center[0],np.full_like(u,1024+depth-center[1]),
                       np.zeros_like(u)),axis=-1)@rotation(yaw)
        t=np.maximum(0,(p[...,1]-3.)/(depth-3.))
        p[...,0]+=np.minimum(3.,p[...,1])*slope
        p[...,0]+=(rear[...,0]+w*.5-p[...,0])*t
        p[...,1]+=(rear[...,1]-depth)*t
    else:
        p[...,0]+=p[...,1]*slope
    return p

def rotation(yaw):
    a=np.deg2rad(yaw)
    c,s=round(np.cos(a),12),round(np.sin(a),12)
    return np.array([[c,-s,0],[s,c,0],[0,0,1]])

def verify_joints():
    chain=('mw_return','mw_wrap','mw_terrace','mw_oriel_a','mw_oriel_b','mw_oriel_c')
    specs={spec[0]:spec for spec in WINDOWS}
    def edge(name,right):
        _,p,yaw,w,h,depth,n=specs[name]
        verts=np.array([[w*int(right),d,0.] for d in (-2.,0.,3.,5.,23.,30.,70.,140.)])
        points=(miter(verts,name,w)-[w*.5,0,0])@rotation(yaw).T+p
        # Return glazing is specified on the opposite side of the court.
        return points*([-1,-1,1] if name=='mw_return' else [1,1,1])
    for a,b in zip(chain,chain[1:]):
        assert np.max(abs(edge(a,True)-edge(b,False)))<.0005,(a,b)

def casters():
    """Seal the opaque back and the four reveals for the court's light bake."""
    out=[]
    for label,center,yaw,w,h,depth,_ in WINDOWS:
        if label=='mw_wing':
            # The stock corridor under this wing extends to x1280,z960. A
            # raised rear plinth keeps its floor, walls and ceiling untouched.
            loop=[(0.,0.),(58.,0.),(58.,53.),(depth,53.),(depth,h),(0.,h)]
            a=np.array([[[x,d,z-h/2] for d,z in loop] for x in (-w/2,w/2)])
            for idx in range(5):
                q=a[:,idx:idx+2].reshape(4,3)
                tris=(q[[[0,1,3],[3,2,0]]]@rotation(yaw).T)+center
                out.extend((tris,tris*[-1,-1,1]))
            for q in a:
                tris=q[[[0,1,2],[0,2,5],[2,3,4],[2,4,5]]]@rotation(yaw).T+center
                out.extend((tris,tris*[-1,-1,1]))
            continue
        # Matching edge vertices let a grazing ray cross consecutive reveals.
        xy=np.array([(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)])
        rings=np.vstack([np.column_stack([xy[:,0],np.full(4,d),xy[:,1]])
                         for d in (0.,depth-.65)])
        corners=(miter(rings+[w/2,0,0],label,w)-[w/2,0,0])@rotation(yaw).T+center
        quads=[[4,5,6,7]]
        for i in range(4):
            j=(i+1)%4
            quads.append([i,j,j+4,i+4])
        for quad in quads:
            tris=corners[quad][[[0,1,2],[0,2,3]]]
            out.extend((tris,tris*[-1,-1,1]))
    return np.concatenate(out).astype('f')

def hidden_faces(v):
    verify_joints()
    atlas=Atlas(v)
    selection=[]
    for label,center,yaw,w,h,depth,n in WINDOWS:
        for side in [1,-1]:
            rot=rotation(yaw+(180 if side<0 else 0))
            c=np.array(center)*[side,side,1]
            cent=(atlas.c-c)@rot
            mask=((np.abs(cent[:,0])<=w/2+.01)&(abs(cent[:,1]-2.)<2.1)&(np.abs(cent[:,2])<=h/2+.2))
            ids=[]
            for i in np.flatnonzero(mask):
                p=(atlas.xyz[i]-c)@rot
                if (p>=[-w/2-.01,-.01,-h/2-.2]).all() and (p<=[w/2+.01,4.01,h/2+.2]).all():
                    ids.append(int(i))
            assert len(ids)>0, label
            for i in ids:
                skin=atlas.skins[i]
                assert skin.startswith(('glasswindow00','glasschrome001','ibeam001b','concretewall014a')),(i,skin)
            # Ensure every point is backed. Test that the total projected area
            # on the old glazing plane equals the model's outer dimensions.
            area=0.
            for i in ids:
                p=(atlas.xyz[i]-c)@rot
                if np.allclose(p[:,1],2 if label=='mw_house' else 0,atol=.01):
                    area+=abs(p[:,0]@np.roll(p[:,2],1)-p[:,2]@np.roll(p[:,0],1))*.5
            # Face 8681 carries a 0.14u skew across the top. The 0.32u
            # overlap of our aluminum frame encloses this whole irregularity.
            assert abs(area-w*h)<(8. if 8681 in ids else 1.),(label,area,w*h)
            selection.extend(ids)
            print(label,side,len(ids), 'faces, area',area)
    assert len(set(selection))==len(selection)
    return sorted(selection)

if __name__=='__main__':
    result=hidden_faces(VMap())
    (HERE/'hidden.json').write_text(json.dumps(result)+'\n')
    np.save(HERE/'casters.npy',casters(),allow_pickle=False)
