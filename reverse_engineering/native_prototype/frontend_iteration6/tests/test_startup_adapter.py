"""Test draft startup wiring with real files and original options serialization."""
import hashlib,json,os,subprocess,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'startup_adapter_host';out.mkdir(exist_ok=True)
    imports=json.loads((PROJECT/'native/imported/source_pins.json').read_text())
    for name,digest in imports.items():
        assert sha(PROJECT/name)==digest
        assert sha(PROJECT.parent/'frontend_iteration5/native'/Path(name).name)==digest
        assert sha(PROJECT/'native'/Path(name).name)==digest
    before={str(p):sha(p) for p in (PROJECT.parent/'frontend_iteration5/native').glob('*') if p.is_file()}
    sources=[HERE/'startup_adapter_test.cpp',PROJECT/'native/startup_adapter.cpp',PROJECT/'native/preparation_backend.cpp',PROJECT/'native/preparation_platform.cpp',PROJECT/'native/options_blob.cpp',PROJECT/'native/storage_io.cpp',PROJECT/'xbox/nt_file_api.cpp']
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    r=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*[str(p) for p in sources],'-o',str(out/'test.exe')],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/'compile.log').write_text(r.stdout);print(r.stdout,end='');r.check_returncode()
    fixture=out/f'fixture_{os.getpid()}_{time.time_ns()}'
    r=subprocess.run([str(out/'test.exe'),str(fixture)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
    (out/'run.log').write_text(r.stdout);print(r.stdout,end='');r.check_returncode()
    report=json.loads(r.stdout.splitlines()[-1]);assert all(sha(Path(p))==d for p,d in before.items())
    report.update(frt5_native_files_preserved=len(before),inputs={str(p.relative_to(PROJECT)):sha(p) for p in sources},fixture=str(fixture))
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
