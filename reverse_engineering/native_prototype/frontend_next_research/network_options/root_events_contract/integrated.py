"""Original pump, nested hierarchy, hit/capture, FIFO and callback-list words."""
from pathlib import Path
import importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'widget_hierarchy_native'))
spec=importlib.util.spec_from_file_location('root_hierarchy_original',BASE/'widget_hierarchy_native/test_hierarchy.py')
tree=importlib.util.module_from_spec(spec);spec.loader.exec_module(tree)
ROOT=tree.ROOT;IDS=tree.IDS
def add_words(m):
 evidence=json.loads((BASE/'cursor_routing_contract/source_evidence.json').read_text())
 for address in (0x14f668,0x14f7ac,0x1515b0,0x1516fc,0x1517e0,0x151ee8,0x151524):
  row=next(r for r in evidence['ranges']if r['address']==address);p=Path(row['binary']);raw=p.read_bytes()
  if tree.sha(p)!=row['sha256']:raise ValueError('Source changed')
  m.words.update(zip(range(address,address+len(raw),4),struct.unpack('<'+'I'*(len(raw)//4),raw)))
class Oracle(tree.Oracle):
 def __init__(self):
  super().__init__();add_words(self.m);m=self.m
  for off,value in ((0x998,5120),(0x99c,2544)):m.store(ROOT+off,4,value)
  for i,id in enumerate(IDS):
   for off,val in ((0x578,0x90000+i*64),(0x57c,0x90020+i*64),(0xc8,900+i)):m.store(id+off,4,val)
   for j in range(2):
    at=0x90000+(i*2+j)*32
    for k in range(8):m.store(at+k*4,4,0xa5000000+i*16+j*8+k)
    for off,v in ((0,0),(8,0x80000000+i*2+j),(12,0xfedcba98),(16,0x700200)):m.store(at+off,4,v)
 def api(self,address):
  m=self.m;q=ROOT+0x9d0
  self.current_type=m.load(q+((m.load(q+0xfc8,4)+99)%100)*40,2)
  if address==0x151bd8:self.current_type=0;self.record(5,ROOT)
  elif address==0x14efd0:self.record(6,ROOT,(m.r[5],0))
  elif address==0x700200:
   if m.r[6]:raise AssertionError('Unexpected payload')
   self.record(7,m.r[4]&0xffffffff,(m.r[5]&0xffffffff,m.r[5]>>32))
  else:super().api(address)
 def command(self,line):
  op,*v=line.split()
  if op!='P':return super().command(line)
  for off,value in zip((0x9c0,0x9c4,0x9cc),map(int,v)):self.m.store(ROOT+off,4,value)
  self.invoke(0x14f668,ROOT);out=self.snapshot(0)
  tail=[self.m.load(id+0xc8,4)for id in IDS]
  tail.extend(self.m.load(0x90000+i*4,4)for i in range(128))
  return out,tail
