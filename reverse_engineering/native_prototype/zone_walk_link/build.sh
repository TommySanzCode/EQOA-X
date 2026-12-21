#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_NXDK_DIR:?}"
: "${EQOA_RWL_DIR:?}"
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
eval "$("$NXDK_DIR/bin/activate" -s)"
cd "$EQOA_RWL_DIR"
clang --version
make -j4 NXDK_DIR="$NXDK_DIR" CURDIR="$EQOA_RWL_DIR" GEN_XISO= V=1
