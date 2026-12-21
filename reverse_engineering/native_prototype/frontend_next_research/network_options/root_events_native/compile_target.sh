#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_EVENTSDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_EVENTSROOT:?}"
mkdir -p target
for unit in events callback_bridge; do
 nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage -MD -MF "target/$unit.d" -c "$unit.cpp" -o "target/$unit.obj"
done
