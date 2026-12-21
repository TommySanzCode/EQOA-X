"""Original Label lifecycle, string duplication and optional actual PFont calls."""
from pathlib import Path
import csv,hashlib,importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('label_text_base',BASE/'text_layout_contract/original.py');text=importlib.util.module_from_spec(spec);spec.loader.exec_module(text)
OBJ=0x2550000;BODY=0x2560000;ELLIPSIS=0x2570000;COPY_BODY=0x2580000;COPY_ELLIPSIS=0x2590000
TOKEN_FN=0x3000100;INFO_FN=0x3000200;MEASURE_FN=0x3000300
FUNCTIONS={**{a:BASE/'factory_lifecycle_contract/export_01' for a in (0x154428,0x154464,0x1544e0,0x1514a4,0x16f7b8,0x152abc,0x152ae8)},0x15453c:BASE/'factory_lifecycle_contract/export_02',0x19fefc:BASE/'widget_factory_contract/export_01',0x1a1954:BASE/'font_render_contract/export_02',0x1514d0:BASE/'background_widget_contract/export_02',0x151464:BASE/'callback_lists_contract/export_01'}
FUNCTIONS.update({a:BASE/'label_backend_contract/export_01' for a in (0x100298,0x1002a8,0x18c760,0x1a17e0)})
NODES=(0x60000,0x60040)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def extra(data):
 words={};assembly={};pins={}
 from source_pin import offset
 for address,folder in FUNCTIONS.items():
  entries={int(r['address'],16) for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False;found=0
  for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   at=int(row['address'],16)
   if at in entries:active=at==address
   if not active:continue
   raw=bytes.fromhex(row['bytes']);where=offset(data,at,len(raw))
   if len(raw)!=4 or data[where:where+4]!=raw:raise ValueError('Original label instruction mismatch')
   word=int.from_bytes(raw,'little');words[at]=word;assembly[word]=row['assembly'].lstrip('_');found+=1
  if not found:raise ValueError(hex(address))
  for name in ('functions.tsv','instructions.tsv'):pins[str(folder/name)]=sha(folder/name)
 return words,assembly,pins

class Oracle(text.Machine):
 def __init__(self,font):
  super().__init__(font);w,a,self.pins=extra(self.data);self.words=dict(self.words);self.words.update(w);self.assembly=dict(self.assembly);self.assembly.update(a);self.setup();self.api=self.service
  for i in range(2528):self.store(OBJ+i,1,(i*29+0xa5)&255)
  for addr in (BODY,ELLIPSIS,COPY_BODY,COPY_ELLIPSIS):self.zero(addr,512)
  for p in NODES:
   for i in range(32):self.store(p+i,1,(i*17+0x53)&255)
   self.store(p,4,0)
  self.store(0x10dd6e4,4,TOKEN_FN);self.store(0x10dd6ec,4,INFO_FN);self.events=[];self.allocations=0;self.alloc_fail=0;self.token=0x81abcdef;self.context_words=[0x40000000+i for i in range(12)];self.bounds=[0,0,0,0x43214000];self.mutation=None
 def plain(self,w):
  if self.pc==0x1003c8:self.events.append([4,self.r[5]&0xffffffff,self.f[12],self.r[4]&0xffffffff]);self.mutate()
  elif self.pc==0x100298:self.events.append([2])
  elif self.pc==0x1002a8:self.events.append([3,self.r[4]&0xffffffff])
  op,rs,rt,rd,sa,fn=w>>26,w>>21&31,w>>16&31,w>>11&31,w>>6&31,w&63
  if op==0x1c and fn==8 and sa==9:
   self.steps+=1;self.r[rd]=sum(((((self.r[rs]>>(8*i))&255)-((self.r[rt]>>(8*i))&255))&255)<<(8*i) for i in range(16))
  elif op==0x1c and fn==0x29 and sa==19:self.steps+=1;self.r[rd]=~(self.r[rs]|self.r[rt])&((1<<128)-1)
  elif op==0x1c and fn==9 and sa==18:self.steps+=1;self.r[rd]=self.r[rs]&self.r[rt]
  else:super().plain(w)
 def service(self,address):
  if address==0x11b6f0:
   self.allocations+=1;result=0 if self.alloc_fail==self.allocations else (COPY_BODY if self.allocations==1 else COPY_ELLIPSIS)
   self.events.append([1,self.r[4]&0xffffffff,result]);self.r[2]=result
  elif address==TOKEN_FN:self.events.append([2]);self.r[2]=self.token
  elif address==INFO_FN:
   self.events.append([3,self.r[4]&0xffffffff])
   for i,w in enumerate(self.context_words):self.store(self.r[4]+4*i,4,w)
  elif address==MEASURE_FN:
   self.events.append([4,self.r[5]&0xffffffff,self.f[12],self.r[4]&0xffffffff])
   for i,w in enumerate(self.bounds):self.store(self.r[6]+4*i,4,w)
  elif address==0x11b728:self.events.append([5,self.r[4]&0xffffffff])
  else:raise AssertionError(('Unknown label resource',hex(address)))
  self.mutate()
 def mutate(self):
  if self.mutation and len(self.events)==self.mutation[0]:self.store(self.mutation[1],4,self.mutation[2])
 def configure(self,flags,token=0x81abcdef,alloc_fail=0):
  self.token=token;self.alloc_fail=alloc_fail
  self.store(0x10dd6e4,4,(0x100298 if flags&16 else TOKEN_FN)if flags&1 else 0)
  self.store(0x10dd6ec,4,(0x1002a8 if flags&16 else INFO_FN)if flags&2 else 0)
  self.store(0x10dd6f4,4,(0x1003c8 if flags&8 else MEASURE_FN)if flags&4 else 0)
  self.store(text.RENDERER+0x380,4,0 if flags&32 else text.FONT)
 def snapshot(self):
  raw=b''.join(self.bytes(a,n)for a,n in ((OBJ,2528),(COPY_BODY,512),(COPY_ELLIPSIS,512),(NODES[0],32),(NODES[1],32)))
  cache=[self.load(a,4)for a in (0x50288c,text.STATE+0x58,0x502890,text.STATE+0x3c,text.STATE+0x60,text.STATE+0x64)]
  return [int.from_bytes(raw[i:i+4],'little')for i in range(0,len(raw),4)]+cache+[len(self.events)]+[x for row in self.events for x in row+[0]*(4-len(row))]
 def run_label(self,entry):
  _,n=self.invoke(entry,OBJ,0,0,0)
  return dict(object=list(self.bytes(OBJ,2528)),copies=[list(self.bytes(p,512)) for p in (COPY_BODY,COPY_ELLIPSIS)],events=self.events,instructions=n)
