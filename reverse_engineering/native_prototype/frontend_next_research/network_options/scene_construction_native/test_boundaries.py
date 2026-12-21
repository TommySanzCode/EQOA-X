from pathlib import Path
import ctypes,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
def main():
    host=HERE/'boundary_host';host.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++','-shared',str(HERE/'scene.cpp'),str(HERE/'boundary.cpp'),'-o',str(host/'boundary.dll')]
    r=subprocess.run(cmd,env=env,text=True,capture_output=True);(host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    d=ctypes.CDLL(str(host/'boundary.dll'));names=['recursive_entry','invalid_factory_handle','missing_root','missing_callback','sticky_error','already_started','input_workspace_alias','services_workspace_alias']
    for i,name in enumerate(names):assert d.boundary(i)==1,name
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();inputs=[HERE/'scene.hpp',HERE/'scene.cpp',HERE/'boundary.cpp',Path(__file__)]
    report=dict(status='passed',cases=len(names),names=names,source_pins={str(p):sha(p)for p in inputs},scope='Authored direct ownership/reentry/failure boundaries; no original or emulator execution.')
    (host/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='passed',cases=len(names))))
if __name__=='__main__':main()
