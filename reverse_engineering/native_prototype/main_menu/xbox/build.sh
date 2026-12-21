#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_NXDK_DIR:?}"
: "${EQOA_LINK_DIR:?}"
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_LINK_DIR"
mkdir -p objects bin
clang --version
flags=(-O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse)
cxxflags=(-std=c++17 -fno-exceptions -fno-rtti -I"$NXDK_DIR/lib/sdl/SDL2/include" -DXBOX)
set -x
nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -MD -MF objects/main.d -c main.cpp -o objects/main.obj
nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -MD -MF objects/menu_render.d -c ../menu_render.cpp -o objects/menu_render.obj
nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -c main.cpp -o objects/main.obj -### >objects/main.driver.txt 2>&1
nxdk-link -opt:ref -opt:noicf -map:main.map -verbose -out:main.exe objects/main.obj objects/menu_render.obj \
 "$NXDK_DIR/lib/libSDL2.lib" "$NXDK_DIR/lib/nxdk_usb.lib" \
 "$NXDK_DIR/lib/xboxkrnl/libxboxkrnl.lib" "$NXDK_DIR/lib/libpdclib.lib" "$NXDK_DIR/lib/libwinapi.lib" \
 "$NXDK_DIR/lib/libnxdk_hal.lib" "$NXDK_DIR/lib/libnxdk.lib" "$NXDK_DIR/lib/libxboxrt.lib"
"$NXDK_DIR/tools/cxbe/cxbe" -OUT:bin/default.xbe '-TITLE:EQOA Frontiers Menu MENU1' main.exe
