from pathlib import Path
import csv,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('composite_property_original',BASE/'widget_property_lifecycle_contract/original.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
ARENA=0x2100000;CLASS=0x2400000;SIZE=0x3000;CSIZE=0x400;OUT=24+16*32+SIZE+CSIZE
SLOTS=(0x84,0x8c,0xa4,0xdc,0x130,0x12c);FUNCTIONS={0x3000000+bank*0x1000+i*0x100:slot for bank in(0,1)for i,slot in enumerate(SLOTS)}
class Oracle(source.Machine):
 def __init__(self):
  super().__init__();self.mode=0;self.desired=0;self.previous=0;self.live=0;self.extra={}
  path=BASE/'inherited_context_contract/export_02/instructions.tsv'
  for row in csv.DictReader(path.open(),delimiter='\t'):
   a=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert source.source.elf.raw(self.data,a,4)==b;self.extra[a]=int.from_bytes(b,'little')
  self.words.update(self.extra);self.words.pop(0x150ad0,None);self.words.pop(0x15018c,None);self.store(0x1c2978,4,0x14e7f8)
 def service(self,entry):
  slot=0 if entry in(0x150ad0,0x15018c)else FUNCTIONS[entry];count=2 if slot in(0x84,0x8c)else 1 if slot==0xa4 else 0
  self.events.append([entry,slot,self.r[4]&0xffffffff,count,*self.r[5:5+count]])
  calls=len(self.events)
  if self.mode==1 and calls==1:
   self.store(self.desired+0x5a0,8,self.load(self.previous+0x5a0,8));self.store(self.desired+0x5ac,4,self.load(self.previous+0x5ac,4));self.store(self.desired+0x5b0,4,self.load(self.previous+0x5b0,4))
  if self.mode==2 and calls==1:self.store(self.live+0x4c,4,CLASS+0x200)
  if self.mode==3 and calls==2:self.store(self.desired+0x86c,4,0x76543210)
  if self.mode==4 and entry==0x150ad0:self.store(self.desired+0x86c,4,self.load(self.previous+0x86c,4))
  if self.mode==5 and slot==0x130:self.store(self.desired+0x86c,4,0x9e3779b9)
  if self.mode==5 and slot==0x12c:self.store(self.previous+0x86c,4,0x9e3779b9)
  if self.mode==6 and slot==0x84:self.store(self.live+0x5a0,4,self.r[5]);self.store(self.live+0x5a4,4,self.r[6])
  if self.fail_at==calls:raise source.Stop()
def put(b,off,v):struct.pack_into('<I',b,off,v&0xffffffff)
def build():
 env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static',str(HERE/'properties.cpp'),str(HERE/'bridge.cpp'),str(BASE/'widget_property_lifecycle_native/properties.cpp'),'-o',str(HOST/'properties.exe')]
 r=subprocess.run(cmd,env=env,capture_output=True,text=True);(HOST/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
def main():
 build();rng=random.Random(0x14fe0c);m=Oracle();rows=[];steps=0
 with(HOST/'inputs.bin').open('wb')as inputs,(HOST/'expected.bin').open('wb')as expected:
  for case in range(672):
   live,desired,previous=((0,0x1000,0x2000),(0,0,0x2000),(0,0x1000,0x1000),(0,0x800,0x1000))[case%4]
   arena=bytearray(rng.randbytes(SIZE));classes=bytearray(rng.randbytes(CSIZE));mode=case%7;fail=(case//84)%8
   for bank in(0,1):
    for i,slot in enumerate(SLOTS):put(classes,bank*0x200+slot,0x3000000+bank*0x1000+i*0x100)
   fields=(0x5a0,0x5a4,0x5ac,0x5b0,0x5d4,0x5d0,0x5d8,0x5dc,0x5f8,0x86c)
   for n,off in enumerate(fields):
    value=rng.getrandbits(32);put(arena,previous+off,value);put(arena,desired+off,value if (case>>(n%6))&1 else rng.getrandbits(32))
   put(arena,live+0x4c,CLASS)
   inputs.write(struct.pack('<5I',live,desired,previous,mode,fail)+arena+classes)
   m.write(ARENA,arena);m.write(CLASS,classes);m.events=[];m.mode=mode;m.live=ARENA+live;m.desired=ARENA+desired;m.previous=ARENA+previous;m.fail_at=fail
   status=failed=core=0;value=0x1122334455667788
   try:value,_=m.invoke(0x14fe0c,m.live,m.desired,m.previous)
   except source.Stop:status=5;failed=m.events[-1][0];core=5 if m.events[-1][1]in(0x84,0x8c,0xa4,0xdc)else 0
   steps+=m.steps;trace=[]
   for event in m.events:
    a,slot,obj,count,*args=event;trace.extend([a,slot,obj,count,*[v for arg in args for v in(arg&0xffffffff,arg>>32)],*[0]*(4-count*2)])
   trace.extend([0]*(128-len(trace)));expected.write(struct.pack('<4IQ128I',status,failed,core,len(m.events),value,*trace)+m.bytes(ARENA,SIZE)+m.bytes(CLASS,CSIZE));rows.append(dict(live=live,desired=desired,previous=previous,mode=mode,fail=fail,calls=len(m.events),status=status,instructions=m.steps))
 subprocess.run([str(HOST/'properties.exe'),str(HOST/'inputs.bin'),str(HOST/'actual.bin')],check=True)
 wanted=(HOST/'expected.bin').read_bytes();got=(HOST/'actual.bin').read_bytes()
 if wanted!=got:
  at=next((i for i,(a,b)in enumerate(zip(wanted,got))if a!=b),min(len(wanted),len(got)));n=at//OUT
  (HOST/'first_failure.actual.bin').write_bytes(got[n*OUT:(n+1)*OUT]);(HOST/'first_failure.expected.bin').write_bytes(wanted[n*OUT:(n+1)*OUT]);detail=dict(case=n,offset=at%OUT,fixture=rows[n]);(HOST/'first_failure.json').write_text(json.dumps(detail,indent=2));raise AssertionError(detail)
 sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();pins=[Path(__file__),HERE/'properties.hpp',HERE/'properties.cpp',HERE/'bridge.cpp',BASE/'widget_property_lifecycle_native/properties.hpp',BASE/'widget_property_lifecycle_native/properties.cpp',BASE/'widget_property_lifecycle_contract/original.py',BASE/'inherited_context_contract/export_02/instructions.tsv']
 report=dict(status='passed',cases=len(rows),original_instructions=steps,compared_bytes=len(got),source_words={hex(a):v for a,v in m.extra.items()},fixtures=rows,scope='Actual original Composite14fe0c plus Core14e7f8; full aliasable arena/class images, result, all executed virtual service outputs and retained callback-failure prefixes. Propagation/layout are explicit executed services.',inputs={str(p):sha(p)for p in pins})
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions','compared_bytes')}))
if __name__=='__main__':main()
