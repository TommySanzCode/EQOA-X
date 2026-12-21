#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${CRS_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${CRS_ROOT:?}"
mkdir -p objects bin
flags=(-std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage)
nxdk-cxx "${flags[@]}" -MD -MF objects/main.d -c "main.cpp" -o objects/main.obj
nxdk-cxx "${flags[@]}" -MD -MF objects/runner.d -c "runner.cpp" -o objects/runner.obj
nxdk-cxx "${flags[@]}" -MD -MF objects/resources.d -c "../resources.cpp" -o objects/resources.obj
nxdk-cxx "${flags[@]}" -MD -MF objects/lookup.d -c "../lookup.cpp" -o objects/lookup.obj
nxdk-link -opt:ref -opt:noicf -map:main.map -out:main.exe objects/main.obj objects/runner.obj objects/resources.obj objects/lookup.obj "$NXDK_DIR/lib/xboxkrnl/libxboxkrnl.lib" "$NXDK_DIR/lib/libpdclib.lib" "$NXDK_DIR/lib/libwinapi.lib" "$NXDK_DIR/lib/libnxdk_hal.lib" "$NXDK_DIR/lib/libnxdk.lib" "$NXDK_DIR/lib/libxboxrt.lib"
"$NXDK_DIR/tools/cxbe/cxbe" -OUT:bin/default.xbe "-TITLE:EQOA Core CRS1-20260913-A" main.exe
