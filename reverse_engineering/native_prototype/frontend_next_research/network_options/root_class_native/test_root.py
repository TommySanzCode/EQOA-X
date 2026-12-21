"""Complete root images versus original lifecycle, packet and lookup words."""
from pathlib import Path
import csv,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host_root';HOST.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('root_lifecycle_original',BASE/'widget_packets_contract/original.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
OBJ=0x2100000;IMAGE=0x6900
class Oracle(source.Oracle):
 def __init__(self,context,poison):
  super().__init__(context,poison);self.heads=[];self.mode=0;self.object=OBJ
  for row in csv.DictReader((HERE/'export_constructor/instructions.tsv').open(),delimiter='\t'):
   a=int(row['address'],16);raw=bytes.fromhex(row['bytes']);assert source.get(self.data,a,4)==raw;self.words[a]=int.from_bytes(raw,'little')
 def service(self,a):
  if a==0x151464:
   self.heads.append(self.r[4]&0xffffffff)
   if self.mode==1 and len(self.heads)==1:self.store(self.object+0x9b0,4,0x3123456)
  else:super().service(a)
def build():
 compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
 command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static',str(HERE/'root.cpp'),str(HERE/'root_bridge.cpp'),str(BASE/'live_geometry_native/geometry.cpp'),'-o',str(HOST/'root.exe')]
 r=subprocess.run(command,env=env,text=True,capture_output=True);(HOST/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
def put(b,off,v):struct.pack_into('<I',b,off,v&0xffffffff)
def main():
 build();rng=random.Random(0x151f5c);cases=[];steps=0
 with (HOST/'inputs.bin').open('wb')as inputs,(HOST/'expected.bin').open('wb')as expected:
  for context in(0,1):
   m=Oracle(context,0xc7);m.write(OBJ,bytes(0x19c0));m.invoke(0x14d998,OBJ);index=m.bytes(source.INDEX,208);assert m.load(source.TABLE,4)==source.INDEX
   for entry in(0x14f314,0x14f33c,0x14f3b4,0x14f934,0x151584,0x151f5c):
    for n in range(24):
     raw=bytearray(rng.randbytes(0x6000)+source.get(m.data,0x1c2800,0x800)+rng.randbytes(0x100));obj=OBJ
     for k in range(3):
      off=k*0x2000;put(raw,off+0x4c,0x1c2a20);put(raw,off+0x50,0);put(raw,off+0x54,0)
     route=n%6
     if route==1:put(raw,0x50,OBJ+0x2000)
     if route==2:put(raw,0x50,OBJ+0x2000);put(raw,0x2050,OBJ+0x4000)
     if route==3:put(raw,0x54,OBJ+0x4000)
     if route==4:put(raw,0x4c,0x1c28b0)
     if route==5:put(raw,0x54,OBJ+0x4000);put(raw,0x404c,0x1c28b0)
     put(raw,0x68d4,0x1c2a20);put(raw,0x68e8,0x1c2bb0)
     put(raw,0x9ac,0 if n%3==0 else 0x3100000);put(raw,0x9b0,0 if n%4==0 else 0x3100010)
     arg=obj+0x9d0 if entry==0x151584 else obj;mode=n%2
     inputs.write(struct.pack('<4I',entry,arg,mode,source.INDEX)+index+raw)
     m.write(OBJ,raw[:0x6000]);m.write(0x1c2800,raw[0x6000:0x6800]);m.write(0x502e00,raw[0x6800:]);m.write(source.INDEX,index);m.store(source.TABLE,4,source.INDEX)
     m.heads=[];m.mode=mode;m.object=obj;_,count=m.invoke(entry,arg);steps+=count
     result=m.bytes(OBJ,0x6000)+m.bytes(0x1c2800,0x800)+m.bytes(0x502e00,0x100)
     expected.write(struct.pack('<6I',0,0,0,len(m.heads),*(m.heads+[0,0])[:2])+m.bytes(source.INDEX,208)+result)
     cases.append(dict(entry=hex(entry),context=context,index=n,route=route,mode=mode,instructions=count,heads=m.heads))
 subprocess.run([str(HOST/'root.exe'),str(HOST/'inputs.bin'),str(HOST/'actual.bin')],check=True)
 actual=(HOST/'actual.bin').read_bytes();expected=(HOST/'expected.bin').read_bytes();size=24+208+IMAGE
 if actual!=expected:
  at=next((i for i,(a,b)in enumerate(zip(actual,expected))if a!=b),min(len(actual),len(expected)));case=at//size;off=at%size
  (HOST/'first_failure.actual.bin').write_bytes(actual[case*size:(case+1)*size]);(HOST/'first_failure.expected.bin').write_bytes(expected[case*size:(case+1)*size])
  detail=dict(case=case,offset=off,fixture=cases[case],actual_bytes=len(actual),expected_bytes=len(expected));(HOST/'first_failure.json').write_text(json.dumps(detail,indent=2));raise AssertionError(detail)
 sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
 files=[Path(__file__),HERE/'root.cpp',HERE/'root.hpp',HERE/'root_bridge.cpp',HERE/'packet_template.inc',HERE/'export_constructor/instructions.tsv',BASE/'widget_packets_contract/original.py',BASE/'initial_composition_contract/original_runner.py',BASE/'live_geometry_native/geometry.hpp',BASE/'live_geometry_native/geometry.cpp']
 report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(expected),fixture_bytes=size,scope='Complete original root, related images, class/global bytes and retained shared index; callback-list release is an explicit executed service, with live second-head mutation. No root drawing or event service is claimed.',fixtures=cases,inputs={str(p):sha(p)for p in files},artifacts={p.name:sha(p)for p in HOST.glob('*.bin')if not p.name.startswith('first_failure')})
 (HOST/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in ('status','cases','original_instructions','compared_bytes')}))
if __name__=='__main__':main()
