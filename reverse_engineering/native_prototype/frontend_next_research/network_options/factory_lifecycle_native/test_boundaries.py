from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
def main():
    host=HERE/'host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-static',str(HERE/'boundaries.cpp'),str(HERE/'factory.cpp'),str(HERE.parent/'widget_properties_native/properties.cpp'),'-o',str(host/'boundaries.exe')]
    result=subprocess.run(command,env=env,text=True,capture_output=True);(host/'boundaries_compile.log').write_text(result.stdout+result.stderr);result.check_returncode()
    result=subprocess.run([str(host/'boundaries.exe')],env=env,text=True,capture_output=True);(host/'boundaries_run.log').write_text(result.stdout+result.stderr);result.check_returncode();report=json.loads(result.stdout)
    report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in(Path(__file__),HERE/'boundaries.cpp',HERE/'factory.hpp',HERE/'factory.cpp')}
    (host/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(result.stdout,end='')
if __name__=='__main__':main()
