"""Full64 original151524 invocation with canonical live nodes, mutation and nested calls."""
from pathlib import Path
import ctypes,hashlib,importlib.util,json,os,random,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;sys.path.insert(0,str(BASE/'callback_lists_contract'))
def load(name,p):s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
prior=load('scene_callback_fixtures',BASE/'callback_lists_native/test_callbacks.py')
class Oracle(prior.Oracle):
 def service(self,address):
  assert prior.FUNCTION<=address<prior.FUNCTION+256,hex(address)
  obj,data,payload=self.r[4:7];self.events.append([1,address,obj&0xffffffff,obj>>32,data&0xffffffff,data>>32,payload&0xffffffff,payload>>32]);self.calls+=1;self.mutate()
  if self.nested and self.calls==self.nested[0]:
   saved=self.r[:];saved_steps=self.steps;self.r[29]-=0x100;self.r[31]=0xfffffffc;self.r[4:7]=self.nested[1:];self.steps=0;self.run(0x151524);self.instructions+=self.steps;self.r=saved;self.steps=saved_steps
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins=prior.source()[1]
for p in(Path(__file__),HERE/'callbacks.cpp',HERE/'callbacks.hpp',HERE/'callback_driver.cpp',BASE/'live_geometry_native/geometry.hpp',BASE/'callback_lists_native/test_callbacks.py',BASE/'callback_lists_contract/oracle.py',BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',short(HERE/'callbacks.cpp'),short(HERE/'callback_driver.cpp'),'-o',str(HERE/'callback_driver.exe')],env=env,capture_output=True,text=True);(HERE/'callbacks_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();cases=[lines for lines in prior.cases()if all(line[0]in'WHMNI'for line in lines)];rng=random.Random(0x151524)
for n in range(80):
 ids=prior.IDS[:rng.randrange(1,32)];rng.shuffle(ids);lines=prior.link(ids,tuple(i for i in range(len(ids))if rng.randrange(3)==0));lines +=[f'I {ids[0]} {rng.getrandbits(64)} {rng.getrandbits(64)}'];cases.append(lines)
for widget,payload in((0x100000000,0x100000000),(0xffffffff80000000,0xffffffffffffffff),(0x123456789abcdef0,0x87654321fedcba98)):
 cases.append(prior.link(prior.IDS[:4])+[f'N 1 {prior.IDS[2]} {widget} {payload}',f'I {prior.IDS[0]} {widget} {payload}'])
outputs=[];steps=states=compared=0
for lines in cases:
 o=Oracle();expected=[v for line in lines if(v:=o.command(line))is not None];r=subprocess.run([str(HERE/'callback_driver.exe')],input='\n'.join(lines)+'\n',env=env,capture_output=True,text=True);r.check_returncode();actual=[list(map(int,line.split()))for line in r.stdout.splitlines()]
 if actual!=expected:raise AssertionError(dict(commands=lines,differences=[(i,j,x,y)for i,(a,b)in enumerate(zip(actual,expected))for j,(x,y)in enumerate(zip(a,b))if x!=y][:12]))
 outputs.append(dict(commands=lines,actual=actual));steps+=o.instructions;states+=len(expected);compared+=sum(map(len,expected))
(HERE/'callback_cases.json').write_text(json.dumps(outputs)+'\n',encoding='utf-8',newline='\n');assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),states=states,original_instructions=steps,compared_words=compared,cases_sha256=sha(HERE/'callback_cases.json'),source_pins=pins,scope=__doc__+' Registered functions are controlled services; no real application action or full menu is supplied by this test.')
(HERE/'callback_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
