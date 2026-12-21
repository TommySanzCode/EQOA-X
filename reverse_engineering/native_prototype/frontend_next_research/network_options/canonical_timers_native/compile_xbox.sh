#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${CTIMER_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${CTIMER_ROOT:?}"
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -fstack-usage -Wframe-larger-than=8192 -c timers.cpp -o timers.obj
