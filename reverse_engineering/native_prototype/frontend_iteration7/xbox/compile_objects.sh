#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_FRT7_SDK:?}"
: "${EQOA_FRT7_OBJECT_DIR:?}"
export NXDK_DIR="$EQOA_FRT7_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_FRT7_OBJECT_DIR"
mkdir -p objects
set -x
while IFS=$'\t' read -r name source; do
  extra=()
  # Preserve the existing reviewed adapter byte-for-byte; nxdk defines these
  # NTSTATUS constants as DWORD, which triggers two pre-existing comparisons.
  if [[ "$name" == nt_file_api ]]; then extra=(-Wno-sign-compare); fi
  nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -fno-fast-math -ffp-contract=off \
    -msse -mfpmath=sse -DXBOX -Wall -Wextra -Werror -Wno-misleading-indentation \
    "${extra[@]}" -MD -MF "objects/$name.d" -c "$source" -o "objects/$name.obj"
done < object_units.tsv
