"""Per-surface decisions, in canonical RED-end world space. Keep all original brushes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.resolve()))
from room import *
def material(s,i):
    v=s.v
    m=str(s.skins[i])
    if m.startswith('tools') or m=='no_entry' or v.faces['disp'][i]!=-1:return
    x,y,z=s.ct[i]; nx,ny,nz=s.nrm[i]
    left=min(y,2560-y)
    x0,y0,z0=s.low[i]; x1,y1,z1=s.high[i]
    if z0>=1263.9 and (x<3000 or x>3840 or y<860 or y>1700):return
    if s.model[i]!=0:
        if s.typ[i]=='func_door':return 'shutter'
        if s.typ[i]=='func_illusionary':
            if m=='blue003':
                return 'hidden' if z>910 or (abs(x-4132)<5 and 725<z<760) else None
            if abs(x-3826)<30 and z<620:return 'white'
        if s.typ[i]=='func_brush':
            # One-unit decorative door leaves overlap solid tiled walls. They
            # have no moving parts. Keep the existing brush and entity indices.
            if s.model[i] in (46,47,50,51,98,99):return 'hidden'
            return 'white' if 'door' in m else 'trim'
        return
    if 3794<=x<=3837 and 1132<=y<=1428 and 752<=z<=768:return 'hidden'
    if m=='metaltruss001': return 'truss'
    if m.startswith('glasswindow'):
        if y<=252 and abs(z-664)<.12:return 'frost'
        if z>1230:return 'glassclear'
        if 3820<=x<3960 and 1010<y<1550: return 'boothglass'
        return 'glassclear'
    if m=='metalgrate013a2':return 'hidden'
    if m=='metalgrate011a':return 'grate' if z>458 else 'shadow'
    if m.startswith('monitor_world'):return 'glass'
    if m.startswith('computerwall') and y==248 and 2768<=x<=3120:return 'white'
    if m=='hazardstrip001a':return 'floor'
    if m=='metaldoor01_192':return 'shutter'
    if m.startswith('tile_ceiling'):return 'ceiling'
    if z<459:
        if 'wall' in m:return 'trim'
        if m=='concretefloor003':return 'shadow'
        return 'white' if m.startswith('ibeam') else 'trim'
    # High-gloss coated entrance post, including the thin return flanges.
    if abs(nz)<.1:
        if (2903<=x<=2945 and 1047<=left<=1089 and z>=576) or (2896<=x<=2945 and abs(left-1088)<1 and z>=576):
            return 'lime'
        if 2944<=x<=3008 and abs((x-left)-1856)<1:
            return 'lime' if z>=576 else 'skirt'
        # The lower vertical face continues 24 units past the edge of the
        # lime casing. Only the tiled return is visible beneath the bevel.
        if 2943<=x<=2945 and 1047<=left<=1089 and z<576:return 'porcelain'
    if m in ('imetal005','imetal006'):
        if nz>.99 and abs(z-768)<.01 and x>=4000:return 'floor'
        if (z<590 and nz>.1) or (.79<nz<.96 and z>=590):return 'ramp'
        if nz<-.5:return 'ceiling'
        return 'trim'
    if m=='metaldoor001':
        if .25<nz<.995:return 'ramp'
        if nz<-.25:return 'ceiling'
        if z>780 and z1-z0>48:return 'wall'
        return 'white'
    if m.startswith('ibeam') or m.startswith('metaltrim') or m=='floorplate01':
        if nz>.99 and abs(z-768)<.01 and x0>=4000 and m.startswith('ibeam'):return 'floor'
        if (3340<=x<=3570 and 607<=left<=643 and z<858 and (x1-x0)>70 and z1-z0>=80): return 'wall'
        if m=='floorplate01' and nz>.98:return 'floor'
        if m.startswith('metaltrim') or (m.endswith('001') and z<1000):return 'trim'
        return 'white'
    if m in ('officedoor002','metalpanel02'):
        return 'white'
    if m.startswith('floor_tile'):
        if abs(nz)>.95:return 'floor'
        return 'wall'
    if nz<-.5:return 'ceiling'
    if nz>.96:return 'floor'
    if nz>.1:return 'ramp'
    if m.startswith('computerwall'):
        if z1>=1280:return 'wall'
        if z<752 and (x>4040 or left<560):return 'band'
        return 'wall'
    # Low galleries get a continuous stripe. The new glazed clerestory sits in front
    # of the unbroken 960..1216 wall. The garden's surround stays unpainted.
    if x>=3820 and 1000<y<1560:return 'wall'
    if x==2688 and 2048<=y<=2104:return 'wall'
    if x==3008 and 1150<y<1410 and nx>.99:return 'wall'
    if z0>=959:return 'wall'
    if (left<=395 or x>=4215 or (x<2700 and left<512)) and z0<680 and z1>595:
        return 'band'
    if m in ('concretewall012c','concretewall004c') and z<=577:return 'porcelain'
    if m.startswith(('concrete','ground')):return 'wall'
    raise ValueError(f'Unclassified face {i} {m}')
def coating_materials(base):
    src=base/'shell/tf/materials'
    desc=json.loads((base/'shell/materials.json').read_text())
    spec={}
    for k,(name,w,h) in desc.items():
        wt,ht=st.unpack_from('<HH',(src/(name+'.vtf')).read_bytes(),16)
        spec[k]=(name,wt,ht,wt/w,ht/h)
    spec['hidden']=('greenline/gl_void',4,4,1,1)
    spec['frost']=('greenline/gl_frost',512,256,4,4)
    spec['skirt']=('greenline/gl_skirt',1024,1024,4,4)
    return spec
def axes(s,i,k,sw,sh):
    nx,ny,nz=s.nrm[i]
    x,y,z=s.ct[i]
    a=np.zeros((2,4),'f')
    if abs(nz)>.5:
        a[0,0]=sw;a[1,1]=sh
    else:
        # Frontal orientation on walls. The same canonical space on both ends
        # keeps mitred corners, ceiling panels and floor joints registered.
        if abs(nx)>.99:a[0,1]=sw
        elif abs(ny)>.99:a[0,0]=sw
        else:
            a[0,:2]=np.array([-ny,nx])*sw
            if a[0,0]<0:a[0]*=-1
        a[1,2]=-sh
    a[:,:3]*=s.flip[i]
    a[:,3]=a[:,:3]@s.pivot[i]
    if k=='band':a[1,3]+=1024*sh
    if k=='frost':
        # Centre the wiring on the original 4-unit mullion at X=2953.
        a[0,3]-=9.*sw
        a[1,3]+=704*sh
        a[1,2]=-256./80.;a[1,3]=704.*(256./80.)
    if k=='truss':
        a[0,3]-=(1280 if abs(nx)>.99 else 2944)*sw
        a[1,3]+=1208*sh
    if k in ('lime','skirt'):
        if abs(nx)>.3 and abs(ny)>.3:
            a[0,3]+=(128.0-((2944+1088)/math.sqrt(2))%128)*sw
        a[1,3]+=560*sh
    if k=='wall' and abs(x-3008)<.2 and 1150<y<1410:
        # Maintain the post's fold joints across the full return.
        upper=644.-.61248*88.+.44365*304.
        lower=644.+.22935*88.-.26622*304.
        a[1,2]=-sh*128./(upper-lower)
        a[1,3]=-lower*a[1,2]
    if k=='shutter':a[1,3]+=704*sh
    return a
def skip_spot(p):
    x,y,z=p
    if x*y<=0:return False
    x,y=abs(x),abs(y)
    if not (2670<=x<=4230 and 242<=y<=2310 and 700<z<1400):return False
    return not ((4000<x<4070 and 1210<y<1370) or (2790<x<2860 and 1250<y<1310))
def light_entities(v):
    count=0
    def update(m):
        nonlocal count
        blk=m[0]
        if '"point_spotlight"' not in blk:return blk
        origin=re.search(r'"origin"\s*"([^"]+)"',blk)
        if not origin or not skip_spot(map(float,origin[1].split())):return blk
        count+=1
        return re.sub(r'("renderamt"\s*)"\d+"',r'\g<1>"0"',re.sub(r'("spawnflags"\s*)"3"',r'\g<1>"2"',blk))
    data=re.sub(r'\{.*?\}',update,v.ent,flags=re.S)
    print('Muted original spotlights',count)
    return data.encode('latin1')
def overlays(s):
    v=s.v
    layer=bytearray(v.lumps[45]);count=0
    for o in range(0,len(layer),352):
        oid,tx,n=st.unpack_from('<ihH',layer,o)
        x,y,z=st.unpack_from('<3f',layer,o+328)
        if x*y>0 and 2672<=abs(x)<=4240 and 238<=abs(y)<=2320 and z>320:
            st.pack_into('<H',layer,o+6,n&0xc000)
            count+=1
    print('Retired local overlays',count)
    return bytes(layer)
if __name__=='__main__':
    s=Atlas(VMap())
    print(Counter(material(s,i) for i in s.ids))
    print('glazing',coating_materials(BASE)['boothglass'])
