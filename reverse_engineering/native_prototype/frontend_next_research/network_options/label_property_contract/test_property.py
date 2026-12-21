from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
from oracle import Oracle,OBJ,DESIRED,PREVIOUS,base
BODY=base.BODY;ELL=base.ELLIPSIS;OLD_BODY=BODY+256;OLD_ELL=ELL+256
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build():
 compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','');out=HERE/'host';out.mkdir(exist_ok=True)
 files=[HERE/'driver.cpp']+[BASE/n for n in('label_property_native/property.cpp','label_lifecycle_native/label.cpp','label_lifecycle_native/font_measure.cpp','label_backend_contract/native/backend.cpp','callback_lists_native/callbacks.cpp','text_draw_native/draw.cpp','text_layout_native/text.cpp','font_native/font.cpp')]
 cmd=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++',*[str(p)for p in files],'-o',str(out/'driver.exe')];r=subprocess.run(cmd,env=env,text=True,capture_output=True);(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode();return out/'driver.exe',env,files
class Case:
 def __init__(self,font,name):
  self.font=font;self.name=name;self.m=Oracle(font.read_bytes());self.commands=[];self.snapshots=[];self.steps=0;self.config(7)
  for a in(OBJ,DESIRED,PREVIOUS):
   for off in(0x980,0x984,0x988,0x924,0x928,0x9ac):self.word(a+off,0)
   self.word(a+0x9b8,0x3f1930bd)
  self.raw(BODY,b'new body\0').raw(ELL,b'...\0').raw(OLD_BODY,b'old body\0').raw(OLD_ELL,b'old ell\0')
 def word(self,addr,value):value&=0xffffffff;self.commands.append(f'W {addr:x} {value:x}');self.m.store(addr,4,value);return self
 def raw(self,addr,data):self.commands.append(f'T {addr:x} {data.hex()}');self.m.write(addr,data);return self
 def config(self,flags,fail=0):self.commands.append(f'G {flags:x} 81abcdef {fail:x}');self.m.configure(flags,0x81abcdef,fail);return self
 def inherited(self,value):self.commands.append(f'I {value:x}');self.m.inherited_result=value;return self
 def mutation(self,n,addr,w):self.commands.append(f'M {n:x} {addr:x} {w&0xffffffff:x}');self.m.mutation=(n,addr,w&0xffffffff);return self
 def alias(self,desired,previous):self.commands.append(f'A {desired:x} {previous:x}');self.m.desired=desired;self.m.previous=previous;return self
 def run(self):self.commands.append('R 1547b4');snapshot,n=self.m.run_property();self.snapshots.append(snapshot);self.steps+=n;return self
def cases():
 fonts=[BASE/'font_recovery/assets'/f for f in('JAPANESE.PF','EUROPEAN.PF')]
 for mode in range(4):
  for ell in range(4):
   for spacing in(0,-17,33):
    for color in(False,True):
     c=Case(fonts[0],f'changes_{mode}_{ell}_{spacing}_{color}')
     if mode in(1,2):c.word(PREVIOUS+0x984,BODY)
     if mode in(1,3):c.word(DESIRED+0x984,BODY)
     if ell in(1,2):c.word(PREVIOUS+0x988,ELL)
     if ell in(1,3):c.word(DESIRED+0x988,ELL)
     c.word(OBJ+0x924,OLD_BODY).word(OBJ+0x928,OLD_ELL).word(DESIRED+0x9ac,spacing)
     if color:c.word(DESIRED+0x9c0,0x01020304).word(DESIRED+0x9cc,0x8090a0b0)
     c.run();yield c
 for result in(0,1,0xffffffff,0x8000000000000000,0xffffffffffffffff,0x123456789abcdef0):
  c=Case(fonts[0],f'full64_inherited_{result}');c.inherited(result).run();yield c
 for a in range(16):
  c=Case(fonts[a%2],f'length_alignment_{a}');c.raw(BODY+a,b'long string'*11+b'\0').raw(ELL+a,b'...\0').word(DESIRED+0x984,BODY+a).word(DESIRED+0x988,ELL+a).run();yield c
 for oldbody,oldell in((0,0),(OLD_BODY,0),(0,OLD_ELL),(OLD_BODY,OLD_ELL)):
  for failure in(1,2):
   c=Case(fonts[0],f'alloc_fail_{oldbody}_{oldell}_{failure}');c.config(7,fail=failure).word(OBJ+0x924,oldbody).word(OBJ+0x928,oldell).word(DESIRED+0x984,BODY).word(DESIRED+0x988,ELL).word(DESIRED+0x9ac,17).run();yield c
 # Each later input is read after earlier live resource callbacks.
 for i,(event,addr,w)in enumerate(((1,DESIRED+0x984,BODY+1),(1,PREVIOUS+0x984,BODY),(2,DESIRED+0x984,BODY+2),(2,DESIRED+0x988,0),(3,BODY,0x64636261),(3,DESIRED+0x988,BODY+1),(4,DESIRED+0x988,ELL+1),(5,DESIRED+0x9ac,0xfffffff1),(6,DESIRED+0x9c0,0x89abcdef),(6,PREVIOUS+0x9ac,33))):
  c=Case(fonts[0],f'live_callback_{i}');c.word(OBJ+0x924,OLD_BODY).word(OBJ+0x928,OLD_ELL).word(DESIRED+0x984,BODY).word(DESIRED+0x988,ELL).word(DESIRED+0x9ac,33).mutation(event,addr,w).run();yield c
 for font in fonts:
  for raw in(b'Network Settings',b'Add Setting',b'Edit Setting',b'Delete Setting',b'Test Connection ',b''):
   for spacing in(-33,-1,0,17,33):
    c=Case(font,f'actual_font_{font.stem}_{raw!r}_{spacing}');c.config(15).raw(BODY,raw+b'\0').word(OBJ+0x924,OLD_BODY).word(OBJ+0x928,OLD_ELL).word(DESIRED+0x984,BODY).word(DESIRED+0x988,ELL).word(DESIRED+0x9ac,spacing).run();yield c
 for wanted,previous in((OBJ,PREVIOUS),(DESIRED,OBJ),(OBJ,OBJ),(DESIRED,DESIRED),(PREVIOUS,DESIRED)):
  c=Case(fonts[0],f'aliased_images_{wanted}_{previous}');c.alias(wanted,previous).word(wanted+0x984,BODY).word(wanted+0x988,ELL).word(wanted+0x9ac,17).word(wanted+0x9c4,0xaabbccdd).run();yield c
 c=Case(fonts[0],'allocator_reuses_freed_body');c.word(OBJ+0x924,base.COPY_BODY).word(DESIRED+0x984,BODY).run().run().run();yield c
def main():
 exe,env,files=build();rows=[];steps=words=count=snapshots=0
 for c in cases():
  r=subprocess.run([str(exe),str(c.font)],input='\n'.join(c.commands)+'\n',text=True,capture_output=True,env=env);r.check_returncode();actual=[[int(w,16)for w in line.split()]for line in r.stdout.splitlines()];expected=[[0]+s for s in c.snapshots]
  if actual!=expected:
   (HERE/'host/failure.json').write_text(json.dumps(dict(name=c.name,commands=c.commands,actual=actual,expected=expected),indent=2));raise AssertionError(c.name)
  rows.append(dict(name=c.name,font=c.font.name,commands=c.commands,output=c.snapshots,instructions=c.steps));count+=1;steps+=c.steps;words+=sum(map(len,c.snapshots));snapshots+=len(c.snapshots)
 raw=(json.dumps(rows,separators=(',',':'))+'\n').encode();(HERE/'cases.json').write_bytes(raw)
 pins={str(p):sha(p)for p in files+[Path(__file__),HERE/'oracle.py',HERE/'generate_driver.py']};pins.update(c.m.pins)
 report=dict(status='passed',cases=count,snapshots=snapshots,compared_words=words,compared_bytes=words*4,original_instructions=steps,cases_sha256=hashlib.sha256(raw).hexdigest(),source_pins=pins,scope='Original1547b4 and actual string allocation/copy/ellipsis comparison paths. Inherited primitive update remains an explicit service with full64 result. All three object images, resource bytes/cache and ordered events compared; no framebuffer claim.')
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'},indent=2))
if __name__=='__main__':main()
