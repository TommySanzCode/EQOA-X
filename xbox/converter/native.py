"""Native Windows equivalent of the two nxdk link scripts.

Take flags and order from the pinned nxdk compiler wrappers, FRT9 translation
units and the Xbox client Makefile. No shell, compiler lookup or SDK rebuild.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "toolchain/bin"
BOOT_LIBS = "libSDL2 libpbkit nxdk_usb xboxkrnl/libxboxkrnl libpdclib libwinapi libnxdk_hal libnxdk libxboxrt"
GAME_LIBS = ("xboxkrnl/libxboxkrnl libpdclib winmm libwinapi libnxdk_hal libnxdk "
             "libnxdk_automount_d libpbkit nxdk_usb libxboxrt libzlib libpng libjpeg "
             "libnxdk_net libSDL2 SDL2_test libSDL_ttf libfreetype libSDL2_image")
OPT = "-O2 -fno-fast-math -ffp-contract=off -msse -mfpmath=sse".split()
USB = '-DUSBH_USE_EXTERNAL_CONFIG="usbh_config_xbox.h"'


def revision(sdk):
    return (sdk / "revision.txt").read_text(encoding="ascii").strip()


def execute(work, exe, arguments):
    result = subprocess.run([BIN / exe, *arguments], cwd=work, capture_output=True, timeout=360)
    if result.returncode:
        detail = (result.stdout + result.stderr).decode("utf8", "replace")[-3000:]
        raise RuntimeError(f"{exe} failed ({result.returncode})\n{detail}")
    return result.stdout


def includes(folder, subdirs):
    return ["-I" + (folder / s).as_posix() for s in subdirs.split()]


def base(lib, cpp):
    flags = "-target i386-pc-win32 -march=pentium3 -ffreestanding -nostdlib -fno-builtin".split()
    if cpp:
        flags += includes(lib, "libcxx/include")
    flags += includes(lib, ". xboxrt/libc_extensions")
    flags += ["-isystem", lib / "pdclib/include"]
    flags += includes(lib, "pdclib/platform/xbox/include winapi xboxrt/vcruntime")
    flags += "-Wno-builtin-macro-redefined -DNXDK -D__STDC__=1 -U__STDC_NO_THREADS__".split()
    if cpp:
        flags += ["-fno-exceptions"]
    return flags


def compile_program(work, lib, rows, libs, link):
    def compile_unit(unit):
        name, src, flags = unit
        dest = name + ".obj"
        cmd = base(lib, str(src).endswith(".cpp")) + flags + ["-c", src, "-o", dest]
        execute(work, "clang.exe", cmd)
        return dest

    (work / "bin").mkdir()
    units = list(rows)
    # Keep link order stable even when compiles finish out of order.
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        objects = list(pool.map(compile_unit, units))
    cmd = ["-flavor", "link", "-subsystem:windows", "-fixed", "-base:0x00010000",
           "-stack:65536", "-merge:.edata=.edataxb", "-map:main.map", "-out:main.exe"]
    execute(work, "lld.exe", cmd + link + objects + [lib / (x + ".lib") for x in libs.split()])
    execute(work, "cxbe.exe", ["-OUT:bin/default.xbe", "-TITLE:EQOA Frontiers", "main.exe"])


def boot(work, sdk, native, dual):
    lib = sdk / "lib"
    front = work / "tree/frontend_iteration9b"
    movie = native / "frontend_iteration9b/movie_source"
    rows = []
    for line in (work / "translation_units.tsv").read_text().splitlines():
        name, src = line.split("\t")
        audio = f"-DEQOA_AC97_ANALOG_ONLY={int(not dual)}"
        if src.endswith(".c"):
            flags = ["-O2", "-fno-strict-aliasing", "-std=gnu99", audio]
            if name == "fast_memory":
                flags.append("-fno-builtin")
            if name == "pbkit_local":
                flags += includes(lib, "pbkit")
            flags += includes(movie, "decoder_config decoder_vendor/libmpeg2-0.5.1/include")
        else:
            flags = OPT + [audio] + includes(front, "xbox native")
            flags += "-std=c++17 -fno-exceptions -fno-rtti -DXBOX".split()
            flags += includes(lib, "sdl/SDL2/include usb/libusbohci/inc usb/libusbohci_xbox") + [USB]
        rows.append((name, src, flags))
    compile_program(work, lib, rows, BOOT_LIBS, ["-opt:ref", "-opt:noicf"])


def client(work, sdk, zone, dual):
    import iso_sdk

    lib = sdk / "lib"
    src = (lib / "pbkit/pbkit.c").read_bytes()
    if hashlib.sha256(src).hexdigest() != iso_sdk.PBKIT:
        raise ValueError("Unexpected Xbox display driver")
    src = src.replace(b"static void pb_vbl_handler(void)\n",
                      b'#include "flip_release.inc"\nstatic void pb_vbl_handler(void)\n')
    src = src.replace(b"if (pb_BackBufferbReady[next]==1)",
                      b"if (pb_BackBufferbReady[next]==1 && allow_display_release(next))")
    if src.count(b'#include "flip_release.inc"') != 1 or src.count(b"allow_display_release(next)") != 1:
        raise ValueError("Display release integration failed")
    (work / "frontiers_display.c").write_bytes(src)
    (work / "vs.inl").write_bytes(execute(work, "vp20compiler.exe", ["field.vp"]))
    common = includes(lib, "winapi/winmm usb/libusbohci/inc usb/libusbohci_xbox") + [USB]
    common += includes(lib, "zlib/zlib") + ["-DZ_SOLO"]
    common += ["-isystem", lib / "libjpeg/libjpeg-turbo"]
    common += includes(lib, "libjpeg net/lwip/src/include net/nforceif/include net/nvnetdrv sdl/SDL2/include")
    common += ["-DXBOX"] + includes(lib, "sdl sdl/SDL_ttf sdl/SDL_ttf/external/freetype-2.4.12/include")
    common += ["-DXBOX"] + includes(lib, "sdl/SDL2_image")
    common += ["-DLOAD_" + ext for ext in "BMP GIF JPG LBM PCX PNG PNM SVG TGA XCF XPM XV XXX".split()]
    options = ["-DXBOX"] + OPT + includes(zone, ".")
    cflags = common[:6] + includes(lib, "libpng/libpng libpng") + common[6:]
    cflags += [f"-DEQOA_AC97_ANALOG_ONLY={int(not dual)}"] + options
    cflags += ["-std=gnu11"] + includes(work, ".")
    cflags += "-DBR_RDRAND=0 -DBR_USE_WIN32_RAND=0 -DBR_USE_WIN32_TIME=0 -DBR_AES_X86NI=0 -DBR_SSE2=0".split()
    cxx = common + options + "-std=c++17 -fno-exceptions -fno-rtti".split()
    rows = []
    for file in sorted(work.glob("*.c")) + sorted(work.glob("*.cpp")):
        flags = list(cflags if file.suffix == ".c" else cxx)
        if file.stem == "frontiers_display":
            flags += includes(lib, "pbkit")
        rows.append((file.stem, file.name, flags))
    compile_program(work, lib, rows, GAME_LIBS, ["-include:_automount_d_drive", "network.lib"])
