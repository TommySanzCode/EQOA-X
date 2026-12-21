from pathlib import Path
import ctypes,hashlib,importlib.util,json,os,random,struct,subprocess
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('profile_reader_oracle',HERE.parent/'config_files_native/reader_oracle.py');reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
p=reader.program();source=reader.base.SOURCE;data=(source/'source/netcnf_00002170.bin').read_bytes();ev=json.loads((source/'source_evidence.json').read_text());row=next(r for r in ev['functions']if r['module']=='NETCNF'and r['address']==0x2170)
assert row['contiguous_listing_complete']and len(data)==row['bytes']and hashlib.sha256(data).hexdigest()==row['sha256'];assert data==p[1][0xa0+0x2170:0xa0+0x2170+len(data)]
p[0].update(zip(range(0x2170,0x2170+len(data),4),struct.unpack('<'+str(len(data)//4)+'I',data)));rng=random.Random(0x2170);cases=[]
for null in (0,1):
    for opened in (10,-1,-5):
        for error in (0,-1,-5):
            h=[null,opened&0xffffffff,64,0,error&0xffffffff,1,1,1,0,0xffffffff,0xc001d00d,0];cases.append((h,rng.randbytes(8),rng.randbytes(1024)))
for size in (0,1,32,127):cases.append(([0,10,size,0,0,1,1,1,0,0xffffffff,0xc001d00d,0],rng.randbytes(8),rng.randbytes(1024)))
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for h,identity,image in cases:
    inputs+=struct.pack('<12I',*h)+identity+image;native=h.copy();native[0]=0;m=reader.Machine(p,native,identity,image[:h[2]]);out=m.STACK+8;m.write(out,h[10],4);m.r[4:6]=[0 if h[0]else reader.NAME,out]
    returned=m.call(0x2170)&0xffffffff
    expected+=struct.pack('<8I',0,0,returned,m.read(out,4),len(m.events),m.read(0xac00,4),0,0)
    expected+=bytes(m.read(0xac20+i,1)for i in range(8))+bytes(m.read(0xac08+i,1)for i in range(24))+bytes(m.read(reader.FILE+i,1)for i in range(1024))+b''.join(struct.pack('<4I',*e)for e in m.events)
    steps+=m.steps;visited.update(m.visited)
(HERE/'load_inputs.bin').write_bytes(inputs);(HERE/'load_expected.bin').write_bytes(expected)
buffer=ctypes.create_unicode_buffer(32768);length=ctypes.windll.kernel32.GetShortPathNameW(str(HERE/'load_host.cpp'),buffer,len(buffer));assert 0<length<len(buffer)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',buffer.value,'-o','load_host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'load_host.exe')],input=inputs,env=env,capture_output=True,timeout=15);r.check_returncode();(HERE/'load_actual.bin').write_bytes(r.stdout);assert r.stdout==expected
pins=dict(p[2]);pins[str(source/'source/netcnf_00002170.bin')]=hashlib.sha256(data).hexdigest()
for path in (Path(__file__),HERE/'index.hpp',HERE/'load_host.cpp',reader.HERE/'reader_oracle.py',reader.HERE/'reader_host.cpp',reader.HERE/'readers.hpp'):pins[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,new_span_coverage=dict(words=len(data)//4,visited=sum(0x2170<=pc<0x2170+len(data)for pc in visited)),scope='Original 2170 and real original plain-reader/size instructions against native load result, ownership-output word, bytes and service order. OS services are fixtures.')
(HERE/'load_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
