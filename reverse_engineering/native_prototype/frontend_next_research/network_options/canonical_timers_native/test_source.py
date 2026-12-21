"""Original instruction comparison for timers over canonical queue/global/node bytes."""
from pathlib import Path
import ctypes,hashlib,importlib.util,json,os,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'event_timers_contract';sys.path.insert(0,str(PRIOR))
def load(name,p):s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
prior=load('canonical_timer_cases',PRIOR/'test_timers.py');pins={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p in(Path(__file__),HERE/'timers.cpp',HERE/'timers.hpp',HERE/'driver.cpp',HERE.parent/'live_geometry_native/geometry.hpp',PRIOR/'test_timers.py',PRIOR/'original.py',PRIOR/'source.py',PRIOR/'source_words.json',HERE.parent/'focus_navigation_contract/source_pin.py',HERE.parent/'initial_input_contract/original_integer.py',HERE.parents[3]/'extracted/NTGUI2.ELF'):
 pins[str(p)]=sha(p)
for p in(PRIOR/'export_01').iterdir():
 if p.is_file():pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
class Tests(prior.Tests):
 @classmethod
 def setUpClass(cls):
  cls.host=HERE;cls.env=dict(os.environ);cls.env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+cls.env.get('PATH','')
  r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',short(HERE/'timers.cpp'),short(HERE/'driver.cpp'),'-o',str(HERE/'driver.exe')],env=cls.env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
  if r.returncode:print(r.stdout+r.stderr)
  r.check_returncode()
 def compare(self,lines):
  m=prior.Machine();expected=[]
  for line in lines:
   out=m.command(line)
   if out is not None:
    expected.append(out[0]+[m.load(0x2100000+off,4)for off in range(0,4096,4)]);prior.TOTAL['original_instructions']+=out[1]
  r=subprocess.run([str(HERE/'driver.exe')],input='\n'.join(lines)+'\n',env=self.env,text=True,capture_output=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr+str(lines));actual=[list(map(int,row.split()))for row in r.stdout.splitlines()];self.assertEqual(len(actual),len(expected))
  for i,(a,b)in enumerate(zip(actual,expected)):
   self.assertEqual(a,b,f'state{i}, first differences{[(j,x,y)for j,(x,y)in enumerate(zip(a,b))if x!=y][:12]}, commands{lines}')
  prior.TOTAL['cases']+=1;prior.TOTAL['states']+=len(expected);prior.TOTAL['compared_words']+=sum(map(len,expected));return expected
 # Canonical memory is loaded directly, never supplied by an external clock
 # callback. The earlier controlled-per-load clock sequence tests remain in the
 # sealed typed timer checkpoint; this successor tests actual stored clocks and
 # callback-driven changes. Do not silently treat an unexecuted method as passed.
 @unittest.skip('Per-load supplied clocks are outside the canonical direct-memory contract')
 def test_full64_remaining_previous_and_live_clock_rereads(self):pass
suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests);result=unittest.TextTestRunner(verbosity=2).run(suite)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed'if result.wasSuccessful()else'failed',tests=result.testsRun,skipped_tests=len(result.skipped),**prior.TOTAL,source_pins=pins,emulator_executed=False,scope=__doc__+' Inherited fixture generation and independent original instruction executor are unchanged. Direct clocks, entire node words, allocator ownership/accounting, exact passive read trace, nested callback mutations, saved-next cancellation/reuse and errors compared. One per-load external-clock test method is explicitly excluded; no UI, platform clock cadence or actual allocator owner claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}));sys.exit(0 if result.wasSuccessful()else 1)
