#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_NXDK_DIR:?}" "${EQOA_READER_DIR:?}"
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_READER_DIR"
mkdir -p tests/target
for unit in reader native_platform; do
    nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror \
        -MD -MF "tests/target/$unit.d" -c "$unit.cpp" -o "tests/target/$unit.obj"
    llvm-readobj --file-headers --symbols "tests/target/$unit.obj" > "tests/target/$unit.readobj.txt"
done
