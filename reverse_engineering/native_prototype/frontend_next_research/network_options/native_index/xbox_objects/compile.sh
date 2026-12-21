#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_INDEX_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_INDEX_SOURCE"
for unit in index_reader native_platform; do
 nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -Wall -Wextra -Werror -DXBOX -MD -MF "xbox_objects/$unit.d" -c "$unit.cpp" -o "xbox_objects/$unit.obj"
done
