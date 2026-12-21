"""Original SimpleBmp construction/packet helpers plus real shared index words.

Only the208-byte allocation and original assertion endpoints are declared
resource services. No GS drawing, DMA submission or bitmap file IO is supplied.
"""
from pathlib import Path
import csv,hashlib,importlib.util,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def module(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
basic=module('bitmap_original_basic_packets',BASE/'widget_packets_contract/original.py');bitmap=module('bitmap_original_packet_words',BASE/'background_widget_contract/source_tools.py')
extra,_,exports,_=bitmap.listing();OBJ,INDEX,TABLE,CONTEXT=basic.OBJ,basic.INDEX,basic.TABLE,basic.CONTEXT;SIZE=0xec0
for folder in(BASE/'background_widget_contract').glob('export_*'):
 if not(folder/'functions.tsv').exists():continue
 entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};owner=None
 for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  pc=int(row['address'],16)
  if pc in entries:owner=pc
  if owner in(0x11b6f0,0x19f0a8):extra.pop(pc,None)
class Oracle(basic.Oracle):
 def __init__(self,context=0,poison=0x5a,fail=False):
  super().__init__(context,poison,fail)
  for address,word in extra.items():assert address not in self.words or self.words[address]==word;self.words[address]=word
  assert 0x11b6f0 not in self.words and 0x19f0a8 not in self.words
 def reset(self,context=0,poison=0x5a,fail=False):
  self.memory={};self.r=[0]*32;self.f=[0]*32;self.condition=False;self.visited=set();self.events=[];self.packet_calls=[];self.trace=[];self.ratios=[];self.hi=self.lo=0;self.fail=fail;self.calls=0
  self.store(TABLE,4,0);self.store(CONTEXT,4,context);self.write(INDEX,bytes([poison])*208)
 def run_init(self,entry,raw):
  assert len(raw)==SIZE;self.write(OBJ,raw);boundary=False
  try:self.invoke(entry,OBJ)
  except basic.AssertionBoundary:boundary=True
  self.calls+=1
  return dict(object=self.bytes(OBJ,SIZE),index=self.bytes(INDEX,208),table_id=self.load(TABLE,4),events=list(self.events),boundary=boundary,instructions=self.steps)
