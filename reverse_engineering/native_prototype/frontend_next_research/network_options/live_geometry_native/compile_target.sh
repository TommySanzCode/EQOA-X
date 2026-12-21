#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_GEOMETRY_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_GEOMETRY_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=512 -fstack-usage -MD -MF target/geometry.d -c geometry.cpp -o target/geometry.obj
