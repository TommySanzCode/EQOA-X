"""Test actual Reader/path/launcher cleanup with explicit runtime-owner fixtures."""
from pathlib import Path
import hashlib,json,os,subprocess

HERE=Path(__file__).resolve().parent
XBOX=HERE.parent
NETWORK=XBOX.parents[1]/'frontend_next_research/network_options/native_index'
OUT=HERE/'network_lifecycle_host'
OUT.mkdir(exist_ok=True)
sources=[HERE/'network_lifecycle_test.cpp',XBOX/'game_paths.cpp',NETWORK/'index_reader.cpp']
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',*map(str,sources),'-o',str(OUT/'test.exe')]
build=subprocess.run(command,capture_output=True,text=True,env=env)
(OUT/'build.log').write_text(build.stdout+build.stderr);build.check_returncode()
run=subprocess.run([str(OUT/'test.exe')],env=env,capture_output=True,text=True);(OUT/'run.log').write_text(run.stdout+run.stderr);run.check_returncode()
report=json.loads(run.stdout)
pins=sources+[Path(__file__),XBOX/'network_lifecycle.hpp',XBOX/'game_paths.hpp',NETWORK/'index_reader.hpp',NETWORK/'index_count.hpp',XBOX.parent/'native/runtime.hpp']
report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in pins}
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
