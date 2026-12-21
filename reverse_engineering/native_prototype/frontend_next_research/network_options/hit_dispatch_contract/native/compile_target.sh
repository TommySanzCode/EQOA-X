#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${HIT_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${HIT_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=256 -fstack-usage -MD -MF target/hit.d -c hit.cpp -o target/hit.obj
