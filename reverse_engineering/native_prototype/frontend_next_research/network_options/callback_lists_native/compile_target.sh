#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_CALLBACKSSDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_CALLBACKSROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=256 -fstack-usage -MD -MF target/callbacks.d -c callbacks.cpp -o target/callbacks.obj
