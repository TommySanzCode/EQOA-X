#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_DRAWSDK:?}"
: "${EQOA_DRAWROOT:?}"
export NXDK_DIR="$EQOA_DRAWSDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_DRAWROOT"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \
 -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 \
 -fstack-usage -MD -MF target/draw.d -c draw.cpp -o target/draw.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \
 -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 \
 -fstack-usage -MD -MF target/label.d -c label.cpp -o target/label.obj
