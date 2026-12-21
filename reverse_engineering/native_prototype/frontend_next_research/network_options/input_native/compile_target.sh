#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_INPUTSDK:?}"
: "${EQOA_INPUTNATIVE:?}"
export NXDK_DIR="$EQOA_INPUTSDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_INPUTNATIVE"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX \
 -Wall -Wextra -Werror -Wframe-larger-than=128 -fstack-usage \
 -MD -MF target/input.d -c input.cpp -o target/input.obj
