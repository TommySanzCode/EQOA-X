"""Complete original root pump and producer/FIFO state versus native bytes."""
from pathlib import Path
import hashlib,importlib.util,json,os,random,struct,subprocess,sys,time
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('root_event_original',BASE/'root_events_contract/original.py')
source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
Oracle,IDS=source.Oracle,source.IDS
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def words(a):return struct.pack('<'+'I'*len(a),*[v&0xffffffff for v in a])
def case(types=(),head=0,enabled=1,result=1,actions=(),pointer=None,geometry=(12,-33,7)):
 p=[5120,2544,10240,7168,0,0,0,0,0,0,0,0]
 for i,v in (pointer or {}).items():p[i]=v&0xffffffff
 q=[(0x93abcdef+i*0x9e3779b9)&0xffffffff for i in range(1000)]
 for i,typ in enumerate(types):
  at=((head+i)%100)*10;q[at]=(q[at]&0xffff0000)|typ;q[at+8]=IDS[i%3]
 q.extend([head,(head+len(types))%100,len(types),123,456,789])
 return p+q+[enabled,*geometry,101,102,103,201,202,203,301,302,303],0x80000001,result,list(actions)
def fixtures():
 for typ in (*range(19),65535):
  for result in (0,1,-1,0x100000000,-0x100000000):yield case([typ],head=99,result=result)
 for enabled in (0,1,0x80000000):
  for count in (0,1,97,98,99,100):
   for head in (0,99):yield case([1]*count,head,enabled,pointer={6:1,9:7,8:3})
 # Only timers precede the enabled test; later changes cannot stop this pass.
 yield case([1,2,3],enabled=0,actions=[[1,1,0,1,0,0]])
 yield case([1,2,3],enabled=1,actions=[[1,1,0,0,0,0]])
 yield case([1,2,3],actions=[[2,1,0,0,0,0],[2,1,1,0x80000000,0,0],[2,1,2,0x7fffffff,0,0],[2,1,3,0xffffffff,0,0]])
 # Live callback appends are consumed in this same pass. No zero-motion event.
 yield case([],actions=[[1,4,14,IDS[0],0,0],[2,4,15,IDS[1],0,0],[3,4,1,0,0,0]],result=0)
 yield case([14],actions=[[2,4,15,IDS[0],0,0],[3,3,0,1,0xabcdef,0]])
 # Full queue means cancel's authored append overwrites the borrowed old slot.
 yield case([15]+[0]*99,actions=[[2,4,0,IDS[1],0,0]])
 # Direct retarget after timer cancellation: old timer survives, new cleared.
 yield case([15],actions=[[2,2,8,IDS[2],0,0]])
 # Pointer changes after producer await next pass; root pumping adds no input.
 yield case([],actions=[[1,5,6,19,0,0],[1,5,9,7,0,0]])
 rng=random.Random(0x14f668)
 for _ in range(100):
  types=[rng.choice((0,1,5,8,11,14,15,65535))for _ in range(rng.randrange(1,30))]
  actions=[[1,1,1,rng.getrandbits(32),0,0],[1,1,2,rng.getrandbits(32),0,0],[1,1,3,rng.getrandbits(32),0,0]]
  yield case(types,rng.randrange(100),result=rng.choice((0,1,-1,1<<32)),actions=actions)
def main():
 start=time.monotonic();host=HERE/'host';host.mkdir(exist_ok=True)
 cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 sources=[HERE/'events.cpp',HERE/'driver.cpp',BASE/'root_pointer_native/pointer.cpp',BASE/'widget_hierarchy_native/hierarchy.cpp',BASE/'hit_dispatch_contract/native/hit.cpp']
 r=subprocess.run([str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror',*[str(p)for p in sources],'-o',str(host/'driver.exe')],env=env,capture_output=True,text=True);(host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 cases=list(fixtures());input_=bytearray(words([len(cases)]));expected=bytearray();instructions=0;services=0
 for initial,clock,result,actions in cases:
  input_.extend(words(initial+[clock]));input_.extend(struct.pack('<q',result));input_.extend(words([len(actions)]+[v for row in actions for v in row]))
  oracle=Oracle(initial,actions,result);out=oracle.run_pump(clock);expected.extend(words(out));instructions+=oracle.steps;services+=len(oracle.events)
 (host/'input.bin').write_bytes(input_);(host/'expected.bin').write_bytes(expected)
 r=subprocess.run([str(host/'driver.exe')],input=input_,capture_output=True,env=env);(host/'actual.bin').write_bytes(r.stdout);r.check_returncode()
 if r.stdout!=expected:
  a=struct.unpack('<'+'I'*(len(r.stdout)//4),r.stdout);b=struct.unpack('<'+'I'*(len(expected)//4),expected)
  raise AssertionError(dict(lengths=(len(a),len(b)),differences=[(i,hex(x),hex(y))for i,(x,y)in enumerate(zip(a,b))if x!=y][:30]))
 pins={str(p):sha(p)for p in [*sources,HERE/'events.hpp',Path(__file__),BASE/'root_events_contract/original.py',BASE/'root_pointer_native/handoff.json',BASE/'widget_hierarchy_native/handoff.json',BASE/'cursor_routing_contract/handoff.json']}
 report=dict(status='passed',cases=len(cases),compared_words=len(expected)//4,original_instructions=instructions,controlled_services=services,output_sha256=sha(host/'actual.bin'),inputs=pins,seconds=round(time.monotonic()-start,3),emulator_executed=False)
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'}))
if __name__=='__main__':main()
