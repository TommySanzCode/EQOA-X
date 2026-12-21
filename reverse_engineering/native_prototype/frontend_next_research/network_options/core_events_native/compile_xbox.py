from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
spec=importlib.util.spec_from_file_location('core_events_build_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()==paths.REVISION
script=['#!/usr/bin/env bash','set -euo pipefail','export NXDK_DIR="${COREEVENT_SDK:?}"','export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"','cd "${COREEVENT_ROOT:?}"','nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -fstack-usage -Wframe-larger-than=8192 -c events.cpp -o events.obj']
(HERE/'compile_xbox.sh').write_text('\n'.join(script)+'\n',encoding='utf-8',newline='\n');pins={str(p):sha(p)for p in(HERE/'events.cpp',HERE/'events.hpp',HERE/'compile_xbox.sh',Path(__file__),ROOT/'native_prototype/nxdk_build/build_sample.py',HERE.parent/'live_geometry_native/geometry.hpp')}
env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',COREEVENT_SDK=paths.short_posix(SDK),COREEVENT_ROOT=paths.short_posix(HERE));r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_xbox.sh')],env=env,capture_output=True,text=True,timeout=60);(HERE/'xbox_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();frames=[]
for line in(HERE/'events.su').read_text().splitlines():
 name,size,kind=line.split('\t');assert kind=='static';frames.append(dict(function=name,bytes=int(size)))
assert max(row['bytes']for row in frames)<8192 and all(sha(p)==h for p,h in pins.items())
report=dict(status='compiled',sdk_revision=paths.REVISION,source_pins=pins,object_sha256=sha(HERE/'events.obj'),object_bytes=(HERE/'events.obj').stat().st_size,maximum_static_frame_bytes=max(row['bytes']for row in frames),frames=frames,actual_emulator_executed=False)
(HERE/'xbox_compile.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','frames')}))
