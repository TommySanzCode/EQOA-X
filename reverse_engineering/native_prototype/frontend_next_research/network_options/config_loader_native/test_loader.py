"""Full original load/read-selector/tokenizer effects versus native component."""
from pathlib import Path
import hashlib,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;ENV=dict(os.environ);ENV['PATH']='C:/msys64/mingw64/bin'+os.pathsep+ENV.get('PATH','')
MAGIC=b'# <Sony Computer Entertainment Inc.>'
rng=random.Random(0x642c6378)
def fixture(data=b'',kind=0,callback=0x5c4c,argument=0,read=None,debug=0,bypass=0,plain=0,resolved=0x531000,flags=0,fail=0):
 env=bytearray(rng.randbytes(0x870));struct.pack_into('<I',env,0,0 if flags&8 else 0x532000);struct.pack_into('<7I',env,0x20,bypass,plain,debug,0xffffffff,0x11223344,0xfffffffe,0xabcdef00);struct.pack_into('<I',env,0x3c,0xfffffffe)
 h=[kind,callback,argument,(len(data) if read is None else read)&0xffffffff,len(data),fail,flags,resolved]
 return h,bytes(env),data
def run(cases):
 data=b''.join(struct.pack('<8I',*h)+e+d for h,e,d in cases)
 p=subprocess.run([str(HERE/'host.exe')],input=data,env=ENV,capture_output=True,timeout=30);assert p.returncode==0,(p.returncode,p.stderr)
 out=[];at=0
 for _ in cases:
  h=struct.unpack_from('<15I',p.stdout,at);at+=60;e=p.stdout[at:at+0x870];at+=0x870;events=[]
  for _ in range(h[4]):events.append(list(struct.unpack_from('<4I',p.stdout,at)));at+=16
  out.append({'header':h,'env':e,'events':events})
 assert at==len(p.stdout);return out
def main():
 p=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','loader.cpp','host.cpp','-o','host.exe'],cwd=HERE,env=ENV,capture_output=True,text=True,timeout=60)
 (HERE/'host_compile.log').write_text(p.stdout+p.stderr);p.check_returncode();program=oracle.program();cases=[]
 for attachment in [0,1]:
  for plain in [0,1,0xffffffff]:
   for result in [0,1,36,-1,-13,-18,-2147483648]:cases.append(fixture(kind=1,callback=attachment,plain=plain,read=result))
 for callback in [0x5c4c,0x5dd0,0x5ff8,0x7f0000]:
  for plain in [0,1]:
   for debug in [0,1]:
    cases.append(fixture(MAGIC+b'\nname value\n',callback=callback,plain=plain,debug=debug,argument=0xffffffff))
    cases.append(fixture(callback=callback,plain=plain,debug=debug,resolved=0,flags=4|8))
    for read in [-1,-13,-18]:cases.append(fixture(callback=callback,plain=plain,debug=debug,read=read))
 for length in [0,1,35,36,37,100]:
  for bypass in [0,1]:cases.append(fixture(bytes([0xff])*length,bypass=bypass))
 for byte in range(256):cases.append(fixture(bytes([byte])+MAGIC[1:]))
 lines=[b'',MAGIC,MAGIC+b'\n',b'a b',b'a\nb\n',b'a\rb\r\n',b'a\r\nb\r',b'a\\\nb\n',b'\\\n',b'a\\\n\\\nb c',b'\n\n',b'a\0hidden\n',b'a\\\r\nb',b'a'*1023,b'a'*1024+b'\nnext',b'a'*1022+b'\\ignored\nnext',b'a'*1023+b'\\\nnext',b'a '*20,b'"a b" c#drop',b'a\\\n b\\\n c',b'\xff\x80\tname value\n']
 for data in lines:
  for argument in [0,1,0x7fffffff,0xffffffff]:cases.append(fixture(data,bypass=1,argument=argument))
 for _ in range(128):
  atoms=[b'a',b' ',b'\t',b'\r',b'\n',b'\\',b'"',b'#',b'\0',b'\xff']
  data=b''.join(rng.choice(atoms) for _ in range(rng.randrange(1,200)))
  cases.append(fixture(data,bypass=1,argument=rng.getrandbits(32)))
 records=[];steps=0;compared=0
 def compare(c,n,label):
  nonlocal steps,compared
  h,e,d=c;o=oracle.execute(h,e,d,program);nh=n['header']
  assert n['env']==o['env'],(label,h,d,'environment',next(i for i,(a,b) in enumerate(zip(n['env'],o['env'])) if a!=b))
  assert n['events']==o['events'],(label,h,d,'events',n['events'],o['events'])
  assert nh[2:4]==(o['classes'],o['digest']) and nh[5]==o['saved_lock'] and nh[6]==o['statements'],(label,h,d,nh,o)
  assert (nh[0]!=0)==o['stopped'],(label,h,d,nh,o)
  if not o['stopped']:assert nh[1]==o['returned'],(label,h,d,nh,o['returned'])
  steps+=o['instructions'];compared+=0x870+len(n['events'])*16+24
  digest=hashlib.sha256(n['env']+b''.join(struct.pack('<4I',*x) for x in n['events'])).hexdigest()
  records.append({'kind':label,'header':h,'input_sha256':hashlib.sha256(e+d).hexdigest(),'output_sha256':digest,'original_instructions':o['instructions'],'events':len(n['events'])})
 outputs=run(cases)
 for c,n in zip(cases,outputs):compare(c,n,'complete_original_path')
 faults=[]
 for seed in [fixture(MAGIC+b'\na b\nc d\n',debug=1,argument=1),fixture(b'bad\x00magic',debug=1),fixture(read=-13,debug=1)]:
  for at in range(1,len(run([seed])[0]['events'])+1):
   h,e,d=seed;h=h.copy();h[5]=at;faults.append((h,e,d))
 for flags in [128,256]:faults.append(fixture(b'name value\n',bypass=1,flags=flags))
 for c,n in zip(faults,run(faults)):compare(c,n,'original_prefix_at_native_service_boundary')
 boundaries=[]
 def boundary(c,check):
  n=run([c])[0];assert check(n),(c,n);boundaries.append({'header':c[0],'result_header':n['header'],'events':n['events']})
 for flags in [16,32,64]:boundary(fixture(b'a b\n',bypass=1,flags=flags),lambda n:n['header'][0]==6 and n['header'][8]==1)
 boundary(fixture(b'a b\n',bypass=1,flags=2),lambda n:n['header'][0]==2)
 boundary(fixture(debug=1,flags=512),lambda n:n['header'][0]==5 and not n['events'])
 # Native boundary cleanup preserves the original operation failure and releases once.
 for flags in [16,32,64,128,256]:boundary(fixture(b'a b\n',bypass=1,flags=flags|1),lambda n:n['header'][0] in [6,7] and n['header'][8]==0 and n['header'][9]==1 and [e[0] for e in n['events'][-3:]]==[4,5,6])
 seed=fixture(b'a b\n',bypass=1);baseline=run([seed])[0]
 for i in range(len(baseline['events'])-2,len(baseline['events'])+1):
  h,e,d=seed;h=h.copy();h[5]=i;h[6]=1
  boundary((h,e,d),lambda n,i=i:n['header'][0]==0 and n['header'][9]==1 and n['events'][:i]+n['events'][i+1:]==baseline['events'])
 pins=dict(program[2]);pins.update({str(HERE/n):hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in ['loader.hpp','loader.cpp','host.cpp','source_oracle.py','test_loader.py']});pins[str(HERE.parent/'config_parser_native/parser.hpp')]=hashlib.sha256((HERE.parent/'config_parser_native/parser.hpp').read_bytes()).hexdigest()
 report={'status':'passed','original_cases':len(records),'native_boundary_cases':len(boundaries),'original_instructions':steps,'compared_bytes':compared,'source_pins':pins,'records':records,'native_boundaries':boundaries,'scope':'Original NETCNF 642c/6378 plus actual 6114 tokenizer against complete environment and ordered service fixtures. File resolution/read/identity/classification/grammar/diagnostic/acquire/free/release remain explicit; no actual profile/network success.'}
 (HERE/'verification.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k not in ['records','native_boundaries','source_pins']},indent=2))
if __name__=='__main__':main()
