"""Original137320/visibility/refresh/FIFO execution on retained starting images."""
from pathlib import Path
import hashlib,importlib.util,json,re,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
geometry=load('activation_geometry',BASE/'live_geometry_native/source.py');elf=geometry.elf;words,source=geometry.program()
words.update(elf.program((0x137320,0x14cf88,0x14cfb8)))
classes=[int(x,16)for x in re.findall(r'^ \{0x([0-9a-f]+)u,',(BASE/'bitmap_factory_native/metadata.inc').read_text(),re.M)];assert len(classes)==9
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'owner.cpp',HERE/'owner.hpp',HERE/'fixture.cpp',HERE/'verification.json',BASE/'live_geometry_native/source.py',BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',BASE/'initial_input_contract/source_evidence.json',BASE/'bitmap_factory_native/metadata.inc',elf.ELF)}
results=[]
for font in('JAPANESE','EUROPEAN'):
 path=HERE/'host'/f'activation_{font}.bin';data=path.read_bytes();header=struct.unpack_from('<8I',data);magic,version,root,screen,used,widgets,class_count,count=header
 assert(magic,version,widgets,class_count,count)==(0x31414653,1,73,9,8)
 stride=24+3024+44+used;assert len(data)==32+8*stride
 frames=[data[32+i*stride:32+(i+1)*stride]for i in range(8)];m=geometry.integer.Machine(words)
 def write(a,b):
  for i,v in enumerate(b):m.memory[a+i]=v
 def read(a,n):return bytes(m.memory[a+i]for i in range(n))
 initial=frames[0];assert struct.unpack_from('<3I',initial)==(0,0,0)
 for i,cls in enumerate(classes):write(cls,initial[24+i*336:24+(i+1)*336])
 write(0x502ed4,initial[24+3024:24+3024+44]);write(0x4000000,initial[24+3068:]);m.store(0x10c7508,4,screen)
 def service(pc):raise AssertionError(('Unimplemented original activation dependency',hex(pc)))
 m.api=service;steps=0;compared=0;counts=[]
 for frame in frames[1:]:
  lo,hi,status,shown,queue_count,tail=struct.unpack_from('<6I',frame);assert status==0
  _,n=m.invoke(0x137320,lo|hi<<32);steps+=n
  expected=b''.join(read(cls,336)for cls in classes)+read(0x502ed4,44)+read(0x4000000,used);actual=frame[24:]
  assert m.load(screen+0xa4,4)==shown and m.load(root+0x9d0+0xfd0,4)==queue_count and m.load(root+0x9d0+0xfcc,4)==tail
  if expected!=actual:
   (HERE/'host/first_activation_failure.expected.bin').write_bytes(expected);(HERE/'host/first_activation_failure.actual.bin').write_bytes(actual);raise AssertionError(dict(font=font,request=(lo,hi),offset=next(i for i,(a,b)in enumerate(zip(expected,actual))if a!=b)))
  compared+=len(expected);counts.append(queue_count)
 pins[str(path)]=sha(path);results.append(dict(font=font,transitions=7,original_instructions=steps,compared_bytes=compared,queue_counts=counts))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',results=results,source_pins=pins,scope=__doc__+' Full original execution after supplied initial images; no virtual services, normal frame drawing, input, hardware or PS2 runtime claim.')
(HERE/'activation_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
