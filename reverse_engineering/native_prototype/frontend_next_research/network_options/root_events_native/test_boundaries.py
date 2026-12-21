from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 host=HERE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 files=[HERE/'boundaries.cpp',HERE/'events.cpp',BASE/'root_pointer_native/pointer.cpp',BASE/'widget_hierarchy_native/hierarchy.cpp',BASE/'hit_dispatch_contract/native/hit.cpp']
 r=subprocess.run([str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*[str(p)for p in files],'-o',str(host/'boundaries.exe')],env=env,capture_output=True,text=True);(host/'boundaries_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 r=subprocess.run([str(host/'boundaries.exe')],env=env,capture_output=True,text=True);(host/'boundaries_run.log').write_text(r.stdout+r.stderr);r.check_returncode();report=json.loads(r.stdout);report['inputs']={str(p):sha(p)for p in files+[HERE/'events.hpp',HERE/'driver.cpp',Path(__file__)]};report['emulator_executed']=False
 (HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout)
if __name__=='__main__':main()
