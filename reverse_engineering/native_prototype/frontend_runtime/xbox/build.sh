#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_NXDK_DIR:?}"
: "${EQOA_LINK_DIR:?}"
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_LINK_DIR"
mkdir -p objects bin
clang --version
flags=(-O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse)
cxxflags=(-std=c++17 -fno-exceptions -fno-rtti -DXBOX
 -I"$NXDK_DIR/lib/usb/libusbohci/inc" -I"$NXDK_DIR/lib/usb/libusbohci_xbox"
 '-DUSBH_USE_EXTERNAL_CONFIG="usbh_config_xbox.h"')
objects=()
set -x
while IFS=$'\t' read -r name source; do
  nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -MD -MF "objects/$name.d" -c "$source" -o "objects/$name.obj"
  objects+=("objects/$name.obj")
done < translation_units.tsv
nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -c main.cpp -o objects/main.obj -### >objects/compiler_driver.txt 2>&1
if [[ "${EQOA_COMPILE_ONLY:-0}" == 1 ]]; then exit 0; fi
nxdk-link -opt:ref -opt:noicf -map:main.map -verbose -out:main.exe "${objects[@]}" \
 "$NXDK_DIR/lib/nxdk_usb.lib" "$NXDK_DIR/lib/xboxkrnl/libxboxkrnl.lib" \
 "$NXDK_DIR/lib/libpdclib.lib" "$NXDK_DIR/lib/libwinapi.lib" \
 "$NXDK_DIR/lib/libnxdk_hal.lib" "$NXDK_DIR/lib/libnxdk.lib" "$NXDK_DIR/lib/libxboxrt.lib"
"$NXDK_DIR/tools/cxbe/cxbe" -OUT:bin/default.xbe '-TITLE:EQOA Frontend FRT1' main.exe
