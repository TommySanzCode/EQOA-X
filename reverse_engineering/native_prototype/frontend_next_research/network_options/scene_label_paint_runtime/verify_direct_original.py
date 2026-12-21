"""Literal-instruction direct Label paint calls on authored, retained-graph BEFORE inputs."""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
# Reuse only the frozen source interpreter definitions, not probe outputs.
probe=HERE/'probe_original.py';source=probe.read_text();prefix=source.split('rows=[]\n',1)[0];ns={'__file__':str(probe)};exec(prefix,ns)
BASE=ns['BASE'];Machine=ns['Machine'];Stop=ns['Stop'];classes=ns['classes'];cache_addresses=ns['cache_addresses'];pins=dict(ns['pins']);pins[str(Path(__file__))]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def putworld(m,world,used):
 for i,cls in enumerate(classes):m.write(cls,world[i*336:(i+1)*336])
 m.write(0x502ed4,world[3024:3068]);m.write(0x502f00,world[3068:3072]);m.write(0x502f18,world[3072:3080]);m.write(0x4000000,world[3080:3080+used]);p=3080+used
 for a,v in zip((0x10e4778,0x6000000,0x6000004,0x6000008),struct.unpack_from('<4I',world,p)):m.store(a,4,v)
 p+=16;m.write(0x6000010,world[p:p+8192]);p+=8192;m.write(0x10cd6d0,world[p:p+65540]);p+=65540;m.write(0x502eac,world[p:p+4]);p+=4
 for a,v in zip(cache_addresses,struct.unpack_from('<4I',world,p)):m.store(a,4,v)
 p+=16;assert world[p:p+16]==struct.pack('<4f',1,1,1,1);m.write(ns['text'].STATE+0x70,world[p:p+16]);assert p+16==len(world)
 for a,v in((0x502f10,640),(0x502f14,448),(0x502f28,0)):m.store(a,4,v)
def getworld(m,used):
 return b''.join(m.bytes(c,336)for c in classes)+m.bytes(0x502ed4,44)+m.bytes(0x502f00,4)+m.bytes(0x502f18,8)+m.bytes(0x4000000,used)+b''.join(struct.pack('<I',m.load(a,4))for a in(0x10e4778,0x6000000,0x6000004,0x6000008))+m.bytes(0x6000010,8192)+m.bytes(0x10cd6d0,65540)+m.bytes(0x502eac,4)+b''.join(struct.pack('<I',m.load(a,4))for a in cache_addresses)+m.bytes(ns['text'].STATE+0x70,16)
rows=[]
for name in('JAPANESE','EUROPEAN'):
 fp=BASE/'font_recovery/assets'/f'{name}.PF';font=fp.read_bytes();pins[str(fp)]=sha(fp)
 path=HERE/'host'/f'direct_{name}.bin';data=path.read_bytes();pins[str(path)]=sha(path);pos=0
 while pos<len(data):
  n=struct.unpack_from('<I',data,pos)[0];pos+=4;record=data[pos:pos+n];pos+=n
  magic,kind,entry,obj,used=struct.unpack_from('<5I',record);assert magic==0x31445044
  size=3080+used+16+8192+65540+4+16+16;before=record[68:68+size];after=record[116+size:116+size*2];assert len(after)==size
  if kind>=8:continue # native ownership failures have no invented source result
  value=struct.unpack_from('<Q',record,116+size*2)[0];m=Machine(font);m.stops=Stop();m.setup();m.invoke(0x100718);m.store(0x10dd704,4,m.load(0xb039ac,4));m.store(0x10dd70c,4,m.load(0xb039b4,4));putworld(m,before,used);m.invoke(entry,obj);assert not m.stops.hits,(name,kind,m.stops.hits)
  actual=getworld(m,used)
  if actual!=after:
   at=next(i for i,(a,b)in enumerate(zip(actual,after))if a!=b);raise AssertionError((name,kind,'first difference',at,actual[at:at+16].hex(),after[at:at+16].hex()))
  if entry==0x15439c:assert m.r[2]&0xffffffffffffffff==value,(name,kind,hex(m.r[2]),hex(value))
  rows.append(dict(font=name,case=kind,entry=hex(entry),instructions=m.steps,world_bytes=size,world_sha256=hashlib.sha256(actual).hexdigest(),getter_result=hex(value)if entry==0x15439c else None))
 assert pos==len(data)
assert len(rows)==16 and all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(rows),original_instructions=sum(r['instructions']for r in rows),compared_world_bytes=sum(r['world_bytes']for r in rows),results=rows,source_pins=pins,scope=__doc__+' Real inherited Primitive/Core drawing, live visibility/bank changes and actual configured100548/17f598 uniform color; all byte channels, varied opacity and alternate paint. Empty text follows actual1005a0 early return. Nonempty/missing text native failures are not invented source successes. Authored text/mode inputs, explicit PFont backend/cache bindings, finite arithmetic model; no PS2 runtime or full renderer-state claim.')
(HERE/'direct_original_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','results')}))
