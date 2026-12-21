"""Execute original composite traversal/capture/FIFO, with real core hit tests."""
from pathlib import Path
import json,sys,unittest
sys.dont_write_bytecode=True
from original import Machine,MASK
from source_pin import sha
HERE=Path(__file__).resolve().parent
ROOT=0x60000;SCREEN=0x64000;ROWS=[0x65000,0x66000];BUTTONS=[0x68000,0x69000];LABELS=[0x6a000,0x6b000]
VTC=0x70000;VTL=0x70200;EVENT=0x75000
ROUTINES=[0x14eb04,0x14eb40,0x150d78,0x150f84,0x150fc8,0x151088,0x151110,0x1512cc,0x151300,0x151cec,0x14f138,0x14f160,0x151f9c,0x152068,0x15216c,0x152268,0x152360,0x151944,0x1519a4,0x151ee8,0x1516ac,0x151c9c]
class Tree:
 def __init__(self):
  self.m=Machine(ROUTINES);self.events=[];self.instructions=0;self.calls=0;self.node=0x72000;m=self.m
  for p,n in [(ROOT,0x10000),(VTC,0x1000),(self.node,0x2000),(EVENT,0x100)]:m.zero(p,n)
  for vt,handler in [(VTC,0x150d78),(VTL,0x700100)]:m.store(vt+0xd8,4,0x14eb40);m.store(vt+0xbc,4,handler)
  self.composites={ROOT,SCREEN,*ROWS}
  self.init(ROOT,0,0,10240,7168);self.init(SCREEN,0,1200,10240,4768)
  for i in range(2):
   self.init(ROWS[i],2304,1024+i*704,5632,640);self.init(BUTTONS[i],256,96,5120,448);self.init(LABELS[i],256,96,5120,448)
   m.store(LABELS[i]+0x5f8,4,0) # Original disabled label overlay.
   self.children(ROWS[i],[LABELS[i],BUTTONS[i]])
  self.children(ROOT,[SCREEN]);self.children(SCREEN,ROWS)
  m.api=self.api
 def invoke(self,a,*args):
  value,n=self.m.invoke(a,*args);self.instructions+=n;self.calls+=1;return value
 def init(self,w,x,y,width,height):
  m=self.m;m.store(w+0x4c,4,VTC if w in self.composites else VTL)
  for off,value in [(0xa4,1),(0xa8,1),(0x5f8,1),(0x610,0x3ffff),(0x5a0,x),(0x5a4,y),(0x5ac,width),(0x5b0,height)]:m.store(w+off,4,value)
  self.invoke(0x14eb04,w)
 def children(self,parent,widgets):
  m=self.m;nodes=[]
  for w in widgets:
   n=self.node;self.node+=0x20;nodes.append(n);m.store(n,4,1);m.store(n+0x10,4,w)
  for i,n in enumerate(nodes):m.store(n+0xc,4,nodes[i+1]if i+1<len(nodes)else parent+0x840)
  m.store(parent+0x84c,4,nodes[0]if nodes else parent+0x840)
 def api(self,a):
  m=self.m;w=m.r[4]&0xffffffff
  if a==0x14cfe4:m.r[2]=ROOT
  elif a==0x14b164:m.r[2]=w in self.composites
  elif a==0x14c648:self.events.append(['redraw',w])
  elif a in(0x14b680,0x14b6a4):self.events.append(['capture'if a==0x14b680 else'release',w,m.load(ROOT+0x9a8,4)])
  elif a==0x700100:self.events.append(['event',w,m.load(EVENT,2)]);m.r[2]=1
  elif a==0x14e434:self.events.append(['base',w,m.load(EVENT,2)]);m.r[2]=1
  else:raise AssertionError(('Unexpected tree service',hex(a)))
 def send(self,typ,x,y):
  self.m.store(EVENT,2,typ);self.m.store(EVENT+0x14,4,x);self.m.store(EVENT+0x18,4,y)
  return self.invoke(0x150d78,ROOT,EVENT,0,0)
 def queue(self):
  rows=[]
  while True:
   p=self.invoke(0x151c9c,ROOT+0x9d0)
   if not p:return rows
   rows.append([self.m.load(p,2),self.m.load(p+0x20,4)])
class Tests(unittest.TestCase):
 def test_nested_initial_rows_and_focus_order(self):
  t=Tree();self.assertEqual(t.send(1,5120,2544),1);first=t.queue()
  self.assertEqual(first,[[14,BUTTONS[0]],[14,ROWS[0]],[14,SCREEN]])
  self.assertEqual(t.send(1,5120,3248),1);second=t.queue()
  self.assertEqual(second,[[14,BUTTONS[1]],[15,BUTTONS[0]],[15,ROWS[0]],[14,ROWS[1]]])
  t.send(1,5120,3248);self.assertEqual(t.queue(),[])
  REPORT.append(dict(case='nested_focus_order',first=first,second=second,events=t.events,instructions=t.instructions,source_calls=t.calls))
 def test_opacity_is_not_eligibility_and_label_is_disabled(self):
  for field,value,accepted in [(0x618,0,True),(0x618,255,True),(0xa4,0,False),(0x5f8,0,False),(0xa8,0,False),(0xac,1,False),(0x610,0,False)]:
   t=Tree();t.m.store(BUTTONS[0]+field,4,value);t.send(1,5120,2544)
   self.assertEqual(['event',BUTTONS[0],1]in t.events,accepted);self.assertFalse(any(e[:2]==['event',LABELS[0]]for e in t.events))
   REPORT.append(dict(case='eligibility',field=field,value=value,accepted=accepted,instructions=t.instructions,source_calls=t.calls))
 def test_real_capture_notifications_and_release_outside(self):
  t=Tree();t.send(1,5120,2544);t.queue();t.events=[]
  t.send(5,5120,2544);self.assertEqual(t.m.load(ROOT+0x9a8,4),BUTTONS[0]);self.assertIn(['capture',BUTTONS[0],BUTTONS[0]],t.events);t.queue()
  t.send(8,10000,7000);self.assertEqual(t.m.load(ROOT+0x9a8,4),0);self.assertIn(['release',BUTTONS[0],BUTTONS[0]],t.events)
  self.assertIn(['event',BUTTONS[0],8],t.events);queue=t.queue()
  self.assertEqual([r for r in queue if r[0]in(14,15)],[[15,BUTTONS[0]]])
  self.assertEqual(t.m.load(ROWS[0]+0x864,4),0)
  self.assertEqual(t.m.load(SCREEN+0x864,4),ROWS[0]);self.assertEqual(t.m.load(ROOT+0x864,4),SCREEN)
  t.send(1,10000,7000);later=t.queue()
  self.assertEqual([r for r in later if r[0]in(14,15)],[[15,ROWS[0]],[15,SCREEN]])
  REPORT.append(dict(case='captured_outside',events=t.events,queue=queue,later_uncaptured_miss=later,instructions=t.instructions,source_calls=t.calls,scope='Leaf event callback is controlled; separate original core handler establishes no release-outside activation.'))
REPORT=[]
if __name__=='__main__':
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
 out=dict(status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,cases=len(REPORT),original_instructions=sum(x['instructions']for x in REPORT),source_calls=sum(x['source_calls']for x in REPORT),traces=REPORT,source_pins={str(p):sha(p)for p in [Path(__file__),HERE/'source_pin.py',HERE/'source_evidence.json',HERE/'original.py']},scope='Actual original child traversal, hit tests, capture ownership and focus FIFO. Class/root lookup, redraw and leaf handler callbacks are explicit controlled services. No native tree or real input device is supplied.')
 (HERE/'tree_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items()if k not in('traces','source_pins')}))
 if not result.wasSuccessful():sys.exit(1)
