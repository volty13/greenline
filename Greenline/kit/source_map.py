from pathlib import Path
import struct as st, io, re, zipfile, lzma, math, sys, os, collections
import numpy as np
from collections import Counter
ROOT=Path(__file__).resolve().parent
TF=Path(os.environ.get('PROCESS_TF_HOME',r'T:\SteamLibrary\steamapps\common\Team Fortress 2'))
ORIG=TF/'tf/download/maps/cp_process_f12.bsp'
DEMO=TF/'tf/demos/rec_2026-12-19_00-01-37.dem'
def u32(b,o=0): return st.unpack_from('<I',b,o)[0]
def decomp(b):
    if b[:4]!=b'LZMA':return b
    true,comp,p,dl=st.unpack_from('<IIBI',b,4)
    lz=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,dict_size=dl,lc=p%9,lp=p//9%5,pb=p//45)])
    result=lz.decompress(b[17:17+comp],max_length=true)
    assert len(result)==true
    return result
def enc(s):return s.encode('ascii')
def dec(b):return b.split(b'\0',1)[0].decode('ascii','replace')
def read_demo(path=DEMO,cmds=False):
    data=path.read_bytes()
    assert data[:7]==b'HL2DEMO' and u32(data,8)==3
    p=1072; rec=[]
    while p+5<=len(data):
        t,tick=st.unpack_from('<Bi',data,p);p+=5
        if t==7:break
        if t==3:continue
        if t==1 or t==2:
            if t==2:rec.append((tick,*st.unpack_from('<6f',data,p+4)))
            p+=84
        elif t==5:p+=4
        elif t not in (4,6,8): raise ValueError((p-5,t,tick))
        p+=4+u32(data,p)
    return np.array(rec)
class VMap:
    def __init__(self,path=ORIG):
        self.path=path
        self.raw=b=path.read_bytes()
        assert b[:4]==b'VBSP'
        self.info=[st.unpack_from('<4I',b,8+i*16) for i in range(64)]
        self.lumps=l=[decomp(b[o:o+s]) for o,s,v,z in self.info]
        self.ent=l[0].decode('latin1')
        self.ents=[dict(re.findall(r'"([^"]+)"\s*"([^"]*)"',x)) for x in re.findall(r'\{(.*?)\}',self.ent,re.S)]
        self.strings=[dec(l[43][k:]) for k in np.frombuffer(l[44],'<i')]
        self.names=np.array([self.strings[k].lower() for k in np.frombuffer(l[2],'<i').reshape(-1,8)[:,3]])
        self.tinfo=np.frombuffer(l[6],'<f').reshape(-1,18)
        self.tflags=self.tinfo[:,16].view('<i')
        self.tid=self.tinfo[:,17].view('<i')
        self.planes=np.frombuffer(l[1],'<f').reshape(-1,5)[:,:4]
        self.verts=np.frombuffer(l[3],'<f').reshape(-1,3)
        self.edges=np.frombuffer(l[12],'<H').reshape(-1,2)
        self.surf=np.frombuffer(l[13],'<i')
        self.sidx=self.edges[abs(self.surf),(self.surf<0).astype(int)]
        self.faces=np.frombuffer(l[7] or l[58],np.dtype([('planenum','<H'),('side','B'),('onNode','B'),('first','i'),('n','h'),('tx','h'),('disp','h'),('fog','h'),('style','4u1'),('lofs','i'),('area','f'),('lmin','2i'),('lsize','2i'),('orig','i'),('misc','2i')]))
        self.mats=self.names[self.tid[self.faces['tx']]]
        self.norm=self.planes[self.faces['planenum'],:3].astype(float)
        self.models=np.frombuffer(l[14],np.dtype([('mins','3f'),('maxs','3f'),('origin','3f'),('head','i'),('first','i'),('n','i')]))
        self.nodes=np.frombuffer(l[5],np.dtype([('plane','i'),('ch','2i'),('mins','3h'),('maxs','3h'),('misc','2i')]))
        self.leaves=np.frombuffer(l[10],np.dtype([('contents','i'),('cluster','h'),('area','H'),('mins','3h'),('maxs','3h'),('misc','3i')]))
        self.gl=[]
        for i in range(u32(l[35])):
            tag,flags,v,offset,size=st.unpack_from('<4sHHii',l[35],4+16*i)
            if tag[0]==0:continue
            span=17+u32(b,offset+8) if b[offset:offset+4]==b'LZMA' else size
            chunk=decomp(b[offset:offset+span]) if size else b''
            self.gl.append((tag[::-1].decode(),v,chunk))
        self.zip=zipfile.ZipFile(io.BytesIO(l[40]))
    def poly(self,i):
        f=self.faces[i]
        return self.verts[self.sidx[f['first']:f['first']+f['n']]]
    def parse_props(self):
        v,b=next((v,d) for n,v,d in self.gl if n=='sprp')
        names=[dec(b[4+128*i:4+128*(i+1)]) for i in range(u32(b))]
        o=4+128*len(names)
        sub=np.frombuffer(b,dtype='<u2',offset=o+4,count=u32(b,o))
        o+=4+2*len(sub)
        count=u32(b,o);o+=4
        return v,names,sub,count,b[o:]
    def info_report(self):
        print('bsp',u32(self.raw,4),'rev',u32(self.raw,1032),'lumps',[(i,len(l),self.info[i][2]) for i,l in enumerate(self.lumps) if l])
        print('game',[(t,v,len(b)) for t,v,b in self.gl])
        v,n,s,m,data=self.parse_props()
        print('sprp',v,len(n),len(s),m,len(data)/m)
        print('worldspawn',self.ents[0]);print('model 0',self.models[0]);print('glow',len(self.ents))
        for e in self.ents:
            if e.get('classname') in ('team_control_point','sky_camera','env_fog_controller','light_environment'): print(e.get('classname'),e.get('origin'),e.get('targetname'),e.get('fogcolor'))
        print('face counts',len(self.faces),len(self.names),len(self.leaves))
        print('zip',len(self.zip.namelist()),Counter([Path(f.filename).suffix for f in self.zip.infolist()]))
        print('sky',[n for n in self.zip.namelist() if 'skybox/' in n][:20])
        areas=Counter()
        for mat,ar in zip(self.mats,self.faces['area']): areas[str(mat)]+=float(ar)
        print('mat',[(mat,int(a/1000)) for mat,a in areas.most_common(45)])
if __name__=='__main__':
    vm=VMap()
    vm.info_report()
    demo=read_demo()
    print('demo',len(demo),demo[:2],demo[-1])
    np.save(ROOT/'pov.npy',demo)
