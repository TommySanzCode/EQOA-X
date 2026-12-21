#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_NXDK_DIR:?}" "${EQOA_BATTLE_DIR:?}"
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_BATTLE_DIR"
mkdir -p tests/driver_target
for unit in driver stream_voice; do
    nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror \
        -MD -MF "tests/driver_target/$unit.d" -c "$unit.cpp" -o "tests/driver_target/$unit.obj"
    llvm-readobj --file-headers --symbols "tests/driver_target/$unit.obj" > "tests/driver_target/$unit.readobj.txt"
done
