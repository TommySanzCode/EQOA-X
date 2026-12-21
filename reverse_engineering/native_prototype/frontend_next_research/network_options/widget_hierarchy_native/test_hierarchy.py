"""Full original composite/FIFO words versus actual borrowed native storage."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;FROZEN=HERE.parent/'hit_dispatch_contract';sys.path.insert(0,str(FROZEN))
from test_tree import Tree,ROOT,SCREEN,ROWS,BUTTONS,LABELS,EVENT
from original import signed,MASK
from source_pin import program,sha
IDS=[ROOT,SCREEN,*ROWS,*BUTTONS,*LABELS]
OFFSETS=[0x50,0x54,None,0xa4,0x5f8,0xa8,0xac,0x610,0x9c,0x86c,0x84c,0x864,0x5fc,0x618,None]
TOTAL=dict(cases=0,states=0,words=0,original_calls=0,original_instructions=0)
class Oracle(Tree):
 def __init__(self):
  super().__init__();_,words=program([0x14cfe4]);self.m.words.update(words);self.events=[];self.mutate=None;self.link_mutate=None;self.leaf=1;self.base=1;self.custom=1;self.external=set();self.current_type=0
  m=self.m
  for id,parent in zip(IDS,[0,ROOT,SCREEN,SCREEN,ROWS[0],ROWS[1],ROWS[0],ROWS[1]]):m.store(id+0x50,4,parent)
  for i in range(1000):m.store(ROOT+0x9d0+4*i,4,0x93000000+i)
  for off,v in [(0xfc8,0),(0xfcc,0),(0xfd0,0),(0xfd4,123),(0xfd8,456),(0xfdc,789)]:m.store(ROOT+0x9d0+off,4,v)
  m.store(0x502efc,4,0x80000001)
  self.comp_class=m.load(m.r[28]-0x7908,4);self.root_class=m.load(m.r[28]-0x791c,4)
 def record(self,kind,w,at=(0,0)):
  self.events.append([kind,w,self.m.load(ROOT+0x9a8,4),self.current_type,at[0]&0xffffffff,at[1]&0xffffffff])
  if self.mutate and len(self.events)==self.mutate[0]:self.write(*self.mutate[1:])
  if self.link_mutate and len(self.events)==self.link_mutate[0]:self.command('L '+' '.join(map(str,self.link_mutate[1:])))
 def api(self,a):
  m=self.m;w=m.r[4]&0xffffffff
  if a==0x14b164:m.r[2]=w in self.composites if m.r[5]&0xffffffff==self.comp_class else w==ROOT
  elif a==0x14c648:self.record(0,w)
  elif a in(0x14b680,0x14b6a4):self.record(1 if a==0x14b680 else 2,w)
  elif a==0x700100:self.record(3,w,(m.r[6],m.r[7]));m.r[2]=self.leaf&MASK
  elif a==0x14e434:self.record(4,w,(m.r[6],m.r[7]));m.r[2]=self.base&MASK
  elif a==0x700104:m.r[2]=self.custom&MASK
  else:raise AssertionError(('Unexpected service',hex(a)))
 def write(self,id,field,value):
  if field==2:
   if value:self.composites.add(id)
   else:self.composites.discard(id)
  elif field==10:self.m.store(id+0x84c,4,0x72000+(value-1)*0x20 if value else id+0x840)
  elif field==14:
   # Own per-widget resolved virtual table, preserving handler membership.
   vt=0x76000+IDS.index(id)*0x200;self.m.zero(vt,0x200);self.m.store(id+0x4c,4,vt);self.m.store(vt+0xd8,4,0x700104 if value else 0x14eb40);self.m.store(vt+0xbc,4,0x150d78 if id in self.composites else 0x700100)
  else:self.m.store(id+OFFSETS[field],8 if field==7 else 4,value)
 def snapshot(self,result,record=None):
  m=self.m;q=ROOT+0x9d0;out=[0,signed(result,64),m.load(ROOT+0x9a8,4),m.load(0x502efc,4),*[m.load(q+x,4) for x in (0xfc8,0xfcc,0xfd0,0xfd4,0xfd8,0xfdc)]]
  for id in IDS:out.extend(m.load(id+x,4) for x in (0x50,0x54,0x864))
  owners=[ROWS[0],ROWS[0],ROWS[1],ROWS[1],ROOT,SCREEN,SCREEN]
  for i,owner in enumerate(owners):
   node=0x72000+i*0x20;n=m.load(node+0xc,4);out.extend([m.load(node,4),0 if n==owner+0x840 else (n-0x72000)//0x20+1,m.load(node+0x10,4)])
  out.extend(m.load(q+4*i,4) for i in range(1000));out.append(len(self.events));out.extend(w for row in self.events for w in row);out.append(int(record is not None))
  if record is not None:out.extend(record)
  return out
 def command(self,line):
  op,*v=line.split();v=list(map(int,v));m=self.m;q=ROOT+0x9d0
  if op=='S':self.current_type=v[0];return self.snapshot(self.send(*v))
  if op=='P':p=self.invoke(0x151c9c,q);return self.snapshot(0,[m.load(p+i*4,4) for i in range(10)] if p else None)
  if op=='W':self.write(*v)
  elif op=='M':self.mutate=v
  elif op=='N':self.link_mutate=v
  elif op=='R':self.leaf,self.base,self.custom=v
  elif op=='Q':
   for off,value in zip((0xfc8,0xfcc,0xfd0,0xfd4,0xfd8,0xfdc),v):m.store(q+off,4,value)
   m.store(0x502efc,4,v[6])
  elif op=='L':
   i,active,next_,widget=v;owner=[ROWS[0],ROWS[0],ROWS[1],ROWS[1],ROOT,SCREEN,SCREEN][i-1];node=0x72000+(i-1)*0x20;m.store(node,4,active);m.store(node+0xc,4,0x72000+(next_-1)*0x20 if next_ else owner+0x840);m.store(node+0x10,4,widget)
  else:raise AssertionError(op)

class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  for path,digest in json.loads((FROZEN/'handoff.json').read_text())['files'].items():
   if sha(Path(path))!=digest:raise ValueError('Frozen dependency changed: '+path)
  cls.host=HERE/'host';cls.host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');cls.env=dict(os.environ);cls.env['PATH']=str(cc.parent)+os.pathsep+cls.env.get('PATH','')
  cmd=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'hierarchy.cpp'),str(HERE/'driver.cpp'),str(FROZEN/'native/hit.cpp'),'-o',str(cls.host/'driver.exe')]
  r=subprocess.run(cmd,env=cls.env,text=True,capture_output=True);(cls.host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 def compare(self,lines):
  t=Oracle();expected=[out for line in lines if (out:=t.command(line)) is not None]
  r=subprocess.run([str(self.host/'driver.exe')],input='\n'.join(lines)+'\n',env=self.env,text=True,capture_output=True,check=True);actual=[list(map(int,line.split())) for line in r.stdout.splitlines()]
  self.assertEqual(len(actual),len(expected))
  for i,(a,b) in enumerate(zip(actual,expected)):
   if a!=b:
    differences=[(j,x,y) for j,(x,y) in enumerate(zip(a,b)) if x!=y]
    self.fail(f'frame{i} lengths{len(a)}/{len(b)} differences{differences[:20]} commands{lines}')
  TOTAL['cases']+=1;TOTAL['states']+=len(expected);TOTAL['words']+=sum(map(len,expected));TOTAL['original_calls']+=t.calls;TOTAL['original_instructions']+=t.instructions
 def test_nested_focus_capture_and_queue(self):
  self.compare(['S 1 5120 2544',*['P']*5,'S 1 5120 3248',*['P']*5,'S 1 5120 3248','S 5 5120 3248','S 8 10000 7000',*['P']*8,'S 1 10000 7000',*['P']*5])
 def test_all_event_categories_and_returns(self):
  for result in (0,1,-1,0x100000000):
   self.compare([f'R {result} {-result} 1',f'W {BUTTONS[0]} 8 1',*[f'S {typ} 5120 2544' for typ in range(19)],*['P']*20])
 def test_live_and_active_eligibility(self):
  for field in (3,4,5,6,7,13):
   for value in (0,1):self.compare([f'W {BUTTONS[0]} {field} {value}','S 1 5120 2544','S 1 5120 3248',*['P']*6])
  self.compare([f'L 2 0 0 {BUTTONS[0]}','S 1 5120 2544',f'L 2 1 0 {BUTTONS[0]}','S 1 5120 2544'])
  self.compare([f'R 0 1 1',f'M 2 {ROWS[1]} 4 0','S 1 5120 2544','S 1 5120 3248'])
 def test_full_fifo_and_wrap_preserve_stale_words(self):
  for count in (0,98,99,100):self.compare([f'Q 97 {(97+count)%100} {count} 2147483648 4294967295 123 4294967295','S 1 5120 2544','S 5 5120 2544','S 8 10000 7000',*['P']*105])
 def test_custom_full_width_hit(self):
  for value in (0,1,0x100000000,-0x100000000):self.compare([f'W {BUTTONS[0]} 14 1',f'R 1 1 {value}','S 1 5120 2544','S 5 5120 2544','S 8 10000 7000'])
  for value in (0,0x100000000,-0x100000000):self.compare([f'W {ROWS[0]} 14 1',f'R 1 1 {value}','S 1 5120 2544','S 5 5120 2544','S 8 10000 7000'])
 def test_live_link_reads_and_detached_focused_descendant(self):
  self.compare(['S 1 5120 2544',f'L 2 0 0 {BUTTONS[0]}','S 1 5120 3248',*['P']*8])
  self.compare([f'N 2 2 1 0 {BUTTONS[1]}','S 1 5120 2544',*['P']*5])
  self.compare([f'W {ROWS[0]} 9 1',f'W {ROWS[1]} 12 1','R 0 1 1',f'N 2 6 1 0 {ROWS[0]}','S 1 5120 2544',*['P']*5])
 def test_explicit_suppress_base_and_parent_cache(self):
  for owner in (ROOT,SCREEN,ROWS[0]):
   self.compare([f'W {owner} 9 1',f'W {BUTTONS[0]} 4 0','S 1 5120 2544','S 1 10000 7000'])
  # Existing cache is honored without recomputing the changed parent chain.
  self.compare(['S 1 5120 2544',f'W {BUTTONS[0]} 0 {ROWS[1]}','S 5 5120 2544','S 8 10000 7000'])
if __name__=='__main__':
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests));report=dict(status='passed' if result.wasSuccessful() else 'failed',tests=result.testsRun,**TOTAL,source_pins={str(p):sha(p) for p in [Path(__file__),HERE/'hierarchy.hpp',HERE/'hierarchy.cpp',HERE/'driver.cpp',FROZEN/'handoff.json',FROZEN/'test_tree.py',FROZEN/'native/hit.hpp',FROZEN/'native/hit.cpp']},emulator_executed=False)
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}));sys.exit(0 if result.wasSuccessful() else 1)
