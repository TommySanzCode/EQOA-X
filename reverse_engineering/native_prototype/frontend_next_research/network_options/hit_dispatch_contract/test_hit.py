"""Original geometry and leaf dispatch versus the actual native helper."""
from pathlib import Path
import hashlib,json,os,random,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from original import Machine,MASK,signed
from source_pin import sha
ROOT=0x60000;W=0x65000;VT=0x70000;E=0x71000;OUT=0x72000;CALL=0x700100
COUNTS=dict(original_calls=0,original_instructions=0,native_cases=0,native_boundaries=0)
def invoke(m,address,*args):
 value,count=m.invoke(address,*args);COUNTS['original_calls']+=1;COUNTS['original_instructions']+=count;return value
def machine(routines):
 m=Machine(routines)
 for a,n in [(ROOT,0x3000),(W,0x1000),(VT,0x400),(E,0x100),(OUT,0x100)]:m.zero(a,n)
 m.store(W+0x4c,4,VT);m.store(VT+0xd8,4,0x14eb40);m.store(VT+0xbc,4,CALL)
 return m
def source_leaf(v,hit_override=None):
 typ,*_=v;box=v[1:5];bypass=v[5];ax,ay,px,py=v[6:10];capture_any,cap,focus,result,fail,reenter=v[10:];assert fail==reenter==0
 m=machine([0x151110]);events=[];m.store(ROOT+0x864,4,focus);m.store(E,2,typ);m.store(E+0x14,4,px);m.store(E+0x18,4,py)
 def record(kind,id):events.append([kind,id,m.load(ROOT+0x864,4),state['cap'],typ])
 state=dict(cap=cap)
 def api(a):
  id=m.r[4]&0xffffffff
  if a==0x14eb40:
   record(0,id)
   if hit_override is not None:
    m.r[2]=hit_override&MASK
    return
   # Execute the real point routine separately with the same immutable input,
   # preserving the outer interpreter registers across the call boundary.
   hm=machine([0x14eb40]);hm.store(W+0x5fc,4,bypass)
   for off,value in zip([0xb8,0xbc,0xc0,0xc4],box):hm.store(W+off,4,value)
   m.r[2]=invoke(hm,0x14eb40,W,ax,ay,px,py)
  elif a==0x151f9c:record(1,id);m.r[2]=state['cap']==id
  elif a==0x15216c:
   record(2,id);m.r[2]=state['cap']==0
   if m.r[2]:state['cap']=id
  elif a==0x152268:
   record(3,id);m.r[2]=state['cap']!=0
   if m.r[2]:state['cap']=0
  elif a==0x14c648:record(4,id)
  elif a==0x152360:record(5,id)
  elif a==0x14cfe4:m.r[2]=ROOT
  elif a==0x14f138:record(6,m.r[5]&0xffffffff)
  elif a==CALL:record(7,id);m.r[2]=result&MASK
  else:raise AssertionError(('unexpected original leaf service',hex(a)))
 m.api=api;value=invoke(m,0x151110,ROOT,E,ax,ay,W,capture_any,OUT,OUT+4)
 return [0,signed(value,64),signed(m.load(OUT,4),32),m.load(OUT+4,4),state['cap'],m.load(ROOT+0x864,4),len(events),*[w for row in events for w in row]]
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.native_dir=HERE/'native';cls.host=cls.native_dir/'host';cls.host.mkdir(exist_ok=True)
  compiler=Path('C:/msys64/mingw64/bin/g++.exe');cls.env=dict(os.environ);cls.env['PATH']=str(compiler.parent)+os.pathsep+cls.env.get('PATH','')
  cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(cls.native_dir/'hit.cpp'),str(cls.native_dir/'driver.cpp'),'-o',str(cls.host/'driver.exe')]
  r=subprocess.run(cmd,env=cls.env,text=True,capture_output=True);(cls.host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 def native(self,lines,expected):
  r=subprocess.run([str(self.host/'driver.exe')],input='\n'.join(lines)+'\n',env=self.env,text=True,capture_output=True,check=True)
  actual=[list(map(int,row.split()))for row in r.stdout.splitlines()];self.assertEqual(len(actual),len(expected))
  for line,a,e in zip(lines,actual,expected):self.assertEqual(a,e,line)
  COUNTS['native_cases']+=len(lines)
 def test_dsllv_oracle_bit_lane_boundaries(self):
  m=machine([]);m.pc=0x150fb0
  for shift in [0,1,31,32,63,64,65,127,128,0xffffffffffffffff]:
   for bit in range(64):
    m.r[4]=shift;m.r[2]=1<<bit;m.plain(0x00821014)
    destination=bit+(shift%64);self.assertEqual(m.r[2],0 if destination>=64 else 1<<destination)
 def test_geometry_bounds_and_wrapped_hit(self):
  rng=random.Random(0x14eb04);lines=[];expected=[]
  for i in range(300):
   g=[rng.choice([0,1,-1,-0x80000000,0x7fffffff])if i<80 else rng.randrange(-9000,9001)for _ in range(5)]
   m=machine([0x14eb04,0x14eb40]);
   for off,value in zip([0x5a0,0x5a4,0x5ac,0x5b0,0x5d4],g):m.store(W+off,4,value)
   invoke(m,0x14eb04,W);b=[signed(m.load(W+off,4),32)for off in [0xb8,0xbc,0xc0,0xc4]]
   lines.append('B '+' '.join(map(str,g)));expected.append(b)
   x,y=[rng.randrange(-0x80000000,0x80000000)for _ in range(2)];off=(rng.randrange(-9000,9001),rng.randrange(-9000,9001));override=i%7==0;m.store(W+0x5fc,4,override)
   value=invoke(m,0x14eb40,W,*off,x,y);lines.append('H '+' '.join(map(str,[*b,int(override),*off,x,y])));expected.append([value])
  for x,y in [(9,20),(10,20),(29,39),(30,20),(10,40),(10,19)]:
   m=machine([0x14eb40]);b=[10,20,30,40]
   for off,v in zip([0xb8,0xbc,0xc0,0xc4],b):m.store(W+off,4,v)
   lines.append('H '+' '.join(map(str,[*b,0,0,0,x,y])));expected.append([invoke(m,0x14eb40,W,0,0,x,y)])
  self.native(lines,expected)
 def test_event_mask_and_pointer_classification(self):
  lines=[];expected=[];m=machine([0x150f84,0x151cec])
  for typ in [*range(81),127,128,255,256,65535]:
   m.store(E,2,typ)
   for mask in [0,1,0x3ffff,0xffffffffffffffff,1<<31,1<<32,1<<63,0x8000000100000000]:
    a=invoke(m,0x150f84,E,mask);b=invoke(m,0x151cec,E)
    lines.append(f'M {typ} {mask}');expected.append([signed(a,32),b])
  self.native(lines,expected)
 def test_leaf_service_order_and_capture(self):
  lines=[];expected=[]
  for typ in [*range(1,19),0,65535]:
   for inside in (False,True):
    for cap in (0,W,W+0x1000):
     for any_capture in (0,1):
      v=[typ,10,20,30,40,0,100,200,120 if inside else 130,230,any_capture,cap,W+0x2000,0x100000001,0,0]
      lines.append('L '+' '.join(map(str,v)));expected.append(source_leaf(v))
  self.native(lines,expected)
 def test_custom_hit_return_keeps_full_source_width(self):
  lines=[];expected=[]
  for typ in (1,5,8,14):
   for capture_any,cap in ((0,0),(1,W),(1,W+0x1000)):
    for hit in (0,1,-1,0x100000000,-0x100000000,0x100000001,0x80000000):
     v=[typ,10,20,30,40,0,100,200,130,230,capture_any,cap,W+0x2000,-0x100000001,0,0]
     lines.append('C '+' '.join(map(str,[*v,hit])));expected.append(source_leaf(v,hit))
  self.native(lines,expected)
 def test_eligibility_against_original_tree_dispatch(self):
  from test_tree import Tree,BUTTONS
  lines=[];expected=[]
  for flags in range(16):
   for mask in (0,1,2,0x3ffff):
    values=[(flags>>i)&1 for i in range(4)];t=Tree()
    for off,value in zip([0xa4,0x5f8,0xa8,0xac],values):t.m.store(BUTTONS[0]+off,4,value)
    t.m.store(BUTTONS[0]+0x610,8,mask);t.send(1,5120,2544)
    lines.append('E '+' '.join(map(str,[*values,mask,1])));expected.append([int(['event',BUTTONS[0],1]in t.events)])
    COUNTS['original_calls']+=t.calls;COUNTS['original_instructions']+=t.instructions
  self.native(lines,expected)
 def test_native_failures_do_not_publish_or_replay(self):
  lines=[];expected=[]
  # Native service boundaries preserve prior side effects and refuse retry.
  for fail,reentry,status in [(1,0,2),(0,1,3),(3,0,2),(5,0,2),(0,0,1)]:
   v=[8,10,20,30,40,0,100,200,130,230,1,W,W+0x2000,1,fail,reentry]
   rows=[]if status==1 else[[0,W,W+0x2000,W,8]]
   if fail in(3,5):rows.extend([[1,W,W+0x2000,W,8],[3,W,W+0x2000,W,8]])
   if fail==5:rows.extend([[5,ROOT,W+0x2000,0,8],[6,W+0x2000,W+0x2000,0,8]])
   lines.append(('I 'if status==1 else'F ')+' '.join(map(str,v)));expected.append([status,91,92,93,0 if fail==5 else W,W+0x2000,len(rows),*[w for row in rows for w in row]])
  self.native(lines,expected);COUNTS['native_boundaries']+=len(lines)
if __name__=='__main__':
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
 pins={str(p):sha(p)for p in [Path(__file__),HERE/'test_tree.py',HERE/'source_pin.py',HERE/'source_evidence.json',HERE/'original.py',HERE/'native/hit.hpp',HERE/'native/hit.cpp',HERE/'native/driver.cpp']}
 report=dict(status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,**COUNTS,source_pins=pins,emulator_executed=False,scope='Actual scalar and leaf-router native outputs versus original instructions. Capture/redraw/dispatch are explicit synchronous service fixtures; no native widget tree, timer or network success is simulated.')
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
 if not result.wasSuccessful():sys.exit(1)
