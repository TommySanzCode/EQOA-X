#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_PERF_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_PERF_DIR"
flags=(-O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -std=c++17 -fno-exceptions -fno-rtti -DXBOX -fstack-usage)
nxdk-cxx "${flags[@]}" -c ../native/renderer.cpp -o renderer_i386.obj
nxdk-cxx "${flags[@]}" -c reference_renderer.cpp -o reference_i386.obj
nxdk-cxx "${flags[@]}" -c xbox_codegen.cpp -o codegen_i386.obj
