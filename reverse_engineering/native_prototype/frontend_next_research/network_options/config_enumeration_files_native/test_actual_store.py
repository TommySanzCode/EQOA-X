from pathlib import Path
import ctypes,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;card=HERE/'native_card';folder=card/'BWNETCNF';folder.mkdir(parents=True,exist_ok=True)
magic=b'# <Sony Computer Entertainment Inc.>\n'
index=b'0,999,main1.cnf,Combination1\n0,888,main2.cnf,Combination2\n0,777,main3.cnf,Combination01\n1,1,dev.cnf,Device label\n1,2,missing.cnf,Missing device\n2,1,net.cnf,Network label\n'
(folder/'BWNETCNF').write_bytes(index)
for name,device in (('main1.cnf','dev.cnf'),('main2.cnf','missing.cnf'),('main3.cnf','dev.cnf')):(folder/name).write_bytes(magic+f'interface eth {device} net.cnf\n'.encode())
def encode(data):
    counts=[n for v in b'EQOAXBX1'for n in ((v>>5)+1,((v>>2)&7)+1,(v&3)+1)];out=bytearray()
    for at in range(0,len(data),2):
        width=16 if at+1<len(data)else 8;mask=(1<<width)-1;n=counts[(at//2)%24]%width;v=int.from_bytes(data[at:at+2],'little');v=(~(((v<<n)|(v>>(width-n)))if n else v))&mask;out+=v.to_bytes(width//8,'little')
    return out
for name in ('dev.cnf','net.cnf'):(folder/name).write_bytes(encode(magic+b'type 2\ndhcp\naddress "10.0.2.15"\n'))
assert not(folder/'missing.cnf').exists()
def short(p):
    b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
loader=HERE.parent/'config_loader_native/loader.cpp';sources=[Path(__file__),HERE/'owner.hpp',HERE/'actual_store_test.cpp',loader,*folder.iterdir()];pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in sources}
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',short(HERE/'actual_store_test.cpp'),short(loader),'-o','actual_store.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();output=HERE/'actual_store_descriptors.bin';r=subprocess.run([str(HERE/'actual_store.exe'),str(card),str(output)],cwd=HERE,env=env,text=True,capture_output=True,timeout=20)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();report=json.loads(r.stdout);assert report['bytes']==3264 and output.stat().st_size==3264
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in pins.items());report.update(source_pins=pins,output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),scope='Real Windows files through recovered listing/lookup/environment and EZ descriptors. Authored newly encoded profiles, duplicate slot and actual missing-attachment disabled descriptor; no connection or PS2 runtime claim.')
(HERE/'actual_store_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
