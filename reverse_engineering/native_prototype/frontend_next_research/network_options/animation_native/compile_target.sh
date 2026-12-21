#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_ANIMATIONSDK:?}"
: "${EQOA_ANIMATIONNATIVE:?}"
export NXDK_DIR="$EQOA_ANIMATIONSDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_ANIMATIONNATIVE"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX \
 -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage \
 -MD -MF target/animation.d -c animation.cpp -o target/animation.obj
