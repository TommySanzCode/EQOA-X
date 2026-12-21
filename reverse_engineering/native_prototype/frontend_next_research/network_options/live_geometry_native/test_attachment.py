"""Actual native Children insertion plus live inherited attachment coordinator."""
from pathlib import Path
import json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
import source,test_original as core
HERE=Path(__file__).resolve().parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True);OUT=core.SIZE+400
def cases():
 out=[]
 for i in range(160):
  d=core.initial(i+5000);mode=i%6;entry=0x150bf0;p=0x12000;child=0x10000
  # Three relevant live classes: plain child, composite child, post-callback child.
  for c in(0x30400,0x30600,0x30800):
   core.put(d,c+0x6c,1);core.put(d,c+0xec,0x703000);core.put(d,c+0xdc,0x703010 if c!=0x30800 else 0x703008);core.put(d,c+0xe0,0x703014 if c!=0x30800 else 0x70300c)
  core.put(d,0x30800,0x30400);core.put(d,0x30400+0x128,0x703004);core.put(d,0x30400+0x120,0x703018)
  if i%2:core.put(d,child+0x4c,0x30600)
  if i%7==0:core.put(d,0x30400+0x6c,0)
  if i%7==1:core.put(d,0x30400+0xec,0)
  if i%7==2:core.put(d,0x30400+0xdc,0)
  if i%7==3:core.put(d,0x30400+0xe0,0)
  if i%7==4:core.put(d,0x149d0+0xfd0,100)
  sentinel=p+0x840
  for off,v in((0,0),(8,sentinel),(12,sentinel),(16,0),(20,0)):core.put(d,sentinel+off,v)
  if i>=120:
   entry=0x150ae4 if i%2 else 0x150ad0;mode=i%7
   core.put(d,0x1104c,0x30400);core.put(d,0x11050,p);core.put(d,0x11054,0)
   for node,next,prev,ch in ((0x18000,0x18020,sentinel,child),(0x18020,sentinel,0x18000,0x11000)):
    for off,v in((0,1),(8,next),(12,prev),(16,ch)):core.put(d,node+off,v)
   core.put(d,sentinel+8,0x18000);core.put(d,sentinel+12,0x18020);core.put(d,sentinel+20,2)
  elif i>=90:
   entry=[0x150c98,0x14d160,0x14d208,0x14d734,0x14d73c][i%5]
   if entry in(0x14d160,0x14d208):p=child
  elif i>=60:
   entry=0x150ae4 if i%2 else 0x150ad0
   for off,v in((0,1),(8,sentinel),(12,sentinel),(16,child)):core.put(d,0x18000+off,v)
   core.put(d,sentinel+8,0x18000);core.put(d,sentinel+12,0x18000);core.put(d,sentinel+20,1)
   if i%5==0:core.put(d,sentinel+20,0)
  out.append((f'attach_{i}',entry,p,child,0,d,mode))
 return out
def original(c,words):
 label,entry,obj,a,b,data,mode=c;m=source.integer.Machine(words)
 for address,n in((0x10000,0xa000),(0x30000,0x1000),(0x502e00,0x100)):
  for i,v in enumerate(data[core.offset(address):core.offset(address)+n]):m.memory[address+i]=v
 traces=[]
 def api(pc):
  count={0x11b6f0:0,0x703000:4,0x703004:1,0x703008:0,0x70300c:0,0x703010:0,0x703014:0,0x703018:1}[pc]
  obj=m.r[4]&0xffffffff;args=[v&0xffffffff for v in m.r[5:5+count]]
  traces.append([pc,obj,count]+args+[0]*(4-count)+[m.load(x,4)for x in(0x1004c,0x10098,0x502efc,0x12854,0x12054)])
  if pc==0x11b6f0:m.r[2]=0 if mode==5 else 0x18000;return
  if mode==2 and pc in(0x703000,0x703004):m.store((args[0]if pc==0x703004 else obj)+0x4c,4,0x30800)
  if mode==3 and pc in(0x703008,0x703010):m.store(obj+0x4c,4,0x30800);m.store(0x502efc,4,0xfefefefe)
  if mode==4 and pc in(0x70300c,0x703014):m.store(0x12054,4,0x16000)
  if mode==6 and pc in(0x703000,0x703004):m.store(0x18008,4,0x12840)
  m.r[2]=0xa5a5a5a5
 m.api=api;_,steps=m.invoke(entry,obj,a,b)
 images=b''.join(bytes(m.memory[address+i]for i in range(n))for address,n in((0x10000,0xa000),(0x30000,0x1000),(0x502e00,0x100)))
 assert len(traces)<=8
 output=struct.pack('<4I',0,0,len(traces),0)+b''.join(struct.pack('<12I',*t)for t in traces)+bytes((8-len(traces))*48)+images
 return output,steps
def main():
 words,pins=source.program();(HERE/'source_evidence.json').write_text(json.dumps(pins,indent=2)+'\n');allcases=cases();expected=[];steps=0;inputs=[]
 for c in allcases:
  output,n=original(c,words);expected.append(output);steps+=n;_,e,o,a,b,d,m=c;inputs.append(struct.pack('<5I',e,o,a,b,m)+d)
 (HOST/'attachment_inputs.bin').write_bytes(b''.join(inputs));(HOST/'attachment_expected.bin').write_bytes(b''.join(expected))
 env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
 links=HERE.parent/'hierarchy_links_native/links.cpp'
 r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',str(HERE/'geometry.cpp'),str(HERE/'attachment_bridge.cpp'),str(links),'-o',str(HOST/'attachment.exe')],capture_output=True,text=True,env=env)
 (HOST/'attachment_compile.log').write_text(r.stdout+r.stderr);r.check_returncode();subprocess.run([str(HOST/'attachment.exe'),str(HOST/'attachment_inputs.bin'),str(HOST/'attachment_actual.bin')],check=True,env=env)
 actual=(HOST/'attachment_actual.bin').read_bytes();assert len(actual)==len(allcases)*OUT
 for i,c in enumerate(allcases):
  got=actual[i*OUT:(i+1)*OUT]
  if got!=expected[i]:
   (HOST/'attachment_failure_actual.bin').write_bytes(got);(HOST/'attachment_failure_expected.bin').write_bytes(expected[i]);offsets=[k for k,(a,b)in enumerate(zip(got,expected[i]))if a!=b]
   (HOST/'attachment_failure.json').write_text(json.dumps(dict(index=i,label=c[0],offsets=offsets[:64]),indent=2));raise AssertionError((c[0],offsets[:24]))
 paths=[HERE/'geometry.hpp',HERE/'geometry.cpp',HERE/'attachment_bridge.cpp',Path(__file__),HERE/'source.py',HERE/'source_evidence.json',links,links.with_suffix('.hpp'),HOST/'attachment_inputs.bin',HOST/'attachment_expected.bin']
 report=dict(status='passed',cases=len(allcases),original_words=len(words),original_instructions=steps,compared_bytes=len(actual),observed_callbacks=sum(struct.unpack_from('<I',v,8)[0]for v in expected),actual_native_child_list_owner=True,scope='Original attachment, child-context routing and real redraw queue; native Children insertion executes. External context/dc/e0/detach virtual services are explicit authored callbacks including class/global/cache mutation. Not a complete layout or rendered scene.',inputs={str(p):source.sha(p)for p in paths})
 (HERE/'attachment_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'},indent=2))
if __name__=='__main__':main()
