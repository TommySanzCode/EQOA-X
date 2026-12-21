from pathlib import Path
import ctypes,hashlib,json,os,shutil,subprocess
HERE=Path(__file__).resolve().parent;card=HERE/'native_card';folder=card/'BWNETCNF';folder.mkdir(parents=True,exist_ok=True)
previous=HERE.parent/'config_files_native/tests/native_card/BWNETCNF'
for name in ('main.cnf','attach.cnf'):shutil.copyfile(previous/name,folder/name)
(folder/'BWNETCNF').write_bytes(b'0,1,main.cnf,Combination1\n0,2,absent.cnf,Combination2\n0,3,main.cnf,Combination03\n1,4,attach.cnf,Device\n2,5,attach.cnf,Network\n')
pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in (Path(__file__),HERE/'lookup.hpp',HERE/'binding.hpp',HERE/'listing.hpp',HERE/'actual_store_test.cpp',*(folder.iterdir()))}
def short(p):
    buffer=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),buffer,len(buffer));assert 0<n<len(buffer);return buffer.value
loader=HERE.parent/'config_loader_native/loader.cpp';pins[str(loader)]=hashlib.sha256(loader.read_bytes()).hexdigest()
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',short(HERE/'actual_store_test.cpp'),short(loader),'-o','actual_store.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();output=HERE/'actual_store_environment.bin';r=subprocess.run([str(HERE/'actual_store.exe'),str(card),str(output)],cwd=HERE,env=env,text=True,capture_output=True,timeout=20)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();report=json.loads(r.stdout);assert report['bytes']==65388 and output.stat().st_size==65388
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in pins.items());report.update(source_pins=pins,output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),scope='Real Windows file calls, original profile lookup, sealed environment and identity reader. Authored profiles; no connection success or original PS2 execution.')
(HERE/'actual_store_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
