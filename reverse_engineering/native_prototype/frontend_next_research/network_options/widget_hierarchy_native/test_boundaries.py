from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;HIT=HERE.parent/'hit_dispatch_contract/native'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 host=HERE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 args=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'hierarchy.cpp'),str(HERE/'boundaries.cpp'),str(HIT/'hit.cpp'),'-o',str(host/'boundaries.exe')]
 compiled=subprocess.run(args,env=env,text=True,capture_output=True);(host/'boundaries_compile.log').write_text(compiled.stdout+compiled.stderr);compiled.check_returncode()
 ran=subprocess.run([str(host/'boundaries.exe')],env=env,text=True,capture_output=True);(host/'boundaries_run.log').write_text(ran.stdout+ran.stderr);ran.check_returncode();report=json.loads(ran.stdout);report['source_pins']={str(p):sha(p) for p in [Path(__file__),HERE/'hierarchy.hpp',HERE/'hierarchy.cpp',HERE/'driver.cpp',HERE/'boundaries.cpp',HIT/'hit.hpp',HIT/'hit.cpp']};report['scope']='Authored native ownership/error boundaries; no original status-code claim.';(HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(ran.stdout)
if __name__=='__main__':main()
