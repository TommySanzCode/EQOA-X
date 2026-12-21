"""Build and run only the authored Windows controller mapping test."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
FROZEN=HERE.parents[1]/'front_end_fidelity'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    work=HERE/'host_test';work.mkdir(exist_ok=True)
    sources=[HERE/'platform_input.hpp',HERE/'platform_input_test.cpp',FROZEN/'native/title_input.hpp']
    pins={str(path):sha(path) for path in sources}
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');exe=work/'platform_input_test.exe'
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-static',
             '-Wl,--no-insert-timestamp',str(HERE/'platform_input_test.cpp'),'-o',str(exe)]
    compiled=subprocess.run(command,env=env,text=True,capture_output=True,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
    (work/'build.log').write_text(compiled.stdout+compiled.stderr,encoding='utf-8')
    if compiled.returncode:raise SystemExit('compiler exit '+str(compiled.returncode)+': '+compiled.stderr)
    tested=subprocess.run([str(exe)],env=env,text=True,capture_output=True,check=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
    assert pins=={str(path):sha(path) for path in sources}
    report={'status':'passed','result':json.loads(tested.stdout),'source_sha256':pins,
            'command':command,'compiler_sha256':sha(compiler),'executable_sha256':sha(exe),
            'target_executed':False,'original_code_executed':False}
    (work/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(tested.stdout)
if __name__=='__main__':main()
