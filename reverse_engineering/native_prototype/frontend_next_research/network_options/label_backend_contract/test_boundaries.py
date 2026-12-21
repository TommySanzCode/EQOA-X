"""Actual native service/lifetime/error tests; not original error-code claims."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;NATIVE=HERE/'native';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 host=NATIVE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 files=[NATIVE/'backend.cpp',NATIVE/'backend.hpp',NATIVE/'boundaries.cpp',Path(__file__)];pins={str(p):sha(p)for p in files}
 cmd=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-pedantic',str(NATIVE/'backend.cpp'),str(NATIVE/'boundaries.cpp'),'-o',str(host/'boundaries.exe')]
 r=subprocess.run(cmd,env=env,text=True,capture_output=True,timeout=60);(host/'boundaries_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
 r=subprocess.run([str(host/'boundaries.exe')],env=env,text=True,capture_output=True,timeout=30);(host/'boundaries_run.log').write_text(r.stdout+r.stderr);print(r.stdout);r.check_returncode()
 report=json.loads(r.stdout);report.update(source_pins=pins,emulator_executed=False,scope='Authored native ownership and unsupported-service cases; source has no equivalent typed error statuses.')
 assert all(sha(Path(p))==h for p,h in pins.items());(HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
