"""Compare each native scalar result to actual original instruction output."""
from pathlib import Path
import hashlib,json,os,random,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent))
from original import Machine
from test_context import machine,init,derived,ROOT,CHILD,VT,OUT
from model import signed
compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic','context.cpp','driver.cpp','-o','driver.exe']
subprocess.run(cmd,cwd=HERE,env=env,check=True)
rng=random.Random(0x150ba0);lines=[];expected=[];steps=0
for i in range(400):
 get=lambda:rng.choice((0,1,-1,0x7fffffff,-0x80000000))if i<100 else rng.randrange(-32000,32001)
 g=tuple(get()for _ in range(5));inc=(get(),get());clip=tuple(get()for _ in range(4));w,h=rng.choice((0,1,639,640,2048)),rng.choice((0,1,447,448,2048));field=i&1;old=rng.getrandbits(64)
 m=machine();init(m,ROOT,g,inc,clip)
 for entry in(0x150930,0x150900):steps+=m.invoke(entry,ROOT)[1]
 for a,v in((0x502f10,w),(0x502f14,h),(0x502f00,field),(0x502f28,0),(0x502f18,0),(0x502f1c,0)):m.store(a,4,v)
 m.store(ROOT+0x660,8,old)
 for entry in(0x15065c,0x1506bc):steps+=m.invoke(entry,ROOT)[1]
 first=[m.load(ROOT+0x650,2),m.load(ROOT+0x654,2),m.load(ROOT+0x660,8)]
 steps+=m.invoke(0x1507ec,ROOT)[1]
 expected.append([*derived(m,ROOT),0,*first,m.load(ROOT+0x6a4,2),m.load(ROOT+0x6b0,8)])
 lines.append('D '+' '.join(map(str,(*g,*inc,*clip,w,h,field,old))))
for i in range(120):
 x,y,bias=[rng.randrange(-0x80000000,0x80000000)for _ in range(3)];parent=i%3!=0;callback=i%3!=1
 prior=[rng.randrange(-0x80000000,0x80000000)for _ in range(2)];out=[91,97];m=machine();m.setup(ROOT,VT);m.setup(CHILD,VT,(x,y,0,0,bias),ROOT if parent else 0)
 m.store(VT+0x9c,4,0x700010 if callback else 0);m.store(OUT,4,out[0]);m.store(OUT+4,4,out[1])
 def api(a):
  assert a==0x700010;m.store(m.r[5],4,prior[0]);m.store(m.r[6],4,prior[1])
 m.api=api;steps+=m.invoke(0x14e2d0,CHILD,OUT,OUT+4)[1]
 expected.append([signed(v)for v in m.values(OUT,2)]);lines.append('P '+' '.join(map(str,(x,y,bias,int(parent),int(callback),*prior,*out))))
for w,h,f in((-1,448,0),(640,2049,0),(640,448,2)):
 lines.append(f'B {w} {h} {f}');expected.append([1,1,2,3,4,5])
payload='\n'.join(lines)+'\n';r=subprocess.run([str(HERE/'driver.exe')],input=payload,text=True,capture_output=True,cwd=HERE,env=env,check=True)
actual=[list(map(int,x.split()))for x in r.stdout.splitlines()];assert len(actual)==len(expected)
for i,(a,e)in enumerate(zip(actual,expected)):assert a==e,(i,lines[i],a,e)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(status='passed',original_cases=520,authored_boundary_cases=3,original_instructions=steps,compared_values=sum(map(len,expected)),command=cmd,
 inputs={str(p):sha(p)for p in(HERE/'context.hpp',HERE/'context.cpp',HERE/'driver.cpp',Path(__file__),HERE.parent/'source_evidence.json',HERE.parent/'original.py')},
 limits='Native scalar outputs compare directly to original instructions. Caller owns tree traversal, pointer lifetime, metadata, callback ordering, packet banks, graphics submission and GPU raster behavior.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
