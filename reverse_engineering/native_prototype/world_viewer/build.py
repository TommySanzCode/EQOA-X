"""Build the new windowless diagnostic using existing MSYS2 packages only."""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
HERE=Path(__file__).resolve().parent
MSYS=Path('C:/msys64/mingw64')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    subprocess.run([sys.executable,'-B',str(HERE/'export_room.py')],check=True)
    out=HERE/'bin';out.mkdir(exist_ok=True)
    env=dict(os.environ);env['PATH']=str(MSYS/'bin')+os.pathsep+env.get('PATH','')
    compiler=MSYS/'bin/g++.exe'
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off',
             '-static-libgcc','-static-libstdc++','-Wl,--no-insert-timestamp','-I',str(MSYS/'include/SDL2'),
             str(HERE/'world_viewer.cpp'),'-L',str(MSYS/'lib'),'-lSDL2','-o',str(out/'world_viewer.exe')]
    result=subprocess.run(command,env=env,text=True,capture_output=True)
    report={'command':command,'exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr,
            'compiler_version':subprocess.check_output([str(compiler),'--version'],env=env,text=True),
            'sources':{name:sha(HERE/name) for name in ('world.hpp','world_viewer.cpp','export_room.py')},
            'data_sha256':sha(HERE/'data/room206.eqw'),'platform':'native Windows x86_64; no Xbox build',
            'persistent_environment_changes':False,'imports':{},'runtime_copies':[]}
    if result.returncode==0:
        queue=[out/'world_viewer.exe'];seen=set()
        while queue:
            path=queue.pop(0)
            if path.name.lower() in seen:continue
            seen.add(path.name.lower())
            details=subprocess.check_output([str(MSYS/'bin/llvm-objdump.exe'),'-p',str(path)],env=env,text=True)
            imports=re.findall(r'DLL Name:\s*(\S+)',details);report['imports'][path.name]=imports
            for name in imports:
                original=MSYS/'bin'/name
                if original.exists() and name.lower() not in seen:
                    shutil.copy2(original,out/name);queue.append(out/name)
                    report['runtime_copies'].append({'name':name,'source':str(original),'sha256':sha(original)})
        report['executable_sha256']=sha(out/'world_viewer.exe')
    (HERE/'build_manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(result.stdout+result.stderr)
    if result.returncode:raise SystemExit(result.returncode)
    print(json.dumps({'status':'built','executable_sha256':report['executable_sha256']}))


if __name__=='__main__':main()
