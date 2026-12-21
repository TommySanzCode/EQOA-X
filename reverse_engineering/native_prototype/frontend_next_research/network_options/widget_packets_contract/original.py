"""Original Core/Primitive packet initialization; only208-byte allocation and
the original fatal assertion endpoint are controlled resource services."""
from pathlib import Path
import csv,hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'initial_composition_contract'))
spec=importlib.util.spec_from_file_location('widget_packet_original_machine',BASE/'initial_composition_contract/original_runner.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
from source_tools import get
OBJ=0x2100000;INDEX=0x2300000;TABLE=0x5036f8;CONTEXT=0x5036fc;SIZE=0x940
class AssertionBoundary(Exception):pass
class Oracle(source.Machine):
 def __init__(self,context=0,poison=0x5a,fail=False):
  super().__init__(include=());self.words={};self.events=[];self.packet_calls=[];self.api=self.service;self.fail=fail;self.calls=0
  for p in sorted(HERE.glob('export_*/instructions.tsv')):
   for r in csv.DictReader(p.read_text().splitlines(),delimiter='\t'):
    a=int(r['address'],16);b=bytes.fromhex(r['bytes']);assert get(self.data,a,len(b))==b
    w=int.from_bytes(b,'little');assert a not in self.words or self.words[a]==w;self.words[a]=w
  self.store(TABLE,4,0);self.store(CONTEXT,4,context);self.write(INDEX,bytes([poison])*208)
 def plain(self,w):
  if self.pc==0x1702cc:
   fields=[]
   for i in range(32):
    key=(self.r[6+i*2] if i<3 else self.load(self.r[29]+(i-3)*16,8))&0xffffffff
    if not key:break
    value=(self.r[7+i*2] if i<3 else self.load(self.r[29]+(i-3)*16+8,8))&0xffffffff;fields.append([key,value])
   else:raise AssertionError('Unterminated packet field arguments')
   self.packet_calls.append(dict(offset=(self.r[4]&0xffffffff)-OBJ,register=self.r[5]&0xffffffff,fields=fields))
  super().plain(w)
 def service(self,a):
  if a==0x11b6f0:
   assert self.r[4]==208;self.events.append([1,208,0 if self.fail else INDEX]);self.r[2]=0 if self.fail else INDEX
  elif a==0x19f0a8:
   self.events.append([2,*[v&0xffffffff for v in self.r[4:7]]]);raise AssertionBoundary()
  else:raise AssertionError(('Unexpected packet service',hex(a)))
 def run_init(self,entry,raw):
  assert len(raw)==SIZE;self.write(OBJ,raw);boundary=False
  try:self.invoke(entry,OBJ)
  except AssertionBoundary:boundary=True
  self.calls+=1
  return dict(object=self.bytes(OBJ,SIZE),index=self.bytes(INDEX,208),table_id=self.load(TABLE,4),events=list(self.events),boundary=boundary,instructions=self.steps)
def metadata(data):
 base=0x1c8198;pos=2;rows=[]
 while True:
  reg=get(data,base+pos,1)[0]
  if reg==255:break
  n=get(data,base+pos+1,1)[0];raw=get(data,base+pos,2+n*3);rows.append(dict(offset=pos,register=reg,fields=[list(raw[i:i+3])for i in range(2,len(raw),3)]));pos+=len(raw)
 return get(data,base,pos+1),rows
def main():
 m=Oracle();raw=bytearray((i*37+11)&255 for i in range(SIZE));struct.pack_into('<I',raw,0x4ec,0)
 reports=[]
 for entry in(0x14d998,0x1566dc,0x156478):
  r=m.run_init(entry,raw);reports.append(dict(entry=entry,instructions=r['instructions'],events=r['events'],object_sha256=hashlib.sha256(r['object']).hexdigest(),table_id=r['table_id'],boundary=r['boundary']))
 payload,rows=metadata(m.data);out=HERE/'source';out.mkdir(exist_ok=True);(out/'001c8198.bin').write_bytes(payload)
 proof=dict(original_sha256=hashlib.sha256(m.data).hexdigest(),metadata_bytes=len(payload),metadata_sha256=hashlib.sha256(payload).hexdigest(),registers=rows,probes=reports)
 (HERE/'source_evidence.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(dict(metadata_bytes=len(payload),registers=len(rows),probes=reports)))
if __name__=='__main__':main()
