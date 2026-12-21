#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_BACKGROUND_SDK:?}"
: "${EQOA_BACKGROUND_RASTER:?}"
export NXDK_DIR="$EQOA_BACKGROUND_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_BACKGROUND_RASTER"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \
 -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 \
 -fstack-usage -MD -MF target/raster.d -c raster.cpp -o target/raster.obj
