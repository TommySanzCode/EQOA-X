#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="$EQOA_AUDIO_SDK"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "$EQOA_AUDIO_DIR"
mkdir -p audio_active_i386
flags=(-O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse -std=c++17 -fno-exceptions -fno-rtti -DXBOX -fstack-usage)
nxdk-cxx "${flags[@]}" -c ../native/ui_audio.cpp -o audio_active_i386/current.obj
nxdk-cxx "${flags[@]}" -c audio_active_i386_reference.cpp -o audio_active_i386/reference.obj
