from pathlib import Path
import os,subprocess,json,hashlib
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=HERE/'boundary_host';out.mkdir(exist_ok=True);c=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(c.parent)+os.pathsep+env.get('PATH','')
 files=[HERE/'stream.cpp',HERE/'stream.hpp',HERE/'boundaries.cpp',Path(__file__),HERE.parent/'font_native/font.cpp',HERE.parent/'font_native/font.hpp',HERE.parent/'font_geometry/geometry.hpp',HERE.parent/'font_recovery/assets/JAPANESE.PF'];pins={str(p):sha(p)for p in files}
 command=[str(c),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off',str(HERE/'stream.cpp'),str(HERE.parent/'font_native/font.cpp'),str(HERE/'boundaries.cpp'),'-o',str(out/'test.exe')]
 build=subprocess.run(command,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60);(out/'compile.log').write_text(build.stdout);build.check_returncode()
 run=subprocess.run([str(out/'test.exe'),str(files[-1])],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=30);(out/'run.log').write_text(run.stdout);run.check_returncode();report=json.loads(run.stdout)
 assert all(sha(Path(p))==h for p,h in pins.items());report.update(inputs=pins,scope='Authored native ownership, bounds, sticky backend/reentry failures and callback scratch lifetimes. No original instructions or emulator execution in these boundary cases.');(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
