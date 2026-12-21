from pathlib import Path
import ctypes,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
root=HERE/'tests/native_card';card=root/'BWNETCNF';card.mkdir(parents=True,exist_ok=True)
identity=b'EQOAXBX1';counts=[part for byte in identity for part in ((byte>>5)+1,((byte>>2)&7)+1,(byte&3)+1)]
plain=b'# <Sony Computer Entertainment Inc.>\ntype 2\ndhcp\naddress "10.0.2.15"\n'
encoded=bytearray();at=0;rotation=0
while at<len(plain):
    width=16 if len(plain)-at>=2 else 8;mask=(1<<width)-1;count=counts[rotation]%width;value=int.from_bytes(plain[at:at+width//8],'little');value=~(((value<<count)|(value>>(width-count)))&mask)&mask
    encoded+=value.to_bytes(width//8,'little');at+=width//8;rotation=(rotation+1)%24
files={'plain.bin':b'A\0binary','main.cnf':b'# <Sony Computer Entertainment Inc.>\ninterface eth attach.cnf\n','attach.cnf':bytes(encoded)}
for name,data in files.items():
    target=card/name
    if target.exists():assert target.read_bytes()==data,'Do not overwrite changed owned fixture: '+name
    else:target.write_bytes(data)
def short(p):
    buffer=ctypes.create_unicode_buffer(32768);result=ctypes.windll.kernel32.GetShortPathNameW(str(p.resolve()),buffer,len(buffer));assert 0<result<len(buffer);return buffer.value
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',short(HERE/'actual_store_test.cpp'),short(HERE.parent/'config_loader_native/loader.cpp'),'-o','actual_store_test.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
(HERE/'actual_store_compile.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'actual_store_test.exe'),str(root),str(HERE/'store_environment.bin')],env=env,text=True,capture_output=True,timeout=30);(HERE/'actual_store_execution.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();report=json.loads(r.stdout);assert report['status']=='passed'
report.update(scope='Real Windows file APIs over owned authored files, decoded using explicit new-Xbox identity, three complete recovered environment reloads. No connection test or PS2 capture.',file_pins={str(card/name):hashlib.sha256(data).hexdigest() for name,data in files.items()},
 source_pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),HERE/'actual_store_test.cpp',HERE/'native_store.hpp',HERE/'loader_binding.hpp',HERE/'paths.hpp',HERE/'readers.hpp',HERE.parent/'config_environment_native/environment.hpp',HERE.parent/'config_loader_native/loader.cpp']})
data=(HERE/'store_environment.bin').read_bytes();assert len(data)==12624 and data[:4208]==data[4208:8416]==data[8416:]
report['environment_bytes']=len(data);report['environment_sha256']=hashlib.sha256(data).hexdigest()
(HERE/'actual_store_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
