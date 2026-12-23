"""Build the original Xbox boot application and gather the original film and BGM."""
import argparse
import json
import os
import shutil
from tempfile import TemporaryDirectory
from build import BUILD, DIST, HERE, ROOT, SDK, NATIVE, digest, short_posix, run
from boot.stage import stage


def build(dual=False,*,compiler=None):
    BUILD.mkdir(exist_ok=True)
    dst = DIST/"EQOA"
    dst.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="obj-boot-",dir=HERE) as scratch:
        from pathlib import Path
        work = Path(scratch)
        stage(work, NATIVE, Path.as_posix if compiler else short_posix)
        dependencies=[NATIVE/path for path in (work/'source-dependencies.txt').read_text().splitlines()]
        if compiler:
            compiler.boot(work, SDK, NATIVE, dual)
        else:
            env = dict(os.environ, MSYSTEM='MINGW64',CHERE_INVOKING='1',
                       EQOA_NXDK_DIR=short_posix(SDK),EQOA_LINK_DIR=short_posix(work),
                       EQOA_AC97_ANALOG_ONLY="0" if dual else "1")
            env["PATH"] = r"C:\msys64\mingw64\bin;"+env["PATH"]
            log = BUILD/"boot.log"
            log.write_text("")
            run(["C:/msys64/usr/bin/bash.exe","--login",short_posix(work/"build.sh")],work,env,log)
        shutil.copyfile(work/"bin/default.xbe",dst/"default.xbe")
        shutil.copyfile(work/"main.map",BUILD/"boot.map")
        shutil.copyfile(work/"translation_units.tsv",BUILD/"boot-sources.tsv")
    files = ["movies/eqoa.pss"]+[f"bgm/BATTLE{i:02}.BGM" for i in range(1,9)]
    for name in files:
        (dst/name).parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT/"extracted"/name,dst/name)
    sources = [HERE/"boot_build.py",HERE/"src/launch.h",HERE/"src/song_state.hpp",HERE/"src/audio_bus.hpp",
               HERE/"src/pad_icons.h",HERE/"src/display_format.h",HERE/"src/native_tv.h"]+dependencies
    sources += sorted(p for p in (HERE/"boot").iterdir() if p.suffix in (".h",".hpp",".py",".inc",".cpp",".c"))
    front = NATIVE/"frontend_iteration9b/xbox"
    sources += [(front/line.split("\t")[1]).resolve() for line in (front/"translation_units.tsv").read_text().splitlines()]
    sources += [front/"build.sh",front/"translation_units.tsv"]
    summary=dict(audio="paired" if dual else "analog-stereo",assets={p:digest(dst/p) for p in files},
                 sources={p.relative_to(ROOT).as_posix():digest(p) for p in sources},
                 xbe=digest(dst/"default.xbe"))
    (BUILD/"boot.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("Boot XBE and disc media staged",dst)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dual',action='store_true',
        help='For a console with both AC97 outputs. Requires real S/PDIF DMA progress.')
    build(parser.parse_args().dual)
