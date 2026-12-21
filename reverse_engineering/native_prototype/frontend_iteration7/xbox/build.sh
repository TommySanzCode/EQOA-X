#!/usr/bin/env bash
set -euo pipefail
: "${EQOA_NXDK_DIR:?}"
: "${EQOA_LINK_DIR:?}"
: "${EQOA_AC97_ANALOG_ONLY:?Explicit audio output mode required}"
[[ "$EQOA_AC97_ANALOG_ONLY" == 0 || "$EQOA_AC97_ANALOG_ONLY" == 1 ]]
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_LINK_DIR"
mkdir -p link_objects bin
flags=(-O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -DEQOA_AC97_ANALOG_ONLY="$EQOA_AC97_ANALOG_ONLY")
cxxflags=(-std=c++17 -fno-exceptions -fno-rtti -DXBOX
 -I"$NXDK_DIR/lib/sdl/SDL2/include"
 -I"$NXDK_DIR/lib/usb/libusbohci/inc" -I"$NXDK_DIR/lib/usb/libusbohci_xbox"
 '-DUSBH_USE_EXTERNAL_CONFIG="usbh_config_xbox.h"')
objects=()
set -x
while IFS=$'\t' read -r name source; do
 if [[ "$source" == *.c ]]; then
  extra=()
  if [[ "$name" == fast_memory ]]; then extra=(-fno-builtin); fi
  if [[ "$name" == pbkit_local ]]; then extra=(-I"$NXDK_DIR/lib/pbkit"); fi
  nxdk-cc -O2 -fno-strict-aliasing -std=gnu99 -DEQOA_AC97_ANALOG_ONLY="$EQOA_AC97_ANALOG_ONLY" "${extra[@]}" -I../movie_source/decoder_config -I../movie_source/decoder_vendor/libmpeg2-0.5.1/include -MD -MF "link_objects/$name.d" -c "$source" -o "link_objects/$name.obj"
 else
  nxdk-cxx "${flags[@]}" "${cxxflags[@]}" -MD -MF "link_objects/$name.d" -c "$source" -o "link_objects/$name.obj"
 fi
 objects+=("link_objects/$name.obj")
done < translation_units.tsv
nxdk-link -opt:ref -opt:noicf -map:main.map -verbose -out:main.exe "${objects[@]}" \
 "$NXDK_DIR/lib/libSDL2.lib" "$NXDK_DIR/lib/libpbkit.lib" "$NXDK_DIR/lib/nxdk_usb.lib" \
 "$NXDK_DIR/lib/xboxkrnl/libxboxkrnl.lib" "$NXDK_DIR/lib/libpdclib.lib" \
 "$NXDK_DIR/lib/libwinapi.lib" "$NXDK_DIR/lib/libnxdk_hal.lib" \
 "$NXDK_DIR/lib/libnxdk.lib" "$NXDK_DIR/lib/libxboxrt.lib"
"$NXDK_DIR/tools/cxbe/cxbe" -OUT:bin/default.xbe '-TITLE:EQOA Frontend FRT7' main.exe
