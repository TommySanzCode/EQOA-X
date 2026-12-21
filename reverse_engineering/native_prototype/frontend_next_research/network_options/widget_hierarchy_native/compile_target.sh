#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${HIERARCHY_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${HIERARCHY_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=256 -fstack-usage -MD -MF target/hierarchy.d -c hierarchy.cpp -o target/hierarchy.obj
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=256 -fstack-usage -MD -MF target/hit.d -c ../hit_dispatch_contract/native/hit.cpp -o target/hit.obj
