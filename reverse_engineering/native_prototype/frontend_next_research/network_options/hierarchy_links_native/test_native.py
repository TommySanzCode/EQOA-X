"""Compare each complete actual native state against original R5900 words."""
from pathlib import Path
import hashlib,importlib.util,json,os,random,subprocess,sys,unittest
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;CONTRACT=HERE.parent/'hierarchy_links_contract'
spec=importlib.util.spec_from_file_location('links_original',CONTRACT/'original.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
def cases():
 rows=[]
 for seed in range(1,41):
  ops=[(0,0,0,0),(0,1,0,0),(7,0,0,0),(7,1,0,0)]
  rng=random.Random(seed)
  for j in range(90):
   parent=rng.randrange(2);widget=rng.randrange(0,19)
   kind=rng.choices([1,2,3,8],[4,3,3,1])[0]
   ops.append((kind,parent,widget,kind==1 and rng.randrange(6)==0))
  rows.append((seed,ops))
 #64 constructor children use original prepend followed by Tail, not a
 #replacement append implementation. Parent membership is an authored fixture.
 rows.append((91,[(0,0,0,0),(0,1,0,0),(7,0,0,0),(7,1,0,0)]+[op for i in range(64)for op in((1,i%2,0x300000+i*0x1000,0),(3,i%2,0x300000+i*0x1000,0))]))
 #Counter wrapping, selected absent, duplicates, failure, node reuse.
 rows.append((92,[(0,0,0,0),(7,0,0xffffffff,0),(1,0,7,0),(1,0,7,0),(8,0,7,0),(2,0,7,0),(3,0,7,0),(2,0,7,0),(8,0,99,0),(2,0,99,0),(1,0,0,0),(1,0,4,1),(1,0,4,0)]))
 #Primitive insertion/removal/movement; self-move final prefix is observed,
 #with no subsequent call on its now source-corrupted circular list.
 rows.append((93,[(0,0,0,0),(4,0,0,0),(4,2,8,0),(6,0,3,0),(5,2,0,0),(4,3,9,0),(6,2,2,0)]))
 rows.append((94,[(0,0,0,0),(7,0,0,0)]+[(1,0,j+1,0)for j in range(76)]+[(2,0,35,0),(1,0,999,0)]))
 return rows
def main():
 env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');out=HERE/'host';out.mkdir(exist_ok=True)
 cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'driver.cpp'),str(HERE/'links.cpp'),'-o',str(out/'driver.exe')]
 p=subprocess.run(cmd,env=env,text=True,capture_output=True,timeout=60);(out/'compile.log').write_text(p.stdout+p.stderr);p.check_returncode()
 inputs=[];expected=[];steps=0
 for seed,ops in cases():
  inputs.append(f'{seed} {len(ops)}');m=original.Oracle(seed)
  for op in ops:inputs.append(' '.join(str(int(v))for v in op));expected.append(m.operation(*op))
  steps+=m.instructions
 p=subprocess.run([str(out/'driver.exe')],input='\n'.join(inputs)+'\n',env=env,text=True,capture_output=True,timeout=30);(out/'driver.stderr').write_text(p.stderr);p.check_returncode();actual=[[int(v)for v in row.split()]for row in p.stdout.splitlines()]
 assert len(actual)==len(expected),(len(actual),len(expected))
 for i,(a,b)in enumerate(zip(actual,expected)):
  if a!=b:raise AssertionError((i,next((j,x,y)for j,(x,y)in enumerate(zip(a,b))if x!=y),len(a),len(b)))
 report=dict(status='passed',cases=len(cases()),states=len(actual),compared_words=sum(map(len,actual)),original_instructions=steps,compiler=cmd,inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in [Path(__file__),HERE/'driver.cpp',HERE/'links.cpp',HERE/'links.hpp',CONTRACT/'original.py']},scope='Actual original list helpers with explicit allocator/free services; no geometry/focus/root-cache propagation claim.')
 (HERE/'host_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('inputs','compiler')}))
if __name__=='__main__':main()
