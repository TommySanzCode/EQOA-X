"""Full live object/class/global bytes plus callback observations vs original words."""
from pathlib import Path
import hashlib,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
import source
HERE=Path(__file__).resolve().parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
SIZE=0xb100;OUT=SIZE+64
def offset(a):return a-0x502e00+0xb000 if a>=0x502e00 else a-0x30000+0xa000 if a>=0x30000 else a-0x10000
def put(data,a,v):struct.pack_into('<I',data,offset(a),v&0xffffffff)
def get(data,a):return struct.unpack_from('<I',data,offset(a))[0]
def initial(seed):
 r=random.Random(seed);data=bytearray(r.randbytes(SIZE))
 for c,p in ((0x30000,0),(0x30200,0x30000),(0x30400,0),(0x30600,0x30200)):
  put(data,c,p);put(data,c+0xd0,0);put(data,c+0xd4,0)
 for o,c,p in ((0x10000,0x30400,0x12000),(0x12000,0x30400,0x14000),(0x14000,0x30600,0),(0x16000,0x30600,0)):
  put(data,o+0x4c,c);put(data,o+0x50,p);put(data,o+0x54,0)
 for o in (0x14000,0x16000):
  q=o+0x9d0;put(data,q+0xfcc,seed%100);put(data,q+0xfd0,seed%100)
 put(data,0x502ee8,0x30000);put(data,0x502ed4,0x30200);put(data,0x502efc,r.getrandbits(32))
 return data
def cases():
 out=[]
 def add(label,entry,obj,a,b,data,mode=0):out.append((label,entry,obj,a&0xffffffff,b&0xffffffff,data,mode))
 values=[0,1,16,511,0x7fffffff,0x80000000,0xffffffff,0xfffffff0]
 for i in range(192):
  d=initial(i);entry=(0x14e194,0x14e218,0x14e390)[i%3];a=values[(i//3)%8];b=values[(i//24)%8]
  mode=i%5
  if mode:put(d,0x30400+0xd0,0x700000);put(d,0x30400+0xd4,0x700004)
  if i%7==0:put(d,0x10050,0)
  if i%7==1:put(d,0x10054,0x16000)
  if i%7==2:put(d,0x1404c,0x30000)
  if i%7==3:put(d,0x14000+0x9d0+0xfd0,100)
  if i%7==4:
   off=0x5a0 if entry==0x14e194 else 0x5ac;put(d,0x10000+off,a);put(d,0x10000+off+4,b)
  add('setter_'+str(i),entry,0x10000,a,b,d,mode)
 for i in range(80):
  d=initial(i+900);entry=(0x14cfe4,0x152360)[i%2]
  if i%5==0:put(d,0x12054,0x16000)
  if i%5==1:put(d,0x1404c,0x30400)
  if i%5==2:put(d,0x10054,0x12000)
  if i%5==3:put(d,0x1404c,0x30000)
  if i%5==4:put(d,0x10050,0)
  add('root_'+str(i),entry,0x10000,0,0,d)
 for i in range(84):
  d=initial(i+300);q=0x149d0;entry=(0x151ee8,0x1516ac)[i%2]
  put(d,q+0xfd0,[0,1,99,100,101,0x7fffffff][i%6]);put(d,q+0xfcc,[0,1,98,99][i%4]);put(d,0x502efc,values[i%8])
  add('queue_'+str(i),entry,q,0x12345678,0,d)
 for i in range(24):
  d=initial(i);add('member_'+str(i),0x14b164,[0x10000,0x14000][i%2],[0,0x30000,0x30200,0x30400,0x30600,0x30800][i%6],0,d)
 for i,entry in enumerate((0x14ebb0,0x14ebbc,0x14d18c,0x14d1b8)):
  for mode in (0,1,2,3,4):
   d=initial(i+mode);put(d,0x30400+0xd0,0x700000 if mode else 0);put(d,0x30400+0xd4,0x700004 if mode else 0)
   add('direct_'+str(i)+'_'+str(mode),entry,0x12000,0x10000,0,d,mode)
 return out
def original(case,words):
 label,entry,obj,a,b,data,mode=case;m=source.integer.Machine(words)
 for address,n in ((0x10000,0xa000),(0x30000,0x1000),(0x502e00,0x100)):
  start=offset(address)
  for i,v in enumerate(data[start:start+n]):m.memory[address+i]=v
 trace=[0]*13;calls=0
 def api(pc):
  nonlocal calls,trace
  assert pc in (0x700000,0x700004),(label,hex(pc))
  parent,child=[v&0xffffffff for v in m.r[4:6]];calls+=1
  trace=[pc,parent,child]+[m.load(child+k,4)for k in(0x5a0,0x5a4,0x5ac,0x5b0,0x5d4,0x98,0x54)]+[m.load(0x502efc,4),m.load(parent+0x4c,4),m.load(child+0x50,4)]
  if mode==2:m.store(child+0x5a4,4,0xfffffedc);m.store(0x502efc,4,0x87654321)
  if mode==3:m.store(child+0x50,4,0x16000);m.store(child+0x54,4,0);m.store(0x502efc,4,0xffffffff)
  if mode==4:m.store(child+0x54,4,0x16000)
  m.r[2]=0xa5a5a5a5
 m.api=api
 sx=lambda v:source.integer.signed(v,32)&source.integer.MASK
 value,steps=m.invoke(entry,sx(obj),sx(a),sx(b))
 if entry not in (0x14b164,0x14cfe4,0x151ee8):value=0
 images=b''.join(bytes(m.memory[address+i]for i in range(n))for address,n in((0x10000,0xa000),(0x30000,0x1000),(0x502e00,0x100)))
 return struct.pack('<16I',0,value&0xffffffff,calls,*trace)+images,steps
def main():
 words,pins=source.program();(HERE/'source_evidence.json').write_text(json.dumps(pins,indent=2)+'\n')
 allcases=cases();inputs=[];expected=[];steps=0
 for c in allcases:
  value,n=original(c,words);expected.append(value);steps+=n;_,e,o,a,b,d,m=c;inputs.append(struct.pack('<5I',e,o,a,b,m)+d)
 (HOST/'inputs.bin').write_bytes(b''.join(inputs));(HOST/'expected.bin').write_bytes(b''.join(expected))
 command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',str(HERE/'geometry.cpp'),str(HERE/'bridge.cpp'),'-o',str(HOST/'geometry.exe')]
 env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
 r=subprocess.run(command,capture_output=True,text=True,env=env);(HOST/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 subprocess.run([str(HOST/'geometry.exe'),str(HOST/'inputs.bin'),str(HOST/'actual.bin')],check=True,env=env)
 actual=(HOST/'actual.bin').read_bytes();assert len(actual)==len(allcases)*OUT
 for i,c in enumerate(allcases):
  got=actual[i*OUT:(i+1)*OUT]
  if got!=expected[i]:
   (HOST/'first_failure_actual.bin').write_bytes(got);(HOST/'first_failure_expected.bin').write_bytes(expected[i])
   offsets=[k for k,(a,b)in enumerate(zip(got,expected[i]))if a!=b]
   (HOST/'first_failure.json').write_text(json.dumps(dict(index=i,label=c[0],offsets=offsets[:64]),indent=2));raise AssertionError((c[0],offsets[:20]))
 report=dict(status='passed',cases=len(allcases),source_words=len(words),original_instructions=steps,compared_bytes=len(actual),callbacks=sum(struct.unpack_from('<I',v,8)[0]for v in expected),scope='Live Core setters/root-cache/class-ancestry/redraw queue. Parent callbacks are explicit authored services, including live mutation. No Composite attachment/layout, PS2 execution or menu parity.',inputs={str(p):source.sha(p)for p in (HERE/'geometry.hpp',HERE/'geometry.cpp',HERE/'bridge.cpp',Path(__file__),HERE/'source.py',HERE/'source_evidence.json',HOST/'inputs.bin',HOST/'expected.bin')})
 (HOST/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'},indent=2))
if __name__=='__main__':main()
