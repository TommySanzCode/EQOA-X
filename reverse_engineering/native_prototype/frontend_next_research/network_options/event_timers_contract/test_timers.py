"""Compare native lists, all node words and ordered services to original code."""
from pathlib import Path
import json,os,random,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
from original import Machine,FIRST,COUNT,MASK
from source import sha
TOTAL=dict(cases=0,states=0,compared_words=0,original_instructions=0)
FN=0x31000010
def node(index,remaining,following=0,widget=0x81234567,userdata=0x123456789abcdef0,function=FN):
 return 'N '+' '.join(map(str,[index,1,remaining&0xffffffff,remaining>>32,0xabcdef09,widget,userdata&0xffffffff,userdata>>32,function,following]))
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.host=HERE/'native/host';cls.host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');cls.env=dict(os.environ);cls.env['PATH']=str(cc.parent)+os.pathsep+cls.env['PATH']
  cmd=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'native/timers.cpp'),str(HERE/'native/driver.cpp'),'-o',str(cls.host/'driver.exe')]
  r=subprocess.run(cmd,env=cls.env,text=True,capture_output=True,timeout=60);(cls.host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 def compare(self,lines):
  m=Machine();expect=[]
  for line in lines:
   out=m.command(line)
   if out is not None:expect.append(out[0]);TOTAL['original_instructions']+=out[1]
  r=subprocess.run([str(self.host/'driver.exe')],input='\n'.join(lines)+'\n',env=self.env,text=True,capture_output=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr+str(lines));actual=[list(map(int,row.split()))for row in r.stdout.splitlines()];self.assertEqual(len(actual),len(expect))
  for i,(a,b)in enumerate(zip(actual,expect)):
   if a!=b:self.fail(f'case state{i}, fields{[(j,x,y)for j,(x,y)in enumerate(zip(a,b))if x!=y][:20]} length{len(a)}/{len(b)} lines{lines}')
  TOTAL['cases']+=1;TOTAL['states']+=len(expect);TOTAL['compared_words']+=sum(map(len,expect));return expect
 def test_registration_unsigned_delay_and_clock_wrap(self):
  for previous in(0,1,0x7fffffff,0x80000000,MASK,MASK-100,1<<63):
   for clock in(0,1,0x7fffffff,0x80000000,0xffffffff):
    for delay in(0,1,17,1<<63,MASK):self.compare([f'S 0 {previous} {clock}',f'A {delay} 2166572391 18446744073709551615 {FN}'])
 def test_repeated_clock_expiration_and_allocation_failure(self):
  self.compare(['S 0 0 0',*([f'A 2 55 123 {FN}']*COUNT),f'A 1 77 9 {FN}','T','K 1','T','T','K 2','T',f'A 0 99 4321 {FN}','K 3','T'])
 def test_full64_remaining_previous_and_live_clock_rereads(self):
  for remaining in(0,1,100,0x7fffffffffffffff,1<<63,MASK):
   for previous,clocks in((0,[0,1,2]),(0,[1,2,3,4]),(1,[0xffffffff,0x80000000,7,8]),(MASK,[0,0,1,2])):
    self.compare([node(0,remaining),f'S {FIRST} {previous} 0','B '+' '.join(map(str,clocks)),'T','T'])
 def test_cancel_head_middle_tail_unknown_and_null(self):
  for target in(0,FIRST,FIRST+32,FIRST+64,FIRST+96):
   self.compare([node(i,100,FIRST+(i+1)*32 if i<2 else 0)for i in range(3)]+[f'S {FIRST} 0 1',f'C {target}','T'])
 def test_callback_insertion_last_vs_later_and_clock_change(self):
  for count in(1,2,3):
   for kind in(1,2,3):
    lines=[node(i,1 if i==0 else 99,FIRST+(i+1)*32 if i+1<count else 0,function=FN+i*16)for i in range(count)]
    lines +=[f'S {FIRST} 0 1',f'P {FN} 2 0 {FN+0x100} 18364758544493064720']
    if kind==2:lines +=[f'P {FN} 1 100 0 0']
    if kind==3:lines +=[f'P {FN} 6 18446744073709551615 0 0']
    self.compare(lines+['T','K 101','T'])
 def test_callback_cancels_later_unsnapshotted_node(self):
  self.compare([node(0,1,FIRST+32),node(1,100,FIRST+64,function=FN+16),node(2,100,function=FN+32),f'S {FIRST} 0 1',f'P {FN} 3 {FIRST+64} 0 0','T'])
 def test_callback_replaces_snapshotted_address_before_resume(self):
  # Cancel the already-saved next, then reuse both released slots. The original
  # resumes the same address and sees the new allocation's fields.
  self.compare([node(0,1,FIRST+32),node(1,100,function=FN+16),f'S {FIRST} 0 1',f'P {FN} 3 {FIRST+32} 0 0',f'P {FN} 2 9 {FN+32} 5',f'P {FN} 2 11 {FN+48} 7','T','K 12','T'])
 def test_random_valid_lists(self):
  rng=random.Random(0x151bd8)
  for _ in range(80):
   count=rng.randrange(1,COUNT+1);previous=rng.choice((0,1,MASK,1<<63,rng.getrandbits(64)));clock=rng.getrandbits(32)
   lines=[node(i,rng.getrandbits(64),FIRST+(i+1)*32 if i+1<count else 0,widget=rng.getrandbits(32),userdata=rng.getrandbits(64),function=FN+16*i)for i in range(count)]
   self.compare(lines+[f'S {FIRST} {previous} {clock}','T','T'])
if __name__=='__main__':
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
 files=[Path(__file__),HERE/'source.py',HERE/'original.py',HERE/'source_evidence.json',HERE/'source_words.json',HERE/'native/timers.hpp',HERE/'native/timers.cpp',HERE/'native/driver.cpp']
 report=dict(status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,**TOTAL,source_pins={str(p):sha(p)for p in files},emulator_executed=False,
  resource_boundary='Actual11b6f0/11b728 wrappers execute in oracle; controlled resource sinks own real allocation/free and shared accounting in native test. Native production delegates complete wrappers.',
  clock='Every original global lw supplies one controlled signed32 clock word; exact read ordering and final previous64 are compared.')
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}));sys.exit(0 if result.wasSuccessful()else 1)
