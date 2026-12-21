"""Compile the isolated Pane owner with the pinned nxdk; no target execution."""
from pathlib import Path
import hashlib,importlib.util,json,os,subprocess
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[2];ROOT=NATIVE.parent;SDK=ROOT/'vendor/nxdk';OUT=HERE/'target';OUT.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('pane_build_paths',NATIVE/'nxdk_build/build_sample.py');paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()==paths.REVISION
pins={str(p):sha(p)for p in(Path(__file__),HERE/'frame.cpp',HERE/'frame.hpp',NATIVE/'nxdk_build/build_sample.py')}
for name in('verification.json','boundaries_verification.json'):
 p=HERE/name;r=json.loads(p.read_text());assert r['status']=='passed';pins[str(p)]=sha(p)
 for p,h in r['source_pins'].items():assert sha(p)==h,p;pins[p]=h
script='''#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${PANE_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${PANE_ROOT:?}"
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -DWIN32_LEAN_AND_MEAN -Wall -Wextra -Werror -Wno-misleading-indentation -fstack-usage -Wframe-larger-than=8192 -c frame.cpp -o target/frame.obj
'''
(HERE/'compile_target.sh').write_text(script,encoding='utf-8',newline='\n');pins[str(HERE/'compile_target.sh')]=sha(HERE/'compile_target.sh')
env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',PANE_SDK=paths.short_posix(SDK),PANE_ROOT=paths.short_posix(HERE));r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_target.sh')],env=env,capture_output=True,text=True,timeout=120)
(OUT/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();obj=OUT/'frame.obj';data=obj.read_bytes();assert data[:2]==b'\x4c\x01';frames=[]
for line in(OUT/'frame.su').read_text().splitlines():name,size,kind=line.split('\t');assert kind=='static';frames.append(dict(function=name,bytes=int(size)))
assert frames and max(x['bytes']for x in frames)<8192
for p in(obj,OUT/'frame.su'):pins[str(p)]=sha(p)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='compiled',sdk_revision=paths.REVISION,object_bytes=len(data),object_sha256=sha(obj),maximum_static_frame_bytes=max(x['bytes']for x in frames),frames=frames,source_pins=pins,actual_emulator_executed=False,scope=__doc__)
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k not in('frames','source_pins')}))
