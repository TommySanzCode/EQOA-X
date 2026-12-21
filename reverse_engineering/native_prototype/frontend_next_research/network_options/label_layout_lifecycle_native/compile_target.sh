#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_LABEL_LAYOUT_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_LABEL_LAYOUT_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage -MD -MF target/layout.d -c layout.cpp -o target/layout.obj
