"""Original Composite/Pane packet words with actual shared descriptor lifetime.

Only the inherited 208-byte allocation/assertion endpoints are resource services.
All packet helpers and bank copies execute original instructions.
"""
from pathlib import Path
import csv, hashlib, importlib.util, json, struct, sys
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parent
spec = importlib.util.spec_from_file_location('extended_basic_packet_words', BASE/'widget_packets_contract/original.py')
basic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(basic)
SIZE = 0x5f00
OBJ, INDEX, TABLE, CONTEXT = basic.OBJ, basic.INDEX, basic.TABLE, basic.CONTEXT
WIDTH, HEIGHT = 0x502f10, 0x502f14
ENTRIES = (0x150200, 0x166e78, 0x1669b0)

class Oracle(basic.Oracle):
 def __init__(self, context=0, poison=0x5a, fail=False, width=640, height=448):
  super().__init__(context, poison, fail)
  for p in sorted(HERE.glob('export_*/instructions.tsv')):
   for row in csv.DictReader(p.read_text().splitlines(), delimiter='\t'):
    a=int(row['address'],16); b=bytes.fromhex(row['bytes'])
    assert basic.get(self.data,a,len(b)) == b
    w=int.from_bytes(b,'little')
    assert a not in self.words or self.words[a] == w
    self.words[a]=w
  self.store(WIDTH,4,width); self.store(HEIGHT,4,height)
 def plain(self,w):
  # Same little-endian partial-load/store semantics as the frozen animation
  # interpreter. These instructions copy the final Pane fan bank.
  op=w>>26
  if op in (0x1a,0x1b,0x2c,0x2d):
   rs=(w>>21)&31;rt=(w>>16)&31;imm=w&65535
   if imm&32768:imm-=65536
   addr=(self.r[rs]+imm)&0xffffffff;b=self.r[rt];mask=(1<<64)-1
   if op==0x1a:
    n=(addr&7)+1;shift=(8-n)*8;self.r[rt]=((b&((1<<shift)-1))|(self.load(addr&~7,n)<<shift))&mask
   elif op==0x1b:
    n=8-(addr&7);self.r[rt]=(b&(mask^((1<<(n*8))-1)))|self.load(addr,n)
   elif op==0x2c:
    n=(addr&7)+1;self.store(addr&~7,n,b>>((8-n)*8))
   else:
    n=8-(addr&7);self.store(addr,n,b)
   self.r[0]=0
  else:super().plain(w)
 def run_init(self, entry, raw):
  assert len(raw) == SIZE
  self.write(OBJ,raw); boundary=False
  try: self.invoke(entry,OBJ)
  except basic.AssertionBoundary: boundary=True
  self.calls+=1
  return dict(object=self.bytes(OBJ,SIZE),index=self.bytes(INDEX,208),table_id=self.load(TABLE,4),events=list(self.events),boundary=boundary,instructions=self.steps)

def main():
 probes=[]; traces=[]
 for context in (0,1):
  m=Oracle(context); raw=bytearray((i*37+11)&255 for i in range(SIZE));struct.pack_into('<I',raw,0x4ec,context)
  for entry in ENTRIES:
   before=len(m.packet_calls); r=m.run_init(entry,raw)
   probes.append(dict(entry=entry,context=context,instructions=r['instructions'],boundary=r['boundary'],events=r['events'],object_sha256=hashlib.sha256(r['object']).hexdigest()))
   traces.append(dict(entry=entry,context=context,calls=m.packet_calls[before:]))
 report=dict(original_sha256=hashlib.sha256(m.data).hexdigest(),probes=probes,packet_argument_traces=traces,
  source_scope='Original words including generic GIF/A+D and full caller overflow arguments. Allocation/assertion only are controlled services.')
 (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(probes))
if __name__=='__main__':main()
