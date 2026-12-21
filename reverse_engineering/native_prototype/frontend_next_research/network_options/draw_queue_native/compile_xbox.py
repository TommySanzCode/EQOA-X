"""Fresh compile-only Xbox check; not linked execution or renderer qualification."""
from pathlib import Path
import hashlib,importlib.util,json,os,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];SDK=ROOT/'vendor/nxdk'
spec=importlib.util.spec_from_file_location('draw_queue_build_paths',ROOT/'native_prototype/nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()==paths.REVISION
script=['#!/usr/bin/env bash','set -euo pipefail','export NXDK_DIR="${DRAWQUEUE_SDK:?}"','export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"','cd "${DRAWQUEUE_ROOT:?}"','nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -fstack-usage -Wframe-larger-than=8192 -MD -MF queue.d -c queue.cpp -o queue.obj']
(HERE/'compile_xbox.sh').write_text('\n'.join(script)+'\n',encoding='utf-8',newline='\n');pins={str(p):sha(p)for p in(HERE/'queue.cpp',HERE/'queue.hpp',HERE.parent/'live_geometry_native/geometry.hpp',HERE/'compile_xbox.sh',Path(__file__),ROOT/'native_prototype/nxdk_build/build_sample.py')}
env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',DRAWQUEUE_SDK=paths.short_posix(SDK),DRAWQUEUE_ROOT=paths.short_posix(HERE));r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_xbox.sh')],env=env,capture_output=True,text=True,timeout=60);(HERE/'xbox_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();frames=[]
for line in(HERE/'queue.su').read_text().splitlines():
 name,size,kind=line.split('\t');assert kind=='static';frames.append(dict(function=name,bytes=int(size)))
for raw in(HERE/'queue.d').read_text().replace('\\\n',' ').split(': ',1)[1].split():
 if raw.startswith('/')and len(raw)>2 and raw[2]=='/':raw=raw[1]+':'+raw[2:]
 p=Path(raw);p=(p if p.is_absolute()else HERE/p).resolve(strict=True);pins[str(p)]=sha(p)
assert max(row['bytes']for row in frames)<8192 and all(sha(p)==h for p,h in pins.items())
report=dict(status='compiled',sdk_revision=paths.REVISION,source_pins=pins,object_sha256=sha(HERE/'queue.obj'),object_bytes=(HERE/'queue.obj').stat().st_size,maximum_static_frame_bytes=max(row['bytes']for row in frames),frames=frames,integrated=False,actual_emulator_executed=False,scope=__doc__)
(HERE/'xbox_compile.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','frames')}))
