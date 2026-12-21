"""Development source interpreter probe; no emulator or host graphics calls."""
from pathlib import Path
import importlib.util,json,sys,math
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
source=module('glyph_stream_source',HERE/'source.py')
base=module('glyph_stream_text_base',HERE.parent/'text_layout_contract/original.py')
from navigation_model import bits,flt
class Machine(base.Machine):
 def __init__(self,font):
  super().__init__(font);self.words,self.assembly=source.listing();self.api=self.service;self.calls=[]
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
def main():
 raw=(HERE.parent/'font_recovery/assets/JAPANESE.PF').read_bytes();m=Machine(raw);m.setup()
 try:
  result,n=m.invoke(0x17f250,0x8c000,0x8c100,base.FONT);print('setup',result,n)
  (HERE/'probe_setup.json').write_text(json.dumps(dict(result=result,instructions=n,calls=m.calls,renderer=m.load(base.STATE+4,4)),indent=2)+'\n')
  packet=0x2600000;buffer=0x2610000
  m.zero(buffer,65536)
  for i,v in enumerate((buffer,buffer,0,0,0,0)):m.store(packet+4*i,4,v)
  m.write(base.TEXT,b'ABBA\0');m.store(base.STATE+0x58,4,0x3f2e147a);m.store(base.STATE+0x18,4,1)
  result,n=m.invoke(0x17f728,base.TEXT,packet,4096)
  end=m.load(packet,4);renderer=m.load(base.STATE+4,4)
  out=dict(result=result,instructions=n,packet_bytes=end-buffer,calls=m.calls,
   cursor=[m.load(base.STATE+0x60+4*i,4)for i in range(4)],renderer_cursor=[m.load(renderer+0x320+4*i,4)for i in range(4)],
   text_offset=m.load(renderer+0x38c,4)-base.TEXT,renderer=renderer)
  print(json.dumps(out));(HERE/'probe_draw.json').write_text(json.dumps(out,indent=2)+'\n')
  (HERE/'probe_packet.bin').write_bytes(m.bytes(buffer,end-buffer))
 except Exception:
  print('pc',hex(m.pc),'calls',m.calls[-8:]);raise
if __name__=='__main__':main()
