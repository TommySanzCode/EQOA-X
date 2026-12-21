from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
def main():
    host=HERE/'host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-static',str(HERE/'children_boundaries.cpp'),str(HERE/'children.cpp'),'-o',str(host/'children_boundaries.exe')]
    result=subprocess.run(command,env=env,text=True,capture_output=True);(host/'children_boundaries_compile.log').write_text(result.stdout+result.stderr);result.check_returncode()
    result=subprocess.run([str(host/'children_boundaries.exe')],env=env,text=True,capture_output=True);(host/'children_boundaries_run.log').write_text(result.stdout+result.stderr);result.check_returncode();report=json.loads(result.stdout)
    report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in(Path(__file__),HERE/'children_boundaries.cpp',HERE/'children.hpp',HERE/'children.cpp')}
    (host/'children_boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(result.stdout,end='')
if __name__=='__main__':main()
