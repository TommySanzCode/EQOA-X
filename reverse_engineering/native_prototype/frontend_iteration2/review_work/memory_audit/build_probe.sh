#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_MEMORY_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_MEMORY_DIR"
nxdk-cxx -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -std=c++17 -fno-exceptions -fno-rtti -DXBOX -fstack-usage -c probe.cpp -o probe.obj
for source in ../../native/gs_math.cpp ../../native/renderer.cpp ../../native/ui_audio.cpp ../../native/ui_music.cpp ../../native/movie_decoder.cpp ../../native/movie_stream.cpp ../../xbox/movie_player.cpp ../../xbox/movie_xbox.cpp ../../xbox/main.cpp ../../xbox/run_log.cpp; do
 name=$(basename "$source" .cpp)
 nxdk-cxx -O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -std=c++17 -fno-exceptions -fno-rtti -DXBOX -fstack-usage -I"$NXDK_DIR/lib/sdl/SDL2/include" -c "$source" -o "$name.obj"
done
for name in decode header slice motion_comp idct alloc; do
 nxdk-cc -O2 -fno-strict-aliasing -std=gnu99 -fstack-usage -I../../movie_source/decoder_config -I../../movie_source/decoder_vendor/libmpeg2-0.5.1/include -c "../../movie_source/decoder_vendor/libmpeg2-0.5.1/libmpeg2/$name.c" -o "mpeg2_$name.obj"
done
