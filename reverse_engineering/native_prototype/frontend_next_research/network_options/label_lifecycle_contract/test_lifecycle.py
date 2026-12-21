"""Whole original Label images/resources against the owned native component."""
from pathlib import Path
import hashlib,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(HERE))
from oracle import Oracle,OBJ,BODY,ELLIPSIS,COPY_BODY,COPY_ELLIPSIS,NODES,text
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bits(f):return struct.unpack('<I',struct.pack('<f',f))[0]
def build():
 out=HERE/'host';out.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
 files=[HERE/'driver.cpp']+[BASE/p for p in ('label_lifecycle_native/label.cpp','label_lifecycle_native/font_measure.cpp','label_backend_contract/native/backend.cpp','callback_lists_native/callbacks.cpp','text_draw_native/draw.cpp','text_layout_native/text.cpp','font_native/font.cpp')]
 cmd=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++',*[str(p)for p in files],'-o',str(out/'driver.exe')]
 r=subprocess.run(cmd,env=env,text=True,capture_output=True);(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode();return out/'driver.exe',env,files
class Case:
 def __init__(self,font,name):self.font=font;self.name=name;self.m=Oracle(font.read_bytes());self.commands=[];self.snapshots=[];self.steps=0;self.config(7);self.word(OBJ+0x984,0);self.word(OBJ+0x988,0);self.word(OBJ+0x980,0);self.word(OBJ+0x9b8,0x3f1930bd);self.word(OBJ+0x9ac,0)
 def raw(self,addr,data):self.commands.append(f'T {addr:x} {data.hex()}');self.m.write(addr,data);return self
 def word(self,addr,w):w&=0xffffffff;self.commands.append(f'W {addr:x} {w:x}');self.m.store(addr,4,w);return self
 def config(self,flags,token=0x81abcdef,fail=0):self.commands.append(f'G {flags:x} {token:x} {fail:x}');self.m.configure(flags,token,fail);return self
 def bound(self,values):self.commands.append('B '+' '.join(f'{v:x}'for v in values));self.m.bounds=values;return self
 def mutation(self,count,addr,word):self.commands.append(f'M {count:x} {addr:x} {word&0xffffffff:x}');self.m.mutation=(count,addr,word&0xffffffff);return self
 def cache(self,scale,effective,spacing,pixel):
  values=[v&0xffffffff for v in(scale,effective,spacing,pixel)];self.commands.append('C '+' '.join(f'{v:x}'for v in values))
  for a,w in zip((0x50288c,text.STATE+0x58,0x502890,text.STATE+0x3c),values):self.m.store(a,4,w)
  return self
 def run(self,entry):self.commands.append(f'R {entry:x}');r=self.m.run_label(entry);self.steps+=r['instructions'];self.snapshots.append(self.m.snapshot());return self
def cases():
 fonts=[BASE/'font_recovery/assets'/n for n in('JAPANESE.PF','EUROPEAN.PF')]
 c=Case(fonts[0],'pre_all_dirty');c.word(OBJ+0x980,NODES[0]).word(OBJ+0x924,BODY).word(OBJ+0x928,ELLIPSIS).run(0x154428);yield c
 for alignment in range(16):
  for length in(0,1,7,15,16,17,31,32,63,127,255):
   c=Case(fonts[alignment%2],f'copy_alignment_{alignment}_length_{length}');c.raw(BODY+alignment,b'X'*length+b'\0').raw(ELLIPSIS+alignment,b'...\0').word(OBJ+0x984,BODY+alignment).word(OBJ+0x988,ELLIPSIS+alignment).run(0x154464);yield c
 for flags in range(8):
  for body,ell in((False,False),(True,False),(False,True),(True,True)):
   if ell and not(flags&4):continue
   for failure in(0,1,2):
    c=Case(fonts[0],f'optional_{flags}_{int(body)}_{int(ell)}_failure{failure}');c.config(flags,fail=failure).raw(BODY,b'body\0').raw(ELLIPSIS,b'...\0').word(OBJ+0x984,BODY if body else 0).word(OBJ+0x988,ELLIPSIS if ell else 0).run(0x154464);yield c
 for i,(event,addr,word)in enumerate(((1,BODY,0x64636261),(1,OBJ+0x984,0),(2,OBJ+0x988,0),(3,OBJ+0x988,BODY+1),(3,OBJ+0x9b8,bits(2)),(3,OBJ+0x9ac,0xffffffff),(4,ELLIPSIS,0x64636261))):
  c=Case(fonts[0],f'live_mutation_{i}');c.raw(BODY,b'body\0').raw(ELLIPSIS,b'...\0').word(OBJ+0x984,BODY).word(OBJ+0x988,ELLIPSIS).mutation(event,addr,word).run(0x154464);yield c
 for left,right in((0,0),(0,-0.0),(1.5,4.25),(4.25,1.5),(-100,101.75),(0,2147483520.0),(0,-2147483648.0)):
  c=Case(fonts[0],f'bounds_{left}_{right}');c.word(OBJ+0x928,ELLIPSIS).bound([bits(9),bits(10),bits(left),bits(right)]).run(0x1544e0);yield c
 for font in fonts:
  for label in(b'Network Settings',b'Add Setting',b'Edit Setting',b'Delete Setting',b'Test Connection ',b''):
   for flags in(15,31):
    c=Case(font,f'font_{font.stem}_{label!r}_{flags}');c.config(flags).raw(BODY,label+b'\0').raw(ELLIPSIS,b'...\0').word(OBJ+0x984,BODY).word(OBJ+0x988,ELLIPSIS).run(0x154464).run(0x15453c);yield c
  c=Case(font,f'missing_collection_{font.stem}');c.config(51).raw(BODY,b'body\0').word(OBJ+0x984,BODY).run(0x154464);yield c
  for spacing in(-33,-17,-1,0,1,17,33):
   for scale in(0,0x80000000,0x3f1930bd,0x3f2e147a,0x3f800000):
    c=Case(font,f'shared_cache_{font.stem}_{spacing}_{scale}');c.config(15).raw(ELLIPSIS,b'A B...\0').word(OBJ+0x928,ELLIPSIS).word(OBJ+0x9ac,spacing).word(OBJ+0x9b8,scale).cache(scale,bits(.68),spacing,spacing>>4).run(0x1544e0);yield c
 for head in(0,NODES[0]):
  for body,ell in((0,0),(BODY,0),(0,ELLIPSIS),(BODY,ELLIPSIS)):
   c=Case(fonts[0],f'destroy_{head}_{body}_{ell}');c.word(OBJ+0x980,head).word(NODES[0],NODES[1]).word(OBJ+0x924,body).word(OBJ+0x928,ell).run(0x15453c);yield c
 for event,addr,word in((1,OBJ+0x924,ELLIPSIS),(1,NODES[0],0),(2,OBJ+0x928,0),(3,OBJ+0x928,COPY_BODY)):
  c=Case(fonts[0],f'destroy_live_{event}_{addr}');c.word(OBJ+0x980,NODES[0]).word(NODES[0],NODES[1]).word(OBJ+0x924,BODY).word(OBJ+0x928,ELLIPSIS).mutation(event,addr,word).run(0x15453c);yield c
def main():
 exe,env,files=build();rows=[];count=steps=words=snapshots=0
 for c in cases():
  r=subprocess.run([str(exe),str(c.font)],input='\n'.join(c.commands)+'\n',text=True,capture_output=True,env=env);r.check_returncode();actual=[[int(v,16)for v in line.split()]for line in r.stdout.splitlines()]
  expected=[[0]+s for s in c.snapshots]
  if actual!=expected:
   (HERE/'host/failure.json').write_text(json.dumps(dict(name=c.name,commands=c.commands,expected=expected,actual=actual),indent=2));raise AssertionError(c.name)
  count+=1;steps+=c.steps;words+=sum(map(len,c.snapshots));snapshots+=len(c.snapshots);rows.append(dict(name=c.name,font=c.font.name,commands=c.commands,output=c.snapshots,instructions=c.steps))
 raw=(json.dumps(rows,separators=(',',':'))+'\n').encode();(HERE/'cases.json').write_bytes(raw)
 pins={str(p):sha(p)for p in files+[Path(__file__),HERE/'oracle.py']};pins.update(c.m.pins)
 for name in('JAPANESE.PF','EUROPEAN.PF'):p=BASE/'font_recovery/assets'/name;pins[str(p)]=sha(p)
 report=dict(status='passed',cases=count,snapshots=snapshots,compared_words=words,compared_bytes=words*4,original_instructions=steps,cases_sha256=hashlib.sha256(raw).hexdigest(),source_pins=pins,scope='Actual original Label hooks, aligned string routines, live resource effects, callback destruction and both real PF measurement/backend paths; modeled allocator/token/info services only in explicitly configured fixture cases. Complete object/copy/node bytes plus shared cache and ordered resource events.')
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'},indent=2))
if __name__=='__main__':main()
