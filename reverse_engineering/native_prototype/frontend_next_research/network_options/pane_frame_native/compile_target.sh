#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${PANE_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${PANE_ROOT:?}"
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -DWIN32_LEAN_AND_MEAN -Wall -Wextra -Werror -Wno-misleading-indentation -fstack-usage -Wframe-larger-than=8192 -c frame.cpp -o target/frame.obj
