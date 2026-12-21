#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_TIMERS_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_TIMERS_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage -MD -MF target/timers.d -c timers.cpp -o target/timers.obj
