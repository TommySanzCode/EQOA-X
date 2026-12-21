#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_CONFIG_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_CONFIG_DIR:?}"
nxdk-cxx -std=c++17 -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -fno-exceptions -fno-rtti -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage -I../config_grammar_native -I../config_callbacks_native -MD -MF xbox_compile.d -c xbox_compile.cpp -o xbox_compile.obj
