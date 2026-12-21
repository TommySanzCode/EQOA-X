#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_CONFIG_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_CONFIG_DIR:?}"
nxdk-cxx -std=c++17 -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -fno-exceptions -fno-rtti -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage -MD -MF records_compile.d -c records_compile.cpp -o records_compile.obj
