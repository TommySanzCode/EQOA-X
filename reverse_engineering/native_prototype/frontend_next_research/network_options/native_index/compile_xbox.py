"""Compile scoped read-only index code for Xbox without linking or execution."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    sdk=ROOT/'vendor/nxdk';out=HERE/'xbox_objects';out.mkdir(exist_ok=True)
    sources=[HERE/name for name in ('index_count.hpp','index_reader.hpp','index_reader.cpp','native_platform.cpp','compile_xbox.py')]
    pins={str(p):sha(p) for p in sources}
    script='''#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_INDEX_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_INDEX_SOURCE"
for unit in index_reader native_platform; do
 nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -Wall -Wextra -Werror -DXBOX -MD -MF "xbox_objects/$unit.d" -c "$unit.cpp" -o "xbox_objects/$unit.obj"
done
'''
    path=out/'compile.sh';path.write_text(script,newline='\n')
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_INDEX_SDK=short_posix(sdk),EQOA_INDEX_SOURCE=short_posix(HERE))
    command=['C:/msys64/usr/bin/bash.exe','--login',short_posix(path)]
    run=subprocess.run(command,env=env,text=True,capture_output=True,timeout=60)
    (out/'compile.log').write_text(run.stdout+run.stderr);run.check_returncode()
    assert all(sha(Path(p))==digest for p,digest in pins.items())
    result=dict(status='compiled',linked=False,xbox_execution=False,source_pins=pins,
        object_pins={p.name:sha(p) for p in out.glob('*.obj')},script_sha256=sha(path),
        limit='Actual nxdk I386 compilation only; target file IO is not exercised until frontend integration.')
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
