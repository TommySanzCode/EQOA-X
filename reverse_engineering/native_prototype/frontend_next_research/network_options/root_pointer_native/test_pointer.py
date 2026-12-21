"""Compare all root-state/FIFO words with complete original producer execution."""
from pathlib import Path
import hashlib,itertools,json,os,random,struct,subprocess,sys,time
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'root_pointer_contract'))
from oracle import Oracle,sha
TOTAL=dict(cases=0,states=0,original_instructions=0,compared_words=0)
def u(v):return v&0xffffffff
def words(v):return struct.pack('<'+'I'*len(v),*[u(x) for x in v])
def fixture(state=None,queue=None,ops=None,seed=0):
 s=[5120,2544,10240,7168,0,0,0,0,0,0,0,0xabcdef01]
 if state:
  for k,v in state.items():s[k]=u(v)
 q=[u(0x937135a9+i*0x9e3779b9+seed) for i in range(1000)]+[0,0,0,123,456,789]
 if queue:
  for k,v in queue.items():q[1000+k]=u(v)
 return s+q,ops or [[1,0,0,0,0]]

def fixtures():
 # All edge combinations, including high bits ignored by selector but retained
 # by successful low-bit payloads, and every partial queue-full allocation.
 masks=[*range(8),8,0x80000000,0x80000007,0xffffffff]
 for old,new,count,move in itertools.product(masks,masks,(0,97,98,99,100),(0,1)):
  yield fixture({4:old,9:new,10:old,6:move}, {0:98,1:98,2:count},[[1,0x80000001,0,0,0]])
 # Wrapped/signed clamps, zero movement preserving out-of-range position,
 # wheel changes including equality, reset-on-next-pass and queue-full drops.
 for x,size,dx in itertools.product((0,1,0x7fffffff,0x80000000,0xffffffff),(0,1,10240,0x80000000,0xffffffff),(0,1,0xffffffff)):
  yield fixture({0:x,1:x,2:size,3:size,6:dx,7:dx})
 for old,new,count in itertools.product((0,1,0xffffffff,0x80000000),(0,1,2,0xffffffff,0x80000000),(0,99,100)):
  yield fixture({5:old,8:new},{0:99,1:99,2:count},[[1,0xffffffff,0,0,0],[1,1,0,0,0],[1,0,0,0,0]])
 # Accumulated packets wrap; last held mask wins; repeated frames exercise
 # movement during a held drag and complete live FIFO/history retention.
 rng=random.Random(0x14f7ac)
 for i in range(40):
  ops=[]
  for frame in range(12):
   for packet in range(rng.randrange(1,4)):
    ops.append([0,rng.getrandbits(32),rng.getrandbits(32),rng.getrandbits(32),rng.choice(masks)])
   ops.append([1,rng.getrandbits(32),0,0,0])
  yield fixture({10:rng.choice(masks)},seed=i,ops=ops)

def main():
 started=time.monotonic();host=HERE/'host';host.mkdir(exist_ok=True)
 cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 cmd=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'pointer.cpp'),str(HERE/'driver.cpp'),'-o',str(host/'driver.exe')]
 p=subprocess.run(cmd,env=env,text=True,capture_output=True);(host/'compile.log').write_text(p.stdout+p.stderr);p.check_returncode()
 cases=list(fixtures());input_=bytearray(words([len(cases)]));expected=bytearray()
 for initial,ops in cases:
  input_.extend(words(initial+[len(ops)]));o=Oracle(initial)
  for op in ops:
   input_.extend(words(op));result=o.step(op);expected.extend(words(result));TOTAL['states']+=1;TOTAL['original_instructions']+=o.steps;TOTAL['compared_words']+=len(result)
  TOTAL['cases']+=1
 (host/'input.bin').write_bytes(input_);(host/'expected.bin').write_bytes(expected)
 p=subprocess.run([str(host/'driver.exe')],input=input_,env=env,capture_output=True,check=True);(host/'actual.bin').write_bytes(p.stdout)
 if p.stdout!=expected:
  a=struct.unpack('<'+'I'*(len(p.stdout)//4),p.stdout);b=struct.unpack('<'+'I'*(len(expected)//4),expected)
  dif=[(i//1019,i%1019,hex(x),hex(y)) for i,(x,y) in enumerate(zip(a,b)) if x!=y]
  raise AssertionError(dict(lengths=(len(a),len(b)),differences=dif[:30]))
 pins={}
 for folder in ('cursor_routing_contract','widget_hierarchy_native'):
  handoff=BASE/folder/'handoff.json';h=json.loads(handoff.read_text());pins.update(h.get('files',h.get('inputs',{})));pins[str(handoff)]=sha(handoff)
 for folder in (BASE/'root_pointer_contract',HERE):
  for p in folder.rglob('*'):
   if p.is_file() and not any(part in ('host','target','__pycache__') for part in p.relative_to(folder).parts) and p.name not in ('verification.json','handoff.json'):pins[str(p)]=sha(p)
 for p,h in pins.items():
  if sha(p)!=h:raise ValueError('Pinned input changed: '+p)
 report=dict(status='passed',**TOTAL,seconds=round(time.monotonic()-started,3),output_sha256=sha(host/'actual.bin'),input_sha256=sha(host/'input.bin'),inputs=pins,emulator_executed=False,external_services=0)
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='inputs'}))
if __name__=='__main__':main()
