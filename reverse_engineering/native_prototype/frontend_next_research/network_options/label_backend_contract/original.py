"""Execute exact registration/install/query/copy paths without font substitutes."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('label_backend_integer',HERE.parent/'initial_input_contract/original_integer.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
from source import listing,offset
MASK128=(1<<128)-1;MANAGER=0x2100000;PF=0x2200000;RUNTIME=0x2300000;OUT=0x2400000
class Machine(base.Machine):
 def __init__(self,header):
  self.data,words,_=listing();super().__init__(words)
  self.zero(MANAGER,0x400);self.zero(RUNTIME,0x100);self.zero(OUT-32,256);self.zero(0x10dd6d8,56);self.zero(0x503800,0x200)
  self.store(0x503710,4,RUNTIME);self.store(RUNTIME+4,4,MANAGER)
  self.store(MANAGER+0x380,4,PF if header is not None else 0)
  if header is not None:
   for i,b in enumerate(header):self.store(PF+i,1,b)
 def load(self,a,n):
  a&=0xffffffff
  if all(a+i in self.memory for i in range(n)):return super().load(a,n)
  at=offset(self.data,a,n);return int.from_bytes(self.data[at:at+n],'little')
 def plain(self,w):
  op,rs,rt,rd,sa,fn=w>>26,w>>21&31,w>>16&31,w>>11&31,w>>6&31,w&63
  if op in(0x1a,0x1b,0x2c,0x2d):
   self.steps+=1;a=(self.r[rs]+base.signed(w&65535,16))&0xffffffff
   # Exact emitted aligned LDL7/LDR0 and SDL7/SDR0 table copies only.
   assert a%8==(7 if op in(0x1a,0x2c)else 0)
   a&=~7
   if op in(0x1a,0x1b):self.r[rt]=self.load(a,8)
   else:self.store(a,8,self.r[rt])
  elif op==0x1c:
   self.steps+=1;a=self.r[rs];b=self.r[rt]
   if(fn,sa)==(9,14):v=((b&base.MASK)<<64)|(a&base.MASK)
   elif(fn,sa)==(0x29,14):v=((b>>64)<<64)|(a>>64)
   elif(fn,sa)==(8,9):v=sum((((a>>(i*8))-(b>>(i*8)))&255)<<(i*8)for i in range(16))
   elif(fn,sa)==(9,18):v=a&b
   elif(fn,sa)==(0x29,19):v=~(a|b)
   else:raise AssertionError(('Unsupported MMI',hex(self.pc),hex(w),fn,sa))
   self.r[rd]=v&MASK128
  elif op in(0x1e,0x1f):
   self.steps+=1;a=(self.r[rs]+base.signed(w&65535,16))&0xffffffff
   if op==0x1e:self.r[rt]=self.load(a,16)
   else:self.store(a,16,self.r[rt])
  else:super().plain(w)
 def install(self):
  address,a=self.invoke(0x100718);assert address==0xb03980
  _,b=self.invoke(0x152818,address)
  assert self.load(0x10dd6e4,4)==0x100298 and self.load(0x10dd6ec,4)==0x1002a8
  assert self.load(0x502880,4)==MANAGER and self.load(RUNTIME+0x34,4)==0
  return a+b
 def query(self,alignment=0,installed=True):
  if not installed:self.store(0x10dd6e4,4,0);self.store(0x10dd6ec,4,0)
  for i in range(192):self.store(OUT-16+i,1,(i*37+11)&255)
  token,a=self.invoke(0x152abc);result,b=self.invoke(0x152ae8,OUT+alignment)
  return token,result,bytes(self.load(OUT-16+i,1)for i in range(192)),a+b
