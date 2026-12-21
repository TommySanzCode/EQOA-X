"""Compile/run actual Windows persistence and controlled-error ownership checks."""
import hashlib,json,os,subprocess,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'preparation_backend_host';out.mkdir(exist_ok=True)
    previous={str(p):sha(p) for p in (ROOT.parent/'frontend_iteration5').glob('native/*') if p.is_file()}
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    sources=[HERE/'preparation_backend_test.cpp',ROOT/'native/preparation_backend.cpp',ROOT/'native/preparation_platform.cpp',ROOT/'xbox/nt_file_api.cpp']
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*[str(p) for p in sources],'-o',str(out/'test.exe')]
    built=subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env);(out/'compile.log').write_text(built.stdout);print(built.stdout,end='');built.check_returncode()
    fixture=out/f'fixture_{os.getpid()}_{time.time_ns()}';run=subprocess.run([str(out/'test.exe'),str(fixture)],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=90)
    (out/'run.log').write_text(run.stdout);print(run.stdout,end='');run.check_returncode()
    report=json.loads(run.stdout.splitlines()[-1]);assert all(sha(Path(p))==v for p,v in previous.items())
    report.update({'frt5_native_files_preserved':len(previous),'fixture':str(fixture),'inputs':{str(p.relative_to(ROOT)):sha(p) for p in sources}})
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
