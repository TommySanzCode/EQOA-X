#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${CURSOR_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${CURSOR_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=128 -fstack-usage -MD -MF target/bridge.d -c bridge.cpp -o target/bridge.obj
