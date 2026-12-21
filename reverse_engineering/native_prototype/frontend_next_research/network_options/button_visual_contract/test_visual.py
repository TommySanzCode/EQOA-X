"""Native active button fields and ordered effects versus original instructions."""
from pathlib import Path
import hashlib,json,os,random,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
from original import Machine
from source import sha
from source_bank_fixtures import configs as source_configs
TOTAL=dict(cases=0,states=0,compared_words=0,original_instructions=0)
def config(seed):
 rng=random.Random(seed)
 colors=([0]*48+[255]*48)if seed==0 else ([255]*48+[0]*48)if seed==1 else [rng.randrange(256)for _ in range(96)]
 styles=[(0,22),(22,0),(-2147483648,2147483647),(2147483647,-2147483648),(1234567,-7654321),(22,22)][seed%6]
 return 'C '+' '.join(map(str,[*colors,*styles]))
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.host=HERE/'native/host';cls.host.mkdir(exist_ok=True)
  cc=Path('C:/msys64/mingw64/bin/g++.exe');cls.env=dict(os.environ);cls.env['PATH']=str(cc.parent)+os.pathsep+cls.env.get('PATH','')
  cmd=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'native/button.cpp'),str(HERE/'native/driver.cpp'),'-o',str(cls.host/'driver.exe')]
  r=subprocess.run(cmd,env=cls.env,text=True,capture_output=True,timeout=60);(cls.host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 def compare(self,lines):
  machine=Machine();expected=[]
  for line in lines:
   out=machine.command(line)
   if out is not None:expected.append(out[0]);TOTAL['original_instructions']+=out[1]
  r=subprocess.run([str(self.host/'driver.exe')],input='\n'.join(lines)+'\n',env=self.env,text=True,capture_output=True,timeout=60)
  self.assertEqual(r.returncode,0,r.stderr+' '+str(lines))
  actual=[list(map(int,row.split()))for row in r.stdout.splitlines()]
  self.assertEqual(len(actual),len(expected))
  for i,(a,b)in enumerate(zip(actual,expected)):
   if a!=b:self.fail(f'case frame{i} differing fields{[(j,x,y)for j,(x,y)in enumerate(zip(a,b))if x!=y][:20]} sizes{len(a)}/{len(b)} input{lines}')
  TOTAL['cases']+=1;TOTAL['states']+=len(expected);TOTAL['compared_words']+=sum(map(len,expected));return expected
 def test_default_complete_both_directions_and_color_rounding(self):
  for palette in range(6):
   for selected in(0,1):
    out=self.compare([config(palette),'I',f'E {5 if selected else 8} 0',*['D']*44])
    current=0
    for i in range(41):
     current+=(1000-current+7)//8
     self.assertEqual(out[2+i][2:6],[current,1000,8,current*65536//1000]);self.assertEqual(out[2+i][1],1)
    self.assertEqual(current,1000);self.assertEqual(out[43][1],0)
    self.assertEqual(out[43][7:],[4,5,0,5,1])
 def test_repeated_restart_reverse_and_reset(self):
  self.compare([config(13),'I','E 5 0',*['D']*5,'E 5 0',*['D']*3,'E 8 0','D','E 6 0','D','E 10 0','D','R',*['D']*43,'R','D'])
 def test_pinned_metadata_and_pointer_stored_banks(self):
  for banks in source_configs():
   for selected in(0,1):
    self.compare([banks,'I',f'E {5 if selected else 8} 0',*['D']*44])
 def test_event_categories_and_nonzero_states(self):
  for selected in(-2147483648,-1,0,1,2,2147483647):
   self.compare([config(3),'I',f'S {selected} 7 612 1000 8 12345',*[f'E {i} 0'for i in(*range(19),65535)],'D'])
  for selected in(-1,2,0):self.compare([config(4),f'S {selected} 2 99 1000 8 77','D'])
 def test_descriptor_domain_boundaries(self):
  rng=random.Random(1523)
  for i in range(80):
   goal=(1,2,7,1000,1000000)[i%5];divisor=(1,2,8,1024)[i%4];current=rng.choice((0,goal//2,max(0,goal-1),goal));fraction=rng.choice((0,1,32768,65536))
   self.compare([config(i%6),f'S {i%2} 1 {current} {goal} {divisor} {fraction}','D','D'])
 def test_inactive_retains_descriptor_and_skips_property_services(self):
  self.compare([config(5),'S -1 0 -9223372036854775808 0 0 -1','D','D','I','D'])
 def test_only_state_property_after_controlled_inherited_update(self):
  for old,new in((0,0),(1,1),(0,1),(1,0),(2,-1),(-1,2)):
   for result in(0,1,-1,0x100000000):
    self.compare([config(5),'I',f'S 7 0 500 1000 8 32768',f'U {old} {new} {result}','D'])
if __name__=='__main__':
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
 files=[Path(__file__),HERE/'original.py',HERE/'source.py',HERE/'source_bank_fixtures.py',HERE/'source_words.json',HERE/'source_evidence.json',HERE/'native/button.hpp',HERE/'native/button.cpp',HERE/'native/driver.cpp']
 report=dict(status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,**TOTAL,source_pins={str(p):sha(p)for p in files},
  primitive_base='Actual original14b6c8 jr-ra/nop executed;162960 returns its unchanged loaded v0 address1357512.',
  property_update_boundary='15662c inherited updater supplied as a controlled result; snapshots differ only at91c. All comparisons and derived callback ordering execute original instructions.',
  timing='One advance per original1621bc draw; no wall-clock or display cadence assumption.',emulator_executed=False)
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}));sys.exit(0 if result.wasSuccessful() else 1)
