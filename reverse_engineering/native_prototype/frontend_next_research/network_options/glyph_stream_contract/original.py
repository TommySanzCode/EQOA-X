"""Original complete glyph chain with explicit binary32 instruction model."""
from pathlib import Path
import importlib.util,json,sys,math
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
source=module('glyph_stream_source',HERE/'source.py')
base=module('glyph_stream_text_base',HERE.parent/'text_layout_contract/original.py')
from navigation_model import bits,flt
def signed(value,bits=32):
 value&=(1<<bits)-1;return value-(1<<bits)if value&(1<<(bits-1))else value
PACKET=0x2600000;BUFFER=0x2610000
WATCHED={0x18b9b8:'glyph',0x18b000:'upload',0x18b708:'material',0x18cb28:'next',0x18cbc8:'rewind',0x18ac18:'format'}
class Machine(base.Machine):
 def __init__(self,font):
  super().__init__(font);self.words,self.assembly=source.listing();self.api=self.service;self.calls=[];self.events=[];self.frames=[];self.recording=False
 def snapshot(self):
  r=self.load(base.STATE+4,4);head=self.load(r+0x37c,4);cache=[];p=head;seen=set()
  while p:
   assert p not in seen and len(cache)<3,('Cache chain escaped',hex(p));seen.add(p)
   assert r+0x3a0<=p and p+32<=r+0x400,('Unowned cache record',hex(p))
   row=[self.load(p+4*i,4)for i in range(8)];cache.append(dict(address=p,words=row));p=row[3]
  return dict(position=[self.load(r+0x320+4*i,4)for i in range(4)],
   cursor=self.load(r+0x390,4),text_start=self.load(r+0x38c,4),cache=cache,
   face=self.load(r+0x370,4),draw_enabled=self.load(r+0x2c4,4),renderer_2c0=self.load(r+0x2c0,4),
   material_pending=self.load(r+0x36c,4),
   layout=[self.load(r+0x35c+2*i,2)for i in range(8)],
   glyph=[self.load(r+0x2d0+4*i,4)for i in range(16)],
   projection=[self.load(r+4*i,4)for i in range(16)],
   color=[self.load(r+0x310+4*i,4)for i in range(4)],
   advance_override=self.load(r+0x2c8,4),extra_advance=self.load(r+0x2cc,4),
   capacity=self.load(r+0x384,4),packet_end=self.load(PACKET,4))
 def observe(self,pc):
  if not self.recording:return
  while self.frames and self.frames[-1]['return_address']==pc:
   frame=self.frames.pop();after=self.snapshot();frame.update(event='return',result=signed(self.r[2],64),after=after)
   if frame['kind'] in('glyph','format','upload','material'):
    n=after['packet_end']-frame['before']['packet_end'];assert 0<=n<=65536
    frame['packet_hex']=self.bytes(frame['before']['packet_end'],n).hex()
   self.events.append(frame)
  if pc in WATCHED:
   frame=dict(kind=WATCHED[pc],entry=pc,return_address=self.r[31]&0xffffffff,args=[self.r[i]&0xffffffff for i in range(4,8)],before=self.snapshot())
   self.frames.append(frame);self.events.append(dict(event='enter',**frame))
  if pc==0x18bb78:
   # Original capacity check has succeeded; observe actual cache slot and
   # transforms after any upload/material operations, before packet geometry.
   self.events.append(dict(event='geometry',entry=pc,state=self.snapshot()))
 def run(self,pc):
  # Same explicit delay-slot interpreter as the frozen parent, with read-only
  # entry/return observation and a separate bound for a multi-glyph request.
  while pc!=0xfffffffc:
   if self.steps>=1000000:raise AssertionError(('Instruction bound',hex(pc)))
   if pc not in self.words:raise AssertionError(('Unexported instruction',hex(pc)))
   self.observe(pc);self.visited.add(pc);self.pc=pc;w=self.words[pc];op=w>>26;rs=w>>21&31;rt=w>>16&31;fn=w&63
   if op in(4,5,6,7,0x14,0x15,0x16,0x17,1)or(op==0x11 and rs==8):
    self.steps+=1;likely=op in(0x14,0x15,0x16,0x17)
    if op==0x11:assert rt in(0,1,2,3);take=self.condition==bool(rt&1);likely=bool(rt&2)
    elif op in(4,0x14):take=self.r[rs]==self.r[rt]
    elif op in(5,0x15):take=self.r[rs]!=self.r[rt]
    elif op in(6,0x16):take=signed(self.r[rs],64)<=0
    elif op in(7,0x17):take=signed(self.r[rs],64)>0
    else:assert rt in(0,1,2,3);take=(signed(self.r[rs],64)<0)==(rt%2==0);likely=rt>=2
    if take or not likely:self.visited.add(pc+4);self.plain(self.words[pc+4])
    pc=pc+4+signed(w&65535,16)*4 if take else pc+8
   elif op in(2,3)or(op==0 and fn in(8,9)):
    self.steps+=1;target=(((pc+4)&0xf0000000)|((w&0x3ffffff)<<2))if op in(2,3)else self.r[rs]&0xffffffff
    link=op==3 or(op==0 and fn==9)
    if link:self.r[31 if op==3 else w>>11&31]=pc+8
    self.visited.add(pc+4);self.plain(self.words[pc+4])
    if target in self.words or target==0xfffffffc:pc=target
    else:self.api(target);pc=pc+8 if link else self.r[31]&0xffffffff
   else:self.plain(w);pc+=4
  self.observe(pc)
 def initialize(self):
  super().setup();result,n=self.invoke(0x17f250,0x8c000,0x8c100,base.FONT);assert result==0
  self.reset_packet()
  return n
 def reset_packet(self,fill=0):
  assert 0<=fill<=255
  self.write(BUFFER,bytes([fill])*65536)
  for i,v in enumerate((BUFFER,BUFFER,0,0,0,0)):self.store(PACKET+4*i,4,v)
 def draw(self,raw,scale=0x3f2e147a,spacing=0,position=(0.,0.),capacity=4096,reset=True,fill=0):
  assert raw and len(raw)<=4096 and raw[-1]==0
  assert 0<=capacity<=4096
  if reset:self.reset_packet(fill)
  self.write(base.TEXT,raw);self.store(base.STATE+0x58,4,scale);self.store(base.STATE+0x3c,4,spacing)
  self.store(base.STATE+0x18,4,1)
  for i,v in enumerate(position):self.store(base.STATE+0x60+4*i,4,bits(v))
  self.events=[];self.frames=[];self.recording=True
  result,n=self.invoke(0x17f728,base.TEXT,PACKET,capacity);self.recording=False;assert not self.frames
  return dict(result=signed(result,64),instructions=n,state=self.snapshot(),events=self.events[:],packet_hex=self.bytes(BUFFER,self.load(PACKET,4)-BUFFER).hex())
 def stream(self,raw,capacity=4096,resume=False,fill=0):
  # Call the actual lower public renderer service to test partial progress
  # without replacing the wrapper's diagnostic printf on a full first batch.
  assert raw and raw[-1]==0 and len(raw)<=4096 and 0<=capacity<=4096
  if resume:assert self.bytes(base.TEXT,len(raw))==raw
  else:self.write(base.TEXT,raw)
  self.reset_packet(fill);self.events=[];self.frames=[];self.recording=True
  r=self.load(base.STATE+4,4)
  result,n=self.invoke(0x18c830 if resume else 0x18c7f8,r,PACKET,capacity,base.TEXT)
  self.recording=False;assert not self.frames
  return dict(result=signed(result,64),instructions=n,state=self.snapshot(),events=self.events[:],packet_hex=self.bytes(BUFFER,self.load(PACKET,4)-BUFFER).hex())
 def plain(self,w):
  op,rs,rd,sa,fn=w>>26,w>>21&31,w>>11&31,w>>6&31,w&63
  if op==0x11 and rs==16 and fn==4:
   self.steps+=1;value=flt(self.f[rd]);assert math.isfinite(value)and value>=0
   self.f[sa]=bits(math.sqrt(value))
  elif op==0x1c and fn==4 and sa==0:
   # PLZCW: two low words, leading sign bits minus the sign itself;
   # upper64 destination bits are retained (pinned PCSX2 MMI.cpp125..132).
   self.steps+=1;src=self.r[rs];v=self.r[rd]&(((1<<64)-1)<<64)
   for lane in range(2):
    x=(src>>(lane*32))&0xffffffff
    if x&0x80000000:x^=0xffffffff
    v|=(31-x.bit_length())<<(lane*32)
   if rd:self.r[rd]=v
  else:super().plain(w)
 def service(self,address):
  self.calls.append(dict(address=hex(address),args=[hex(self.r[i]&0xffffffff)for i in range(4,8)]))
  raise AssertionError(('Unmapped original service',hex(address),self.calls[-1]))
