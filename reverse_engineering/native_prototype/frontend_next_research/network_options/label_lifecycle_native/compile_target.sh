#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_LABEL_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_LABEL_ROOT:?}"
mkdir -p target
for name in label font_measure; do
 nxdk-cxx -std=c++17 -O2 -fno-fast-math -ffp-contract=off -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage -MD -MF "target/$name.d" -c "$name.cpp" -o "target/$name.obj"
done
