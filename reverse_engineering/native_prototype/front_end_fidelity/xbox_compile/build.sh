#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_NXDK_DIR:?}"
: "${EQOA_COMPILE_DIR:?}"
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_COMPILE_DIR"
mkdir -p objects
clang --version
# Same target arithmetic / language policy as the sealed main-menu build.
flags=(-O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse)
cxxflags=(-std=c++17 -fno-exceptions -fno-rtti -DXBOX)
set -x
nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -MD -MF objects/instantiate.d -c instantiate.cpp -o objects/instantiate.obj
nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -MD -MF objects/title_animation.d -c ../native/title_animation.cpp -o objects/title_animation.obj
nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -MD -MF objects/ui_adpcm.d -c ../native/ui_adpcm.cpp -o objects/ui_adpcm.obj
nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -c instantiate.cpp -o objects/instantiate.obj -### > objects/compiler_driver.txt 2>&1
