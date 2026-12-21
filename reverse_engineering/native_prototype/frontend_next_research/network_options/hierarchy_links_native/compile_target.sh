#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_LINKSSDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_LINKSROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=256 -fstack-usage -MD -MF target/links.d -c links.cpp -o target/links.obj
