#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${BMP_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${BMP_ROOT:?}"
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -fstack-usage -Wframe-larger-than=8192 -c properties.cpp -o properties.obj
