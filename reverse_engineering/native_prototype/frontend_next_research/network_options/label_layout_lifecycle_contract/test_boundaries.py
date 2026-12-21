from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;NATIVE=BASE/'label_layout_lifecycle_native'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 host=NATIVE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env['PATH']
 sources=[NATIVE/'layout.cpp',NATIVE/'boundaries.cpp',BASE/'label_lifecycle_native/font_measure.cpp',BASE/'text_draw_native/draw.cpp',BASE/'text_layout_native/text.cpp',BASE/'font_native/font.cpp']
 files=sources+[NATIVE/'layout.hpp',Path(__file__)];pins={str(p):sha(p)for p in files}
 p=subprocess.run([str(cc),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror',*map(str,sources),'-o',str(host/'boundaries.exe')],env=env,text=True,capture_output=True,timeout=60);(host/'boundaries_compile.log').write_text(p.stdout+p.stderr);p.check_returncode()
 p=subprocess.run([str(host/'boundaries.exe'),str(BASE/'font_recovery/assets/JAPANESE.PF')],env=env,text=True,capture_output=True,timeout=30);(host/'boundaries_run.log').write_text(p.stdout+p.stderr);print(p.stdout+p.stderr);p.check_returncode()
 report=json.loads(p.stdout);report.update(source_pins=pins,emulator_executed=False,scope='Authored native ownership, aliases and exact failure-prefix checks. Native failures are not original status codes.');assert all(sha(p)==v for p,v in pins.items());(HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
