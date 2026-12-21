"""Compile only Xbox-facing integration syntax; no object/link/image execution."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
XBOX=HERE.parent
ROOT=XBOX.parents[2]
sys.path.insert(0,str(ROOT/'native_prototype/nxdk_build'))
from build_sample import short_posix
SDK=ROOT/'vendor/nxdk'
out=HERE/'target_hooks';out.mkdir(exist_ok=True)
sources=[XBOX/name for name in ('main.cpp','test_observer.cpp','game_paths.cpp')]
env=dict(os.environ)
env['EQOA_HOOK_SDK']=short_posix(SDK)
env['EQOA_HOOK_DIR']=short_posix(XBOX)
script='''set -euo pipefail
export NXDK_DIR="$EQOA_HOOK_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_HOOK_DIR"
for source in main.cpp test_observer.cpp game_paths.cpp; do
 nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \\
 -msse -mfpmath=sse -DXBOX -DEQOA_AC97_ANALOG_ONLY=1 -Wall -Wextra -Werror -Wno-misleading-indentation \\
 -I"$NXDK_DIR/lib/sdl/SDL2/include" -I"$NXDK_DIR/lib/usb/libusbohci/inc" \\
 -I"$NXDK_DIR/lib/usb/libusbohci_xbox" '-DUSBH_USE_EXTERNAL_CONFIG="usbh_config_xbox.h"' \\
 -fsyntax-only "$source"
done
'''
build=subprocess.run(['C:/msys64/usr/bin/bash.exe','-c',script],env=env,capture_output=True,text=True)
(out/'build.log').write_text(build.stdout+build.stderr)
report={'status':'passed' if build.returncode==0 else 'failed','returncode':build.returncode,
        'mode':'nxdk_syntax_only','linked':False,'target_executed':False,
        'source_pins':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report));build.check_returncode()
