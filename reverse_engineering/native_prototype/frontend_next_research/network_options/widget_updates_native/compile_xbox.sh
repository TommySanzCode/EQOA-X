#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${UPDATES_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${UPDATES_ROOT:?}"
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -fstack-usage -Wframe-larger-than=8192 -c update.cpp -o update.obj
