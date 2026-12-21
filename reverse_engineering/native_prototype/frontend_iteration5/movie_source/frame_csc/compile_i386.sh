#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_CSC_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_CSC_DIR"
nxdk-cxx -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -std=c++17 -fno-exceptions -fno-rtti -DXBOX -fstack-usage -c ../../native/movie_color_frame.cpp -o i386/movie_color_frame.obj
