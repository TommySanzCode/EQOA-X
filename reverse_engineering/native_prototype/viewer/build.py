"""Build using installed MSYS2 tools; changes PATH only in child processes."""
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


def main():
    subprocess.run([sys.executable,'-B',str(HERE/'export_meshes.py')],check=True)
    subprocess.run(['C:/Program Files/nodejs/node.exe',str(HERE/'export_skin.js')],check=True)
    out=HERE/'bin';out.mkdir(exist_ok=True)
    env=dict(os.environ);env['PATH']=str(MSYS/'bin')+os.pathsep+env.get('PATH','')
    # Match GCC with its installed libstdc++ to avoid Clang/GCC RTTI COMDAT
    # size warnings from this host package combination. nxdk still uses Clang.
    compiler=MSYS/'bin/g++.exe'
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off',
        '-static-libgcc','-static-libstdc++','-Wl,--no-insert-timestamp',
        '-I',str(MSYS/'include/SDL2'),str(HERE/'mesh_viewer.cpp'),
        '-L',str(MSYS/'lib'),'-lSDL2','-o',str(out/'mesh_viewer.exe')]
    build=subprocess.run(command,env=env,text=True,capture_output=True)
    manifest={'compiler_version':subprocess.check_output([str(compiler),'--version'],env=env,text=True),
        'command':command,'exit_code':build.returncode,'stdout':build.stdout,'stderr':build.stderr,
        'source_sha256':hashlib.sha256((HERE/'mesh_viewer.cpp').read_bytes()).hexdigest(),
        'skin_source_sha256':hashlib.sha256((HERE/'skinning.hpp').read_bytes()).hexdigest(),
        'skin_data_sha256':hashlib.sha256((HERE/'data/char_animation.eqs').read_bytes()).hexdigest(),
        'mesh_data_sha256':hashlib.sha256((HERE/'data/meshes.eqm').read_bytes()).hexdigest(),
        'export_sources_sha256':{name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in ('export_meshes.py','export_skin.js')},
        'platform':'native Windows x86_64; not Xbox', 'imports':{},'local_runtime_copies':[]}
    print(build.stdout+build.stderr)
    if build.returncode==0:
        # Package only DLLs actually imported from the already-installed toolchain.
        queue=[out/'mesh_viewer.exe'];seen=set()
        while queue:
            path=queue.pop(0)
            if path.name.lower() in seen:continue
            seen.add(path.name.lower())
            details=subprocess.check_output([str(MSYS/'bin/llvm-objdump.exe'),'-p',str(path)],env=env,text=True)
            imports=re.findall(r'DLL Name:\s*(\S+)',details)
            manifest['imports'][path.name]=imports
            for name in imports:
                original=MSYS/'bin'/name
                if original.exists() and name.lower() not in seen:
                    target=out/name
                    shutil.copy2(original,target)
                    manifest['local_runtime_copies'].append({'name':name,'source':str(original),
                        'sha256':hashlib.sha256(original.read_bytes()).hexdigest()})
                    queue.append(target)
        manifest['executable_sha256']=hashlib.sha256((out/'mesh_viewer.exe').read_bytes()).hexdigest()
    (HERE/'build_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    if build.returncode:raise SystemExit(build.returncode)
    print(json.dumps({'executable':str(out/'mesh_viewer.exe'),'sha256':manifest['executable_sha256'],
        'copied_runtime_dlls':[d['name'] for d in manifest['local_runtime_copies']]}))


if __name__=='__main__':main()
