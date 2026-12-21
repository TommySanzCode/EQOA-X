from pathlib import Path
import hashlib,json,os,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix,REVISION
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
sdk=ROOT/'vendor/nxdk'
assert subprocess.check_output(['git','-C',str(sdk),'rev-parse','HEAD'],text=True).strip()==REVISION
script=HERE/'compile_xbox.sh'
script.write_text('''#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_CONFIG_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_CONFIG_DIR:?}"
nxdk-cxx -std=c++17 -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -fno-exceptions -fno-rtti -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage -MD -MF xbox_compile.d -c xbox_compile.cpp -o xbox_compile.obj
''')
pins={str(p):sha(p) for p in (HERE/'grammar.hpp',HERE/'original_tables.hpp',HERE/'xbox_compile.cpp',script,Path(__file__))}
env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_CONFIG_SDK=short_posix(sdk),EQOA_CONFIG_DIR=short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(script)],env=env,cwd=HERE,text=True,capture_output=True,timeout=120)
(HERE/'xbox_compile.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode()
obj=HERE/'xbox_compile.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
for raw in (HERE/'xbox_compile.d').read_text().replace('\\\n',' ').split(': ',1)[1].split():
    if raw.startswith('/') and len(raw)>2 and raw[2]=='/':raw=raw[1]+':'+raw[2:]
    p=Path(raw);p=(p if p.is_absolute() else HERE/p).resolve(strict=True);pins[str(p)]=sha(p)
read=subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols',str(obj)],text=True)
(HERE/'xbox_object.txt').write_text(read)
imports=[]
for block in read.split('  Symbol {')[1:]:
    if 'Section: IMAGE_SYM_UNDEFINED' in block:imports.append(next(line.strip()[6:] for line in block.splitlines() if line.strip().startswith('Name: ')))
assert set(imports)<={'_memset','_memcpy','_memcmp'},imports
frames=[]
for line in (HERE/'xbox_compile.su').read_text().splitlines():
    name,size,kind=line.split('\t');assert kind=='static';frames.append(dict(function=name,bytes=int(size)))
assert frames and max(f['bytes'] for f in frames)<=512
# The pinned original keyword bytes must be present in the object image.
image=obj.read_bytes();assert b'dhcp_host_name_null_terminated\0' in image and b'dialing_type\0' in image and b'redial_string\0' in image
assert all(sha(Path(p))==h for p,h in pins.items())
report=dict(status='compiled',sdk_revision=REVISION,object_bytes=obj.stat().st_size,object_sha256=sha(obj),source_pins=pins,undefined_symbols=imports,
            maximum_static_frame_bytes=max(f['bytes'] for f in frames),per_function_stack=frames,linked=False,executed=False,
            scope='Pinned Xbox object with the three original grammar tables; no runtime or hardware parity claim.')
(HERE/'xbox_compile.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('source_pins','per_function_stack')}))
