#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_GLYPHSDK:?}"
: "${EQOA_GLYPHROOT:?}"
export NXDK_DIR="$EQOA_GLYPHSDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_GLYPHROOT"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \
 -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=2048 \
 -fstack-usage -MD -MF target/stream.d -c stream.cpp -o target/stream.obj
