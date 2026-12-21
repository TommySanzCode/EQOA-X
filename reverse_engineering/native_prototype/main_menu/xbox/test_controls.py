"""Build/run only the authored Windows control-state test, never the target PE."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
COMPILER=Path('C:/msys64/mingw64/bin/g++.exe')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    out=HERE/'host_test';out.mkdir(exist_ok=True)
    exe=out/'controls_test.exe'
    command=[str(COMPILER),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-static','-Wl,--no-insert-timestamp',str(HERE/'controls_test.cpp'),'-o',str(exe)]
    env=dict(os.environ);env['PATH']=str(COMPILER.parent)+os.pathsep+env.get('PATH','')
    built=subprocess.run(command,env=env,text=True,capture_output=True,timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
    (out/'build.log').write_text(built.stdout+built.stderr,encoding='utf-8')
    assert built.returncode==0,built.stderr
    result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode==0,result.stderr
    report={'scope':'Authored portable controller edge/repeat state only; no SDL, target or emulator execution',
        'command':command,'compiler_sha256':sha(COMPILER),'executable_sha256':sha(exe),
        'sources':{str(p.relative_to(HERE.parent)):sha(p) for p in (HERE/'controls.hpp',HERE/'presentation.hpp',HERE/'controls_test.cpp',HERE/'test_controls.py',HERE.parent/'menu_core.hpp')},
        'result':json.loads(result.stdout),'target_executed':False}
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(result.stdout.strip())
if __name__=='__main__':main()
