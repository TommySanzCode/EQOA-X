#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_CONFIG_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_CONFIG_DIR:?}"
nxdk-cxx -std=c++17 -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -fno-exceptions -fno-rtti -Wall -Wextra -Werror -Wno-misleading-indentation -Wframe-larger-than=512 -fstack-usage -MD -MF transaction.d -c transaction.cpp -o transaction.obj
