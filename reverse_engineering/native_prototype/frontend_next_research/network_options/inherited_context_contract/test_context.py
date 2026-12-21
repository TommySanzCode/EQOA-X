"""Original-word comparisons with explicit acyclic owned widget fixtures."""
from pathlib import Path
import json,random,unittest
from original import Machine,MASK
from source_pin import sha,HERE
from model import word,signed,derive,packet,add
ROOT=0x60000;CHILD=0x62000;BUTTON=0x64000;PANE=0x66000;LABEL=0x68000
VT=0x6a000;VC=0x6a200;VB=0x6a400;OUT=0x6b000
CASES=STEPS=0
def invoke(m,a,*args):
 global CASES,STEPS
 _,n=m.invoke(a,*args);CASES+=1;STEPS+=n
def machine():
 m=Machine();m.table(VT);m.table(VC,composite=True);m.table(VB,button=True)
 # The original class-registration process resolves inherited sentinel slots.
 # Only the one indirect stPrimitive ancestor callback needed here is supplied.
 m.store(0x1c4308,4,0x14d7c4)
 return m
def derived(m,a):return tuple(signed(m.load(a+off,4))for off in(0x828,0x82c,0x830,0x834,0x838,0x83c,0x858))
def init(m,a,g,incoming,clip):
 m.setup(a,VC,g)
 for off,v in zip((0x810,0x814,0x818,0x81c,0x820,0x824),(*incoming,*clip)):m.store(a+off,4,v)

class Tests(unittest.TestCase):
 def test_absolute_position_root_and_bias(self):
  rng=random.Random(0x14e2d0)
  for _ in range(120):
   m=machine();gs=[tuple(rng.choice((0,1,-1,0x7fffffff,-0x80000000,rng.randrange(-20000,20001)))for _ in range(5))for __ in range(3)]
   for a,g,parent in zip((ROOT,CHILD,BUTTON),gs,(0,ROOT,CHILD)):m.setup(a,VT,g,parent)
   m.zero(OUT,8);invoke(m,0x14cdd8,BUTTON,OUT,OUT+4)
   self.assertEqual(m.values(OUT,2),[word(add(gs[1][i],gs[1][4],gs[2][i],gs[2][4]))for i in(0,1)])
   # Root local position/bias is intentionally ignored by this getter.
   invoke(m,0x14cdd8,ROOT,OUT,OUT+4);self.assertEqual(m.values(OUT,2),[0,0])
  m=machine();m.setup(ROOT,VT);m.setup(CHILD,VT,(1,2,3,4,5),ROOT);m.store(VT+0x9c,4,0)
  m.store(OUT,4,123);m.store(OUT+4,4,456);invoke(m,0x14e2d0,CHILD,OUT,OUT+4)
  self.assertEqual(m.values(OUT,2),[123,456])

 def test_translation_intersection_wrapping(self):
  rng=random.Random(0x150930)
  for i in range(600):
   special=(0,1,-1,0x7fffffff,-0x80000000)
   get=lambda:rng.choice(special)if i<150 else rng.randrange(-18000,18001)
   g=tuple(get()for _ in range(5));incoming=(get(),get());clip=tuple(get()for _ in range(4));m=machine();init(m,ROOT,g,incoming,clip)
   invoke(m,0x150930,ROOT);invoke(m,0x150900,ROOT)
   self.assertEqual(derived(m,ROOT),derive(g,incoming,clip))

 def test_inheritance_nested_composites_and_external_clip(self):
  for enabled in(0,1):
   m=machine();rootg=(16,32,1000,600,8);childg=(7,11,400,200,3)
   init(m,ROOT,rootg,(100,200),(0,0,1500,1200));init(m,CHILD,childg,(0,0),(0,0,0,0))
   m.setup(PANE,VT);m.store(VT+0x6c,4,1);m.store(VT+0xec,4,0x700010)
   m.children(ROOT,[(0x6c000,CHILD,0)]);m.children(CHILD,[(0x6c020,PANE,0)])
   m.store(ROOT+0x854,4,enabled)
   events=[]
   def api(a):
    self.assertEqual(a,0x700010);events.append(tuple(m.r[i]&0xffffffff for i in range(4,9)))
   m.api=api;invoke(m,0x150930,ROOT);invoke(m,0x150900,ROOT);invoke(m,0x150ae4,ROOT)
   if enabled:
    parent=derive(rootg,(100,200),(0,0,1500,1200));child=derive(childg,parent[:2],parent[2:6])
    self.assertEqual(derived(m,CHILD),child)
    self.assertEqual(events,[(PANE,*map(word,child[2:6]))])
    self.assertEqual(m.load(CHILD+0x98,4),2)
   else:self.assertEqual(events,[]);self.assertEqual(derived(m,CHILD),tuple([0]*7))
   # Context traversal deliberately did not filter the node active words.

 def test_opacity_copy_order_button_internal_children(self):
  for value in(*range(256),0xffffffff,0x80000000):
   m=machine()
   for a,t in((ROOT,VC),(CHILD,VC),(BUTTON,VB),(PANE,VT),(LABEL,VT)):m.setup(a,t)
   m.children(ROOT,[(0x6c000,CHILD,1)]);m.children(CHILD,[(0x6c020,BUTTON,1)])
   m.store(BUTTON+0x910,4,PANE);m.store(BUTTON+0x914,4,LABEL)
   invoke(m,0x14d070,ROOT,value)
   for a in(ROOT,CHILD,BUTTON,PANE,LABEL):
    self.assertEqual(m.load(a+0x618,4),value);self.assertEqual(m.load(a+0x98,4),2)
   m.store(0x6c020,4,0);invoke(m,0x14d070,ROOT,value^0x55)
   self.assertEqual(m.load(CHILD+0x618,4),value^0x55);self.assertEqual(m.load(BUTTON+0x618,4),value)
  # API opacity is copied as a complete word; renderer's <=255 domain is separate.

 def test_packet_banks_field_rounding_and_preserved_bits(self):
  rng=random.Random(0x1507ec)
  for i in range(256):
   bank=i&1;field=i>>1&1;phase=i>>2&1
   g=tuple(rng.randrange(-10000,10001)for _ in range(5));inc=(rng.randrange(-5000,5001),rng.randrange(-5000,5001));clip=tuple(rng.randrange(-15000,15001)for _ in range(4));old=rng.getrandbits(64)
   m=machine();init(m,ROOT,g,inc,clip);invoke(m,0x150930,ROOT);invoke(m,0x150900,ROOT)
   m.store(ROOT+0x4ec,4,bank)
   for a,v in((0x502f10,640),(0x502f14,448),(0x502f00,field),(0x502f28,phase),(0x502f18,111),(0x502f1c,222)):m.store(a,4,v)
   m.store(ROOT+bank*0xa0+0x660,8,old)
   invoke(m,0x15065c,ROOT);invoke(m,0x1506bc,ROOT)
   expect=packet(derive(g,inc,clip),640,448,field,old)
   self.assertEqual(m.load(ROOT+bank*0xa0+0x650,2),expect[0]);self.assertEqual(m.load(ROOT+bank*0xa0+0x654,2),expect[1])
   self.assertEqual(m.load(ROOT+bank*0xa0+0x660,8),expect[2]);self.assertEqual(m.load(ROOT+bank*0xa0+0x6b0,8),expect[2])
   invoke(m,0x1507ec,ROOT);p=ROOT+bank*0xa0+(0x640 if phase else 0x690)
   self.assertEqual(m.load(p+0x14,2),expect[3]);self.assertEqual(m.load(p+0x20,8),expect[4])
   self.assertEqual(m.values(ROOT+0x85c,2),[111,222]);self.assertEqual(m.values(0x502f18,2),[expect[0],expect[3]])

 def test_button_position_size_forwarding(self):
  rng=random.Random(0x1629fc)
  for _ in range(64):
   m=machine();g=tuple(rng.randrange(-10000,10001)for __ in range(5));m.setup(BUTTON,VB,g)
   m.setup(PANE,VT);m.setup(LABEL,VT);m.store(BUTTON+0x910,4,PANE);m.store(BUTTON+0x914,4,LABEL)
   events=[]
   def api(a):
    self.assertEqual(a,0x152360);events.append(m.r[4]&0xffffffff)
   m.api=api;invoke(m,0x1629fc,BUTTON);invoke(m,0x162a50,BUTTON)
   for a in(PANE,LABEL):self.assertEqual(m.values(a+0x5a0,2),[word(add(g[0],g[4])),word(add(g[1],g[4]))]);self.assertEqual(m.values(a+0x5ac,2),[max(g[2],0),max(g[3],0)])
   self.assertEqual(events,[PANE,LABEL,PANE,LABEL])

 def test_nested_draw_restores_live_context_and_packet_order(self):
  for bank in(0,1):
   m=machine();init(m,ROOT,(16,32,6400,4000,0),(0,0),(0,0,10240,7168));init(m,CHILD,(48,64,1000,700,0),(16,32),(16,32,6416,4032))
   m.setup(PANE,VT);m.children(ROOT,[(0x6c000,CHILD,1)]);m.children(CHILD,[(0x6c020,PANE,1)])
   m.store(VC+0x74,4,0x14fcfc);m.store(VT+0x74,4,0x700010)
   for a in(ROOT,CHILD,PANE):m.store(a+0xa4,4,1);m.store(a+0xa8,4,1)
   for a,v in((0x502f10,640),(0x502f14,448),(0x502f00,0),(0x502f28,0),(0x502f18,77),(0x502f1c,99)):m.store(a,4,v)
   for a in(ROOT,CHILD):
    invoke(m,0x150930,a);invoke(m,0x150900,a);m.store(a+0x4ec,4,bank);invoke(m,0x15065c,a);invoke(m,0x1506bc,a)
   events=[]
   def api(a):
    if a==0x171828:events.append(('packet',m.r[4]&0xffffffff,*m.values(0x502f18,2)))
    elif a==0x700010:events.append(('paint',m.r[4]&0xffffffff,*m.values(0x502f18,2)))
    else:raise AssertionError(hex(a))
   m.api=api;invoke(m,0x14fcfc,ROOT)
   rx,ry=0x6c00-16,0x7200-32;cx,cy=0x6c00-64,0x7200-96
   self.assertEqual(events,[('packet',ROOT+bank*0xa0+0x680,rx,ry),('packet',CHILD+bank*0xa0+0x680,cx,cy),('paint',PANE,cx,cy),('packet',CHILD+bank*0x50+0x770,cx,cy),('packet',ROOT+bank*0xa0+0x680,rx,ry),('packet',ROOT+bank*0x50+0x770,rx,ry)])
   self.assertEqual(m.values(0x502f18,2),[77,99]);self.assertEqual(m.load(ROOT+0x4ec,4),bank^1);self.assertEqual(m.load(CHILD+0x4ec,4),bank^1)

if __name__=='__main__':
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
 if not result.wasSuccessful():raise SystemExit(1)
 report=dict(status='passed',tests=result.testsRun,original_calls=CASES,original_instructions=STEPS,
  inputs={n:sha(HERE/n)for n in('source_pin.py','source_evidence.json','original.py','model.py','test_context.py')},
  limits='Exact original integer calls on explicitly owned valid acyclic fixtures. Graphics submission, hit-test invalidation and initialized virtual metadata are explicit services. No complete widget engine or PS2 framebuffer parity.')
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
