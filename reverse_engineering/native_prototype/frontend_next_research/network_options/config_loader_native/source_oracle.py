"""Original NETCNF load/read-selection/tokenizer with declared service fixtures."""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'config_environments'
spec=importlib.util.spec_from_file_location('loader_parser_oracle',HERE.parent/'config_parser_native/source_oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
MASK=0xffffffff;ENV=base.ENV;FILE=0x540000
class Stop(Exception):pass
def program():
 words,raw,pins=base.program();ev=json.loads((SOURCE/'source_evidence.json').read_text())
 for address in [0x6378,0x642c]:
  row=next(r for r in ev['functions'] if r['module']=='NETCNF' and r['address']==address);p=SOURCE/'source'/f'netcnf_{address:08x}.bin';data=p.read_bytes()
  assert row['contiguous_listing_complete'] and len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'] and data==raw[0xa0+address:0xa0+address+len(data)]
  words.update(zip(range(address,address+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));pins[str(p)]=hashlib.sha256(data).hexdigest()
 assert raw[0xa0+0x9ee0:0xa0+0x9ee0+37]==b'# <Sony Computer Entertainment Inc.>\0'
 return words,raw,pins
class Machine(base.Machine):
 def __init__(self,program,h,env,data):
  words,raw,_=program;super().__init__(words,raw,env,bytes(0x800),bytes(1028));self.h=h;self.events=[];self.grammar_calls=0
  self.ranges.extend([(FILE,FILE+max(len(data),1),True),(0xc860,0xc864,True)])
  self.put(FILE,data or b'\0');self.write(0xc860,0xabcddcba,4)
 def instruction(self,pc,delay=False):
  w=self.words[pc]
  if w>>26!=1 or (w>>16)&31!=1:return super().instruction(pc,delay)
  assert not delay;self.steps+=1;self.visited.add(pc)
  take=base.base.core.signed(self.r[(w>>21)&31])>=0
  if self.pending:self.r[self.pending[0]]=self.pending[1]&MASK
  self.pending=None;self.r[0]=0;self.instruction(pc+4,True)
  return pc+4+base.base.core.signed(w,16)*4 if take else pc+8
 def event(self,id,a=0,b=0,c=0):
  self.events.append([id,a,b,c])
  if len(self.events)==self.h[5]:raise Stop('No-effect service failure')
 def external(self,address):
  assert self.pending is None;self.calls.append(address);a,b,c=self.r[4:7];self.r[2]=0
  if address==0x63e4:self.event(0,a,b);self.r[2]=self.h[7]
  elif address in [0x1118,0xcb0]:self.event(1 if address==0x1118 else 2,a);self.write(b,FILE,4);self.r[2]=self.h[3]
  elif address==0x91cc:
   assert c==36 and b==0x9ee0;left=bytes(self.read(a+i,1) for i in range(c));right=bytes(self.read(b+i,1) for i in range(c));self.r[2]=0 if left==right else 1
  elif address==0x9294:
   text=self.cstring(a)
   if text==b'netcnf: dir=%s path=%s\n':self.event(16,b,c)
   elif text==b'netcnf: reading "%s" as ':self.event(17,b)
   elif text==b'NET_CNF':self.event(18)
   elif text==b'ATTACH_CNF':self.event(19)
   elif text==b'DIAL_CNF':self.event(20)
   elif text==b'???':self.event(21)
   elif text in [b'\n',b'\r\n']:self.event(22)
   elif text==b"netcnf: can't load %s (%d)\n":self.event(23,b,c)
   elif text==b'netcnf: decoding error (magic="':self.event(24)
   elif text==b'%c':self.event(25,b)
   elif text==b'")\n':self.event(26)
   else:raise AssertionError(('Loader diagnostic',hex(a),text))
  elif address==0x9184:
   self.class_count+=1;self.class_digest=((self.class_digest^a)*16777619)&MASK
   if self.h[6]&128:raise Stop('Classification fixture rejects')
   self.r[2]=8 if a in [9,10,11,12,13,32] else 0
  elif address==self.h[1]:
   assert a==ENV;self.event(3,address,b,self.read(ENV+0x840,4))
   if self.h[6]&256:raise Stop('Statement fixture rejects')
   self.grammar_calls+=1;self.write(ENV+0x34,(self.read(ENV+0x34,4)+(b&1))&MASK,4);self.r[2]=(b+self.grammar_calls*0x9e3779b9)&MASK
  elif address==0x911c:self.event(4,a);self.write(a,0x12345678,4)
  elif address==0x90cc:self.event(5,a)
  elif address==0x9124:self.event(6,a)
  else:raise AssertionError(('Undeclared loader service',hex(address),a,b,c))
  self.r[0]=0
def execute(h,env,data,p):
 m=Machine(p,h,env,data);stopped=False
 if h[0]==1:m.r[4:8]=[ENV,h[7],m.STACK+8,int(h[1]!=0)];entry=0x6378
 else:m.r[4:8]=[ENV,0 if h[6]&4 else 0x530000,h[1],h[2]];entry=0x642c
 try:returned=m.call(entry)&MASK
 except Stop:stopped=True;returned=None
 return {'returned':returned,'stopped':stopped,'env':bytes(m.read(ENV+i,1) for i in range(0x870)),'events':m.events,'classes':m.class_count,'digest':m.class_digest,'saved_lock':m.read(0xc860,4),'statements':m.grammar_calls,'instructions':m.steps}
