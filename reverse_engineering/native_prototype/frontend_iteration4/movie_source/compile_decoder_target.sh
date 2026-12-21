#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_LINK_DIR"
mkdir -p decoder_target
for unit in alloc header decode slice motion_comp idct cpu_accel cpu_state; do
  nxdk-cc -O2 -fno-strict-aliasing -std=gnu99 -Idecoder_config -Idecoder_vendor/libmpeg2-0.5.1/include -MD -MF "decoder_target/$unit.d" -c "decoder_vendor/libmpeg2-0.5.1/libmpeg2/$unit.c" -o "decoder_target/$unit.obj"
done
nxdk-cxx -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -std=c++17 -fno-exceptions -fno-rtti -DXBOX -MD -MF decoder_target/movie_decoder.d -c ../native/movie_decoder.cpp -o decoder_target/movie_decoder.obj
