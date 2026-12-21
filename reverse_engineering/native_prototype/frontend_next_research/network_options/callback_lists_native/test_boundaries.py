from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 host=HERE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 cmd=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'callbacks.cpp'),str(HERE/'boundaries.cpp'),'-o',str(host/'boundaries.exe')]
 r=subprocess.run(cmd,env=env,text=True,capture_output=True);(host/'boundaries_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 r=subprocess.run([str(host/'boundaries.exe')],env=env,text=True,capture_output=True,check=True);report=json.loads(r.stdout)
 report['inputs']={str(p):sha(p) for p in (HERE/'callbacks.hpp',HERE/'callbacks.cpp',HERE/'driver.cpp',HERE/'boundaries.cpp',Path(__file__))}
 (HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
if __name__=='__main__':main()
