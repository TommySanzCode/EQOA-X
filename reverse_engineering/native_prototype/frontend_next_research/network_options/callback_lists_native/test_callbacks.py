"""Original list storage and callback ordering against the compiled native owner."""
from pathlib import Path
import hashlib,json,os,random,subprocess,sys,time
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;sys.path.insert(0,str(BASE/'callback_lists_contract'))
from oracle import Oracle,IDS,HEADS,FUNCTION,sha,source
TOTAL=dict(cases=0,states=0,compared_words=0,original_instructions=0)
def link(ids,muted=()):
 lines=[]
 for i,id in enumerate(ids):
  lines.extend([f'W {id} 0 {ids[i+1] if i+1<len(ids) else 0}',f'W {id} 4 {0 if i in muted else FUNCTION+i*4}'])
 return lines
def cases():
 for count in (0,1,2,3,8,16,32):
  ids=IDS[:count]
  for muted in ((),tuple(range(count)),tuple(range(0,count,2))):
   yield link(ids,muted)+[f'I {ids[0] if ids else 0} 2147483648 4294967295']
 for count in (1,2,3,8,16,32):yield link(IDS[:count])+[f'D {IDS[0]}']
 for n in (0,1,2,14,32,64):
  yield [*[f'H {i} {0x81573900+i}' for i in range(64)],f'C {n}']
 for function in (0,FUNCTION,0xffffffff):
  for data in (0,1,0xffffffff,0x8000000000000000,0xffffffffffffffff,0x123456789abcdef0):
   yield [f'P {IDS[1]} {function} {data} {IDS[0]}',f'P {IDS[1]} {function} {data} 0']
 for count in (0,1,2,8,16):
  lines=[]
  for i in range(count):
   lines+=link(IDS[i*2:i*2+2]);lines.append(f'H {i} {IDS[i*2]}')
  yield lines+[f'X {count}']
 # Live current->next after callback (skip nodes or extend a terminal node).
 yield link(IDS[:4])+[f'M 1 {IDS[0]} {IDS[2]}',f'I {IDS[0]} 99 77']
 yield link(IDS[:1])+link(IDS[1:4])+[f'M 1 {IDS[0]} {IDS[1]}',f'I {IDS[0]} 99 77']
 yield link(IDS[:4])+[f'M 1 {IDS[1]+16} 0',f'I {IDS[0]} 99 77']
 yield link(IDS[:4])+[f'M 1 {IDS[1]+8} 4294967295',f'I {IDS[0]} 99 77']
 # Nested invocation reuses owned frames and preserves the outer cursor.
 for nested_head in (IDS[1],IDS[2],IDS[5]):
  yield link(IDS[:4])+link(IDS[4:8])+[f'N 1 {nested_head} 55 66',f'I {IDS[0]} 99 77']
 # Destruction captures the full tail chain before the first free callback;
 # changing an ancestor next pointer during free must not change pending frees.
 yield link(IDS[:4])+[f'M 1 {IDS[0]} 0',f'D {IDS[0]}']
 yield link(IDS[:3])+[f'H 0 {IDS[0]}',f'M 1 {HEADS} 123', 'X 1']
 # The next head is read after preceding frees, not snapshotted at entry.
 yield link(IDS[:3])+link(IDS[3:5])+[f'H 0 {IDS[0]}',f'H 1 {IDS[3]}',f'M 1 {HEADS+4} 0','X 2']
 rng=random.Random(0x151524)
 for n in range(40):
  ids=IDS[:rng.randrange(1,32)];rng.shuffle(ids)
  yield link(ids,tuple(i for i in range(len(ids)) if rng.randrange(3)==0))+[f'I {ids[0]} {rng.getrandbits(32)} {rng.getrandbits(32)}',f'D {ids[0]}']

def main():
 start=time.monotonic();host=HERE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 cmd=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'callbacks.cpp'),str(HERE/'driver.cpp'),'-o',str(host/'driver.exe')]
 r=subprocess.run(cmd,env=env,text=True,capture_output=True);(host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 outputs=[]
 for lines in cases():
  o=Oracle();expected=[v for line in lines if (v:=o.command(line)) is not None]
  p=subprocess.run([str(host/'driver.exe')],env=env,input='\n'.join(lines)+'\n',text=True,capture_output=True,check=True);actual=[list(map(int,line.split())) for line in p.stdout.splitlines()]
  if actual!=expected:
   dif=[(i,j,x,y) for i,(a,b) in enumerate(zip(actual,expected)) for j,(x,y) in enumerate(zip(a,b)) if x!=y]
   raise AssertionError(dict(lines=lines,lengths=[list(map(len,a)) for a in (actual,expected)],differences=dif[:20]))
  outputs.append(dict(commands=lines,output=actual));TOTAL['cases']+=1;TOTAL['states']+=len(expected);TOTAL['compared_words']+=sum(map(len,expected));TOTAL['original_instructions']+=o.instructions
 (host/'cases.json').write_text(json.dumps(outputs)+'\n')
 pins=source()[1]
 for folder in (HERE,BASE/'callback_lists_contract'):
  for p in folder.rglob('*'):
   if p.is_file() and not any(part in ('host','target','__pycache__') for part in p.relative_to(folder).parts) and p.name not in ('verification.json','handoff.json'):pins[str(p)]=sha(p)
 for p in (BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=sha(p)
 report=dict(status='passed',**TOTAL,seconds=round(time.monotonic()-start,3),cases_sha256=sha(host/'cases.json'),inputs=pins,external_services=['allocation32','release','registered_function'],emulator_executed=False)
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='inputs'}))
if __name__=='__main__':main()
