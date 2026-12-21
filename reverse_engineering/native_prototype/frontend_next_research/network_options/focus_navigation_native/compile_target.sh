#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_FOCUSSDK:?}"
: "${EQOA_FOCUS:?}"
export NXDK_DIR="$EQOA_FOCUSSDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_FOCUS"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \
 -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 \
 -fstack-usage -MD -MF target/navigation.d -c navigation.cpp -o target/navigation.obj
