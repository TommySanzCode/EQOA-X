#!/usr/bin/env bash
# Run only via build_sample.py; environment is local to this child process.
set -euo pipefail
: "${EQOA_NXDK_DIR:?}"
: "${EQOA_SAMPLE:?}"
: "${EQOA_JOBS:?}"
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
test "$(git -C "$NXDK_DIR" rev-parse HEAD)" = "29638d0b001f179b73c3513489af10ddc2986216"
eval "$("$NXDK_DIR/bin/activate" -s)"
sample_dir="$NXDK_DIR/samples/$EQOA_SAMPLE"
cd "$sample_dir"
printf 'nxdk=%s\nsample=%s\n' "$NXDK_DIR" "$sample_dir"
clang --version
make --version
# Explicit CURDIR keeps Windows 8.3 whitespace-free paths in sample SRCS.
# Disable optional disc-image packaging: this check needs the XBE only.
make -j"$EQOA_JOBS" NXDK_DIR="$NXDK_DIR" CURDIR="$sample_dir" GEN_XISO= V=1
