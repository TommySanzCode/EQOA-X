#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_NXDK_DIR:?}"
: "${EQOA_LINK_DIR:?}"
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_LINK_DIR"
mkdir -p objects
flags=(-O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse
 -std=c++17 -fno-exceptions -fno-rtti -DXBOX -I"$NXDK_DIR/lib/sdl/SDL2/include")
set -x
for name in audio_output presentation; do
 nxdk-cxx "${flags[@]}" -MD -MF "objects/$name.d" -c "$name.cpp" -o "objects/$name.obj"
done
