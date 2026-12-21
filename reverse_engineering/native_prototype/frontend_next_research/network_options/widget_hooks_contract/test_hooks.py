from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
from oracle import Oracle,OBJ,SIZE,CLASSES,METHODS,WIDTH,HEIGHT,base
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build():
 compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','');out=HERE/'host';out.mkdir(exist_ok=True)
 files=[HERE/'driver.cpp',BASE/'widget_hooks_native/hooks.cpp',BASE/'callback_lists_native/callbacks.cpp'];cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++',*[str(p)for p in files],'-o',str(out/'driver.exe')]
 r=subprocess.run(cmd,env=env,text=True,capture_output=True);(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode();return out/'driver.exe',env,files
class Case:
 def __init__(self,name):self.name=name;self.m=Oracle();self.commands=[];self.expected=[];self.instructions=0
 def word(self,at,value):value&=0xffffffff;self.commands.append(f'W {at} {value}');self.m.store(at,4,value);return self
 def mutation(self,n,at,value):value&=0xffffffff;self.commands.append(f'M {n} {at} {value}');self.m.mutation=(n,at,value);return self
 def run(self,entry):self.commands.append(f'R {entry}');output,n=self.m.run_hook(entry);self.expected.append([0]+output);self.instructions+=n;return self
def cases():
 for entry in(0x14d344,0x161d94):
  for fill in(0,0xffffffff,0x80000000,0x12345678):
   c=Case(f'pre_{entry}_{fill}')
   for i in range(14):c.word(OBJ+0x568+i*4,fill+i)
   c.word(OBJ+0x918,fill).run(entry);yield c
 for width,height in((0,0),(640,448),(720,480),(640,512),(1,1),(0xffffffff,0xffffffff),(0x80000000,0x7fffffff),(0x10000001,0x20000003)):
  for klass in CLASSES:
   c=Case(f'composite_{width}_{height}_{klass}');c.word(WIDTH,width).word(HEIGHT,height).word(OBJ+0x4c,klass).run(0x14fc5c);yield c
 for i,(event,at,value)in enumerate(((1,WIDTH,720),(1,HEIGHT,576),(1,OBJ+0x4c,CLASSES[1]),(1,OBJ+0x848,0xffffffff),(2,OBJ+0x4c,CLASSES[1]),(2,CLASSES[0]+0x12c,METHODS[3]),(2,OBJ+0x814,0x7f801234),(3,OBJ+0x864,0xff00ff00))):
  c=Case(f'live_composite_{i}');c.mutation(event,at,value).run(0x14fc5c);yield c
 for count in range(7):
  for disabled in(False,True):
   c=Case(f'final_{count}_{disabled}');c.word(OBJ+0x568,base.IDS[0]if count else 0)
   for i in range(count):
    c.word(base.IDS[i],base.IDS[i+1]if i+1<count else 0).word(base.IDS[i]+8,0x81000000+i).word(base.IDS[i]+12,0xabcdef00+i).word(base.IDS[i]+16,0 if disabled and i%2==0 else base.FUNCTION+4*i)
   c.run(0x14d36c);yield c
 for i,(event,at,value)in enumerate(((1,base.IDS[0],0),(1,base.IDS[0],base.IDS[2]),(1,base.IDS[1]+16,0),(1,base.IDS[1]+12,0x12345678),(1,OBJ+0x568,base.IDS[2]))):
  c=Case(f'live_callbacks_{i}');c.word(OBJ+0x568,base.IDS[0])
  for j in range(3):c.word(base.IDS[j],base.IDS[j+1]if j<2 else 0).word(base.IDS[j]+16,base.FUNCTION+4*j)
  c.mutation(event,at,value).run(0x14d36c);yield c
 c=Case('pre_final_composite_sequence');c.run(0x14d344).run(0x14d36c).run(0x14fc5c).run(0x14fc5c);yield c
def main():
 exe,env,files=build();rows=[];steps=words=states=0
 for c in cases():
  r=subprocess.run([str(exe)],input='\n'.join(c.commands)+'\n',text=True,capture_output=True,env=env);r.check_returncode();actual=[[int(x)for x in line.split()]for line in r.stdout.splitlines()]
  if actual!=c.expected:
   (HERE/'host/failure.json').write_text(json.dumps(dict(name=c.name,commands=c.commands,actual=actual,expected=c.expected),indent=2));raise AssertionError(c.name)
  rows.append(dict(name=c.name,commands=c.commands,output=c.expected,instructions=c.instructions));steps+=c.instructions;words+=sum(len(r)-1 for r in c.expected);states+=len(c.expected)
 raw=(json.dumps(rows,separators=(',',':'))+'\n').encode();(HERE/'cases.json').write_bytes(raw);pins={str(p):sha(p)for p in files+[Path(__file__),HERE/'oracle.py']};pins.update(c.m.pins)
 report=dict(status='passed',cases=len(rows),states=states,compared_words=words,compared_bytes=words*4,original_instructions=steps,cases_sha256=hashlib.sha256(raw).hexdigest(),source_pins=pins,scope='Actual Core/Button pre and Core final callback-list words, Composite scalar initialization and sentinel. Composite packet body and two concrete class method bodies remain explicit live services. Complete object/class/node images and ordered callbacks compared.')
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'},indent=2))
if __name__=='__main__':main()
