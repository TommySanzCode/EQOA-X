#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_LINK_DIR"
mkdir -p movie_compile
for unit in movie_player movie_xbox; do
 nxdk-cxx -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -std=c++17 -fno-exceptions -fno-rtti -DXBOX -MD -MF "movie_compile/$unit.d" -c "$unit.cpp" -o "movie_compile/$unit.obj"
done
