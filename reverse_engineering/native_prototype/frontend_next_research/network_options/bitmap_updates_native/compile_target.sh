#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_BITMAP_UPDATES_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_BITMAP_UPDATES_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=512 -fstack-usage -MD -MF target/update.d -c update.cpp -o target/update.obj
