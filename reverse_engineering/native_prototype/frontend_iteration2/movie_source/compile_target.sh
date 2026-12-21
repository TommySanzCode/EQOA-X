#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_LINK_DIR"
nxdk-cxx -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -std=c++17 -fno-exceptions -fno-rtti -DXBOX -MD -MF pss_packet.d -c pss_packet.cpp -o pss_packet.obj
