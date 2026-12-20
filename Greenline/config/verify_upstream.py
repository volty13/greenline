from pathlib import Path
import hashlib,struct,binascii,zipfile,json,re
root=Path(__file__).parent.resolve()
up=root/'upstream'
fn=up/'mastercomfig-base.vpk'
data=fn.read_bytes()
assert hashlib.sha256(data).hexdigest()=='cdabc8251864a1ab2ef7f7ffed1b44f52810956e476d62183b8d7e3e960d8650'
sig,v,size=struct.unpack_from('<III',data,0)
assert sig==0x55AA1234 and v in (1,2)
h=12 if v==1 else 28
base=h+size
p=h
def term():
 global p
 q=data.index(b'\x00',p)
 t=data[p:q].decode('utf-8')
 p=q+1
 return t
def check(rel):
 assert not ('\\' in rel or ':' in rel or rel.startswith('/') or any(item in ('..','.') for item in rel.split('/'))),rel
def write(dest,rel,b):
 check(rel);f=dest/rel;f.parent.mkdir(exist_ok=True,parents=True)
 if f.exists():assert f.read_bytes()==b,f
 else:f.write_bytes(b)
allfiles=[]
while (ext:=term()):
 while (folder:=term()):
  while (name:=term()):
   crc,pre,idx,offset,n,end=struct.unpack_from('<IHHIIH',data,p)
   p+=18
   assert end==65535 and idx==32767
   b=data[p:p+pre]+data[base+offset:base+offset+n]
   p+=pre
   assert crc==binascii.crc32(b)
   item=(folder+'/' if folder!=' ' else '')+name+'.'+ext
   allfiles.append(item)
   write(up/'base',item,b)
assert p==base
print(f'Verified {len(allfiles)} mastercomfig VPK entries')
print(*allfiles, sep='\n')
archive=zipfile.ZipFile(up/'lighthud.zip')
assert archive.testzip() is None
tree=json.loads((up/'lighthud-tree.json').read_text(encoding='utf-8'))
# Only the commit and root tree are needed. Do not copy upstream contributor
# profiles or signatures from the GitHub response into the checkout.
rev={'sha':'a4a35acc8afac804f0719850ff2d4114ffb6ff49',
     'commit':{'tree':{'sha':'83ff4bb55e8259ae6c8c4373d327d7b35485bb24'}}}
assert not tree['truncated'] and tree['sha'] in [rev['sha'],rev['commit']['tree']['sha']]
entries={}
for x in tree['tree']:
 p,_,name=x['path'].rpartition('/')
 entries.setdefault(p,[]).append((name,x))
def check_tree(directory,expected):
 parts=[]
 for name,t in sorted(entries[directory],key=lambda it: (it[0]+('/' if it[1]['type']=='tree' else '')).encode()):
  if t['type']=='tree':check_tree(t['path'],t['sha'])
  parts.append((t['mode'].lstrip('0')+' '+name).encode()+b'\0'+bytes.fromhex(t['sha']))
 data=b''.join(parts)
 assert hashlib.sha1(f'tree {len(data)}\0'.encode()+data).hexdigest()==expected
check_tree('',rev['commit']['tree']['sha'])
expected={item['path']:item for item in tree['tree'] if item['type']=='blob'}
assert all(item['mode'] in ['100644','100755'] for item in expected.values())
for item in archive.infolist():
 if item.is_dir():continue
 prefix,rel=item.filename.split('/',1)
 assert prefix=='lighthud-'+rev['sha']
 check(rel)
 entry=expected.pop(rel)
 b=archive.read(item)
 if len(b)!=entry['size'] or hashlib.sha1(f'blob {len(b)}\x00'.encode()+b).hexdigest()!=entry['sha']:
  print('Unexpected file content',rel,len(b),entry['size']);raise ValueError(rel)
 write(up/'light',rel,b)
b=(up/'lighthud.gitattributes').read_bytes()
assert b'.gitattributes export-ignore' in b
assert hashlib.sha1(f'blob {len(b)}\x00'.encode()+b).hexdigest()==expected.pop('.gitattributes')['sha']
assert not expected
print('LightHUD complete. Checked ZIP contents against GitHub commit '+rev['sha'])
b=(up/'mastercomfig-LICENSE.md').read_bytes()
tree=json.loads((up/'mastercomfig-tree.json').read_text(encoding='utf-8'))
assert hashlib.sha1(f'blob {len(b)}\x00'.encode()+b).hexdigest()==next(x['sha'] for x in tree['tree'] if x['path']=='LICENSE.md')
release=json.loads((up/'release.json').read_text(encoding='utf-8'))
assert release['tag_name']=='9.100.1'
assert next(x['digest'] for x in release['assets'] if x['name']==fn.name)=='sha256:'+hashlib.sha256(data).hexdigest()
print('Checked mastercomfig license and VPK digest against upstream.')

tf=root/'tf'
stock=(root.parent/'kit/gameinfo.txt').read_bytes()
line=b'            game_lv "tf/tf2_lv.vpk"'
assert stock.count(line)==1 and b'custom/*' not in stock
nl=b'\r\n' if b'\r\n' in stock else b'\n'
write(tf,'gameinfo.txt',stock.replace(line,b'            game+mod+custom_mod "|gameinfo_path|custom/*"'+nl+line))
write(tf,'custom/mastercomfig-base.vpk',data)
write(tf,'NOTICE/mastercomfig-LICENSE.md',b)
assert rev['sha']=='a4a35acc8afac804f0719850ff2d4114ffb6ff49'
count=0
active=set()
for f in (up/'light').rglob('*'):
 if f.is_file():
  rel=f.relative_to(up/'light').as_posix()
  entry=archive.getinfo('lighthud-'+rev['sha']+'/'+rel)
  assert f.read_bytes()==archive.read(entry)
  if rel!='README.md' and not rel.startswith('#styles/'):
   assert rel.split('/')[0] in ('info.vdf','resource','scripts','materials','sound')
   assert f.suffix.lower() in ('.vdf','.txt','.ttf','.otf','.res','.mp3','.vmt','.vtf','.wav')
   assert rel.lower() not in set(s.lower() for s in allfiles)
   write(tf,'custom/lighthud/'+rel,f.read_bytes())
   active.add(rel)
  count+=1
assert count==sum(not f.is_dir() for f in archive.infolist())
assert active=={f.relative_to(tf/'custom/lighthud').as_posix() for f in (tf/'custom/lighthud').rglob('*') if f.is_file()}
print('Staged',len(active),'runtime files from',count,'verified LightHUD files.')
hooks=set()
for f in (up/'base/cfg').rglob('*.cfg'):
 hooks.update(re.findall(r'\b(?:app|overrides)/[a-z_]+\.cfg',f.read_text(encoding='UTF-8')))
external={'overrides/autoexec.cfg','app/autoexec.cfg','overrides/listenserver.cfg'}
assert external < hooks
for hook in sorted(hooks-external):
 b=b'// Private Greenline profile. No local override.\n'
 if hook=='overrides/setup_hook.cfg':b=b'preset=ultra\necho GREENLINE_PRIVATE_ULTRA\n'
 write(tf,'cfg/'+hook,b)
assert (up/'base/cfg/comfig/finalize.cfg').read_text().split()==['mat_savechanges','dynamic_background']
write(tf,'cfg/comfig/finalize.cfg',b'// Keep the mastercomfig display changes in this session.\ndynamic_background\necho GREENLINE_PRIVATE_FINALIZE\npreset_level\nlighting_level\ntexture_quality_level\nanti_aliasing_level\nshadows_level\n')
print('Prepared',len(hooks-external),'private hooks. External integration files:', sorted(external))

