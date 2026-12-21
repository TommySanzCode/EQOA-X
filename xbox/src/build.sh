#!/usr/bin/env bash
set -euo pipefail
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
eval "$("$NXDK_DIR/bin/activate" -s)"
cd "$PORT_BUILD"
# Only the staged game Makefile requests this local graphics driver.
# Earlier diagnostic fixtures restore their own Makefiles. Never edit nxdk.
if grep -Fq '$(CURDIR)/frontiers_display.obj:' Makefile; then
    driver="$NXDK_DIR/lib/pbkit/pbkit.c"
    echo "07323e1b5e7c3f3206868ed0b6b91ed3afe445bfc571d628fbd3bceedbba3e2a  $driver" | sha256sum -c -
    test ! -e frontiers_display.c
    sed -e '/^static void pb_vbl_handler(void)$/i #include "flip_release.inc"' \
        -e 's/if (pb_BackBufferbReady\[next\]==1)/if (pb_BackBufferbReady[next]==1 \&\& allow_display_release(next))/' \
        "$driver" >frontiers_display.c
    test "$(grep -Fc '#include "flip_release.inc"' frontiers_display.c)" -eq 1
    test "$(grep -Fc 'allow_display_release(next)' frontiers_display.c)" -eq 1
fi
clang --version
"$NXDK_DIR/tools/vp20compiler/vp20compiler.exe" field.vp >vs.inl
make -j4 NXDK_DIR="$NXDK_DIR" CURDIR="$PORT_BUILD" ZONE_DIR="$ZONE_DIR" GEN_XISO= V=1
