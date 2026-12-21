#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_TRANSITIONSDK:?}"
: "${EQOA_TRANSITIONNATIVE:?}"
export NXDK_DIR="$EQOA_TRANSITIONSDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_TRANSITIONNATIVE"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX \
 -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage \
 -MD -MF target/transition.d -c transition.cpp -o target/transition.obj
