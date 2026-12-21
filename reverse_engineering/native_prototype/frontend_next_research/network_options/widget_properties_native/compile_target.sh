#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_PROPSSDK:?}"
: "${EQOA_PROPSROOT:?}"
export NXDK_DIR="$EQOA_PROPSSDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_PROPSROOT"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \
 -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 \
 -fstack-usage -MD -MF target/properties.d -c properties.cpp -o target/properties.obj
