#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${DRAWQUEUE_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${DRAWQUEUE_ROOT:?}"
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -fstack-usage -Wframe-larger-than=8192 -MD -MF queue.d -c queue.cpp -o queue.obj
