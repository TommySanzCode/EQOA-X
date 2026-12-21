from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def main():
    out=HERE/'storage_host';out.mkdir(exist_ok=True);c=Path('C:/msys64/mingw64/bin/g++.exe');env=os.environ.copy();env['PATH']=str(c.parent)+os.pathsep+env.get('PATH','')
    files=[HERE/'storage_test.cpp',ROOT/'native/options_blob.cpp',ROOT/'native/storage_io.cpp',ROOT/'xbox/storage.cpp']
    r=subprocess.run([str(c),'-std=c++17','-O2','-fno-fast-math','-Wall','-Wextra',*[str(p) for p in files],'-o',str(out/'test.exe')],env=env,capture_output=True,text=True);(out/'build.log').write_text(r.stdout+r.stderr)
    if r.returncode:raise SystemExit(r.stderr)
    r=subprocess.run([str(out/'test.exe')],cwd=out,env=env,capture_output=True,text=True);print(r.stdout+r.stderr)
    if r.returncode:raise SystemExit(r.returncode)
    v=json.loads(r.stdout);v['inputs']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files};(out/'verification.json').write_text(json.dumps(v,indent=2)+'\n')
if __name__=='__main__':main()
