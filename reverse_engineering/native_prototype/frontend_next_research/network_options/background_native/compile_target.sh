#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_PFSDK:?}"
: "${EQOA_PFNATIVE:?}"
export NXDK_DIR="$EQOA_PFSDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_PFNATIVE"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \
  -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 \
  -fstack-usage -MD -MF target/background.d -c background.cpp -o target/background.obj
