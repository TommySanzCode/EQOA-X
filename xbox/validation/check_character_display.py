"""Exercise the Xbox character menus on a desktop without a server or GPU."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image

HERE = Path(__file__).resolve().parent
XBOX = HERE.parent
ASSETS = XBOX.parent / "reverse_engineering/native_prototype/main_menu/assets"
ATLAS = XBOX / "dist/playtests/Build-05/EQOA/data/ui.pix"
sys.path.insert(0, str(XBOX))
from boot import platform_text


def snapshot():
    records = HERE / "runs/boot-focus/fix08b/records"
    src = records / "reviewed"
    for name, expected in json.loads((records / "client.json").read_bytes())["sources"].items():
        if name.startswith("xbox/src/"):
            if hashlib.sha256((src / Path(name).name).read_bytes()).hexdigest() != expected:
                raise ValueError("08b snapshot mismatch " + name)
    return src


def stage(src, work):
    shutil.copyfile(XBOX / "content/ui_data.hpp", work / "ui_data.hpp")
    platform_text.stage_client_words(work / "ui_data.hpp")
    field = (src / "field.cpp").read_text()
    servers = (src / "servers.inc").read_text()
    modern = '#include "creation.inc"' in field

    def part(start, end, source=field):
        pos = source.index(start)
        return source[pos:source.index(end, pos)]

    # Compile the actual menu dispatch, controller routines and renderer.
    # Keep the console, in-world input and network code out of the binary.
    (work / "layers.inc").write_text(("#define CREATION_PAGES\n" if modern else "") +
                                    part("constexpr unsigned A=", "struct Game {"))
    code = [
        part("unsigned cycle(", "void focus_menu("),
        part("void go(", "void error("),
        part("constexpr unsigned saved_limit", "void clear_login(", servers),
        part("void host_text(", "bool save_servers(", servers),
        servers[servers.index("void server_address_line("):],
        ("bool creation_reply(unsigned n){auto number=[](const unsigned char*){return 875u;};"
         "const unsigned char b[4]={};"
         "auto format_notice=[](char *p,unsigned cap,unsigned id,const char*,int){snprintf(p,cap,\"%s\",word(id));};"
         "switch(unsigned(CREATE_ERROR)){" + part("case CREATE_ERROR:{", "case DISCONNECT_REASON:", (src / "session.cpp").read_text())
         + "}return true;}") if modern else "",
        "void replies(){",
        part("if(s.stage==CHAR_LIST)", "if(s.chat_at!="),
        "}",
        part("struct RaceRow", "void tell("),
        part("bool letters_only(", "void pregame()"),
        "void pregame(){switch(l.page){",
        part("case Page::people:", "const Entity *find("),
        part("Creature portrait;", "const Appearance *details("),
        part("void editing(", "void bar("),
        "void compose(Canvas &c,unsigned *p,unsigned stride,bool preview){",
        "if(g.inside)assert(false);",
        part("else if(l.page==Page::people||l.page==Page::create)", "if(g.inside&&!view.supported"),
        part("if(!g.inside&&(l.page==Page::people||l.page==Page::create))", "scene_phase(8);"),
        "}",
    ]
    (work / "character.inc").write_text("\n".join(code))


def check(src, out):
    compiler = Path("C:/msys64/mingw64/bin/g++.exe")
    if not compiler.is_file():
        compiler = Path(shutil.which("g++") or "g++")
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ["PATH"])
    with TemporaryDirectory(dir=HERE) as temp:
        work = Path(temp)
        stage(src, work)
        subprocess.run([compiler, "-std=c++17", "-O2", "-Wall", "-Wno-misleading-indentation",
                        "-fsanitize=undefined", "-fsanitize-undefined-trap-on-error",
                        "-Wno-unused-function", "-I", work, "-I", ASSETS, "-I", src,
                        HERE / "check_character_display.cpp", "-o", work / "check.exe"],
                       env=env, check=True, timeout=90)
        subprocess.run([work / "check.exe", ATLAS], cwd=work, env=env, check=True, timeout=45)
        if out:
            out.mkdir(parents=True, exist_ok=False)
            for path in sorted(work.glob("*.bgra")):
                image = Image.frombytes("RGB", (640, 480), path.read_bytes(), "raw", "BGRX")
                image.save(out / (path.stem + ".png"))
            print(len(list(out.glob("*.png"))), "desktop previews without the 3D actor in", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Save RGB captures to a new directory")
    parser.add_argument("--baseline", action="store_true", help="Use the frozen Build 08b sources")
    args = parser.parse_args()
    check(snapshot() if args.baseline else XBOX / "src", args.out)
