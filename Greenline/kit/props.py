from source_map import *
import json
PROP=st.Struct('<6f3HBxiff3ffHHIHH')
def prop_leaves(v,b1,b2):
    b1=np.array(b1);b2=np.array(b2)
    c=(b1+b2)*.5;h=(b2-b1)*.5+2
    q=[0];s=set()
    while q:
        i=q.pop()
        if i<0:
            l=-i-1
            if v.leaves['cluster'][l]>=0 and not v.leaves['contents'][l]&1:s.add(l)
            continue
        node=v.nodes[i];plane=v.planes[node['plane']]
        rel=np.dot(plane[:3],c)-plane[3]
        delta=np.dot(abs(plane[:3]),h)
        if rel>=-delta:q.append(int(node['ch'][0]))
        if rel<=delta:q.append(int(node['ch'][1]))
    return sorted(s)
def newprops(v,items):
    ver,names,sub,count,data=v.parse_props()
    assert ver==10 and len(data)==count*PROP.size
    ndx={k:i for i,k in enumerate(names)}
    sub=sub.tolist();origlen=len(sub)
    blobs=[data];skipped=[];added=[]
    for item in items:
        model,xyz,ang,mins,maxs=item
        mname=f'models/greenline/{model}.mdl'
        key=ndx.setdefault(mname,len(ndx))
        leaves=prop_leaves(v,np.array(mins)+xyz,np.array(maxs)+xyz)
        if not leaves:
            skipped.append(item);continue
        pos=tuple(float(i) for i in xyz)
        # no solid type, no collision, no fade, no precomputed VHV required
        blobs.append(PROP.pack(*pos,*ang,key,len(sub),len(leaves),0,0,0.,0.,*pos,1.,0,0,256+16+64,0,0))
        sub.extend(leaves);added.append(item)
    print('Placed',len(added),'in',len(sub)-origlen,'BSP leaf references. Skipped',len(skipped))
    Path('lost.json').write_text(json.dumps(skipped,indent=2))
    assert len(sub)<65535 and len(ndx)<1024
    b=st.pack('<I',len(ndx))+b''.join(enc(k).ljust(128,b'\0') for k in ndx)+st.pack('<I',len(sub))+np.array(sub,dtype='<u2').tobytes()+st.pack('<I',count+len(added))+b''.join(blobs)
    return [('sprp',ver,b) if n=='sprp' else (n,k,d) for n,k,d in v.gl]
