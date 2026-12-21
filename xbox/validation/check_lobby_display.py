"""Render the Xbox connection screens on a synthetic, offline session."""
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
NATIVE = XBOX.parent / "reverse_engineering/native_prototype"
DATA = XBOX / "dist/playtests/Build-05/EQOA/data"
sys.path.insert(0, str(XBOX))
from boot import lobby, platform_text


def snapshot():
    records = HERE / "runs/boot-focus/fix08a/records"
    src = records / "reviewed"
    files = json.loads((records / "client.json").read_bytes())["sources"]
    for name, expected in files.items():
        if name.startswith("xbox/src/"):
            image = (src / Path(name).name).read_bytes()
            if hashlib.sha256(image).hexdigest() != expected:
                raise ValueError("08a snapshot mismatch " + name)
    return src


def stage(src, work):
    # Use the actual title renderer, data, and controller glyphs. Replace only
    # the device file adapter, rather than treating a prior screenshot as art.
    for source in lobby.inputs(NATIVE):
        shutil.copyfile(source, work / source.name)
    bank = lobby.stage(work, NATIVE)
    if bank != (DATA / "title.ui").read_bytes():
        raise ValueError("Release title bank disagrees with extracted assets")
    shutil.copyfile(src / "lobby.cpp", work / "lobby.cpp")
    shutil.copyfile(HERE / "lobby_disk.hpp", work / "disk.hpp")
    shutil.copyfile(XBOX / "content/ui_data.hpp", work / "ui_data.hpp")
    platform_text.stage_client_words(work / "ui_data.hpp")

    field = (src / "field.cpp").read_text()
    servers = (src / "servers.inc").read_text()
    portrait = (src / "portrait.inc").read_text()
    build08b = "#define LOBBY_WORLD_ORDER\n" if "lobby_ui::uses_title(" in field else ""
    if "void controller_warning(" in (src/"lobby_display.hpp").read_text():build08b+="#define LOBBY_CONTROLLER\n"
    (work / "layers.inc").write_text(build08b + field[field.index("enum class Page"):field.index("struct Game {")])
    # Isolate the presentation code from socket and UDATA functions.
    code = [
        servers[:servers.index("void clear_login(")],
        servers[servers.index("void host_text("):servers.index("bool save_servers(")],
        servers[servers.index("void server_address_line("):],
        portrait[portrait.index("void draw_shards("):],
        field[field.index("bool letters_only("):field.index("void finish_edit_line(")],
        field[field.index("constexpr const char keys["):field.index("void type()")],
        field[field.index("void editing("):field.index('#include "roster_display.hpp"') if '#include "roster_display.hpp"' in field else field.index("void draw_create(")],
        field[field.index("void pregame_draw("):field.index("void bar(")],
    ]
    if "bool pending_login=" in servers:
        code.extend([
            "void secure_erase(void *p,size_t n){memset(p,0,n);}",
            "void root(Page v){l={v};} unsigned last_bookmark(){return 0;}",
            servers[servers.index("void clear_login("):servers.index("bool server_address(")],
            servers[servers.index("void login_screen("):servers.index("void edit_host(")],
            "void reject_login(){"+field[field.index("        hosts.retry_login=hosts.pending_login"):field.index("        g.pressed=0;g.initial=true;return;",field.index("        hosts.retry_login=hosts.pending_login"))]+"}",
        ])
    (work / "display.inc").write_text("\n".join(code))


def check(src, out):
    compiler = Path("C:/msys64/mingw64/bin/g++.exe")
    if not compiler.exists():
        compiler = Path(shutil.which("g++") or "g++")
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ["PATH"])
    with TemporaryDirectory(dir=HERE) as temp:
        work = Path(temp)
        stage(src, work)
        inputs = [work / file for file in ("lobby.cpp", "gs_math.cpp", "title_animation.cpp", "scene_blit.cpp")]
        subprocess.run([compiler, "-std=c++17", "-O2", "-Wall", "-Wno-misleading-indentation",
                        "-Wno-unused-function", # stripped scene_blit.cpp includes unused pixel helpers
                        "-I", work, "-I", NATIVE / "main_menu/assets", "-I", src,
                        *inputs, HERE / "check_lobby_display.cpp", "-o", work / "check.exe"],
                       env=env, check=True, timeout=80)
        subprocess.run([work / "check.exe", DATA / "ui.pix", DATA / "title.ui"],
                       cwd=work, env=env, check=True, timeout=30)
        if out:
            out.mkdir(parents=True, exist_ok=False)
            for path in sorted(work.glob("*.bgra")):
                picture = Image.frombytes("RGB", (640, 480), path.read_bytes(), "raw", "BGRX")
                picture.save(out / (path.stem + ".png"))
            print(len(list(out.glob("*.png"))), "desktop previews in", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Write synthetic 640 x 480 RGB captures to a new folder")
    parser.add_argument("--baseline", action="store_true", help="Use the frozen Build 08a client snapshot")
    args = parser.parse_args()
    check(snapshot() if args.baseline else XBOX / "src", args.out)
