"""Prepare pinned PC server inputs and a read-only LAVASTM snapshot for nxdk."""
from __future__ import annotations

import argparse
import gzip
from hashlib import sha256
import json
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import urllib.request
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / "local"
SERVER = "00ad21714794cb5a2582e9a14d8d019582bde804"
SERVER_DIR = LOCAL / ("eqoa-server-" + SERVER[:7])
SERVER_ZIP = SERVER_DIR.name + ".zip"
ESF = "87b79805071076ba45d55834110be9533a2d4f9b"
GO = "go1.27.5.windows-amd64.zip"
DB_GZ = "eqoa-open-20261217.db.gz"
DB_SHA = "de2a87cd14173965e058dde96b48fd86c27a7feeb7da245f5a6993e429aef0b5"
BASE = "https://codeload.github.com/DabDavis"
# Keep the historical spawn-export fixture reproducible. Fresh worlds use
# the newer database, independently of the conversion test fixture.
WORLD_GZ = "eqoa-open-20261219.db.gz"
WORLD_SHA = "4f626e8b8b0637aba4e7966e922a95ff36b0e666f0a878108ce3a67ed4d957b1"
ARCHIVES = {
    WORLD_GZ: (f"https://github.com/DabDavis/eqoa-server/releases/download/open-db-20261219/{WORLD_GZ}",
               "8dcdc2a16274054e8afa199f9922fd3ee75e973084357244ad2724f939d5541b"),
    DB_GZ: (f"https://github.com/DabDavis/eqoa-server/releases/download/open-db-20261217/{DB_GZ}",
            "dfb74024e0d84771cfbbe06db80c16d1ed9fa0a89c535cd5023ac7bc1217461e"),
    SERVER_ZIP: (f"{BASE}/eqoa-server/zip/{SERVER}",
                        "c2d983b17c1e6d5ec757901c79a56f6a7c5829e1056553af0095d8f99653fa12"),
    "eqoa-esf-tools.zip": (f"{BASE}/eqoa-esf-tools/zip/{ESF}",
                           "a9220ddac739ecffac6cb2559348450e94718e05e4c45898a989cffa8f1adb4e"),
    GO: (f"https://go.dev/dl/{GO}",
         "d32fac0b088b92c35df5c230fd5e8a71f3b68c5196c5c53dd349cbcb989e1847"),
}


def digest(path: Path) -> str:
    h = sha256()
    with path.open("rb") as stream:
        for piece in iter(lambda: stream.read(1 << 20), b""):
            h.update(piece)
    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def archive(name, fetch):
    url, expected = ARCHIVES[name]
    path = LOCAL / name
    if not path.exists() and fetch:
        print("Fetching", name, flush=True)
        with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
            target = Path(tmp) / name
            with urllib.request.urlopen(url, timeout=120) as source, target.open("xb") as dest:
                shutil.copyfileobj(source, dest)
            require(digest(target) == expected, "Digest mismatch " + name)
            target.rename(path)
    require(path.is_file(), f"Missing {path}. Prepare with --fetch.")
    require(digest(path) == expected, "Digest mismatch " + name)
    return path


def unpack(name, prefix, directory, fetch):
    path = archive(name, fetch)
    folder = LOCAL / directory
    with ZipFile(path) as pack, tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
        target = Path(tmp) / "tree"
        existing = folder.exists()
        for info in pack.infolist():
            parts = PurePosixPath(info.filename).parts
            require(parts[0] == prefix and not stat.S_ISLNK(info.external_attr >> 16) and
                    all(p not in (".", "..") and ":" not in p and "\\" not in p for p in parts),
                    "Unexpected archive path")
            if info.is_dir():
                continue
            dest = (folder if existing else target).joinpath(*parts[1:])
            raw = pack.read(info)
            if existing:
                require(dest.read_bytes() == raw, f"Existing input changed {dest}")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as f:
                    f.write(raw)
        if not existing:
            target.rename(folder)
    return folder


def snapshot(path):
    require(digest(path) == DB_SHA, "Expected the pristine community database")
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1", uri=True)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        require(db.execute("PRAGMA quick_check").fetchall()==[("ok",)], "SQLite check failed")
        counts = {table:db.execute("SELECT count(*) FROM "+table).fetchone()[0]
                  for table in ("npcs", "quests", "itempattern", "spellpattern", "characters", "accountinfo")}
        require(counts["characters"] == counts["accountinfo"] == 0, "Non-empty player tables")
        # World ID 3 is LAVASTM in cmd/groundbake/main.go at the pinned revision.
        rows = db.execute("""SELECT id,modelid,x_coord,y_coord,z_coord,facing,npc_level,npc_name
                             FROM npcs WHERE world=3 ORDER BY id""").fetchall()
        require(len(rows) == 534 and len(set(row[0] for row in rows))==len(rows), "Spawn set")
        return counts, rows
    finally:
        db.close()


def header(rows):
    lines = [
        "/* Derived from DabDavis open-db-20261217. Static community spawn records only. */",
        "#ifndef EQOA_LAVA_NPCS_H", "#define EQOA_LAVA_NPCS_H",
        "typedef struct { unsigned int id, model; float x,y,z,facing; int level; char name[48]; } EqoaLavaNpc;",
        "#define EQOA_LAVA_NPC_COUNT %d" % len(rows),
        "static const EqoaLavaNpc eqoa_lava_npcs[EQOA_LAVA_NPC_COUNT] = {",
    ]
    for ident,model,x,y,z,facing,level,name in rows:
        require(0 <= ident < 2**32 and 0 <= model < 2**32 and 0 <= facing <= 255 and
                0 <= level < 2**31 and name.isascii() and name.isprintable() and len(name) < 48 and
                all(math.isfinite(v) for v in (x,y,z)), "Malformed spawn")
        coords = ",".join(format(float(v),".9e")+"f" for v in (x,y,z,facing))
        lines.append(f"    {{{ident}u,{model}u,{coords},{level},{json.dumps(name)}}},")
    return ("\n".join(lines+["};","#endif",""])).encode("ascii")


def prepare(fetch=False):
    LOCAL.mkdir(exist_ok=True)
    path = LOCAL / "eqoa.db"
    if not path.exists():
        raw = archive(DB_GZ, fetch)
        with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
            target = Path(tmp) / "eqoa.db"
            with gzip.open(raw, "rb") as source, target.open("xb") as dest:
                shutil.copyfileobj(source, dest)
            require(digest(target)==DB_SHA, "Database digest mismatch")
            target.rename(path)
    counts,rows = snapshot(path)
    payload = header(rows)
    output = LOCAL / "lava_npcs.h"
    if not output.exists():
        with output.open("xb") as f:
            f.write(payload)
    require(output.read_bytes()==payload, "Stale spawn header")
    print(json.dumps(dict(counts=counts,lava_npcs=len(rows),snapshot=sha256(payload).hexdigest())),flush=True)


def go_env():
    env = os.environ.copy()
    env.update(GOTOOLCHAIN="local", GOENV="off", GOWORK="off", GOFLAGS="", CGO_ENABLED="0",
               GOMODCACHE=str(LOCAL/"mod"), GOCACHE=str(LOCAL/"cache"), GOPATH=str(LOCAL/"gopath"),
               GOPROXY="https://proxy.golang.org", GOROOT=str(LOCAL/"go"))
    return env


def windows_overlay(server: Path):
    """Replace the Linux filesystem space query for this Windows build only."""
    source = server/"internal/gmweb/wiki_store.go"
    code = source.read_text(encoding="utf8")
    start = code.index("func diskFree(dir string) (int64, error) {")
    end = code.index("\n}", start)
    require(code.count('"syscall"')==1 and "syscall.Statfs(" in code[start:end],
            "Unexpected platform helper")
    patch = """func diskFree(dir string) (int64, error) {
    p, err := windows.UTF16PtrFromString(dir)
    if err != nil { return 0, err }
    var available uint64
    if err := windows.GetDiskFreeSpaceEx(p, &available, nil, nil); err != nil {
        return 0, err
    }
    return int64(available), nil"""
    adapted = code[:start].replace('"syscall"','"golang.org/x/sys/windows"')+patch+code[end:]
    replacement = LOCAL/"wiki_store_windows.go"
    replacement.write_text(adapted, encoding="utf8", newline="\n")
    overlay = LOCAL/"overlay.json"
    overlay.write_text(json.dumps({"Replace":{str(source):str(replacement)}}),encoding="utf8")
    return overlay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="download missing pinned public inputs")
    parser.add_argument("--sources",action="store_true",help="include server, ESF and Windows Go toolchain")
    parser.add_argument("--build",action="store_true",help="compile for the PC, retrieving Go dependencies")
    args = parser.parse_args()
    prepare(args.fetch)
    if args.sources or args.build:
        server = unpack(SERVER_ZIP,"eqoa-server-"+SERVER,SERVER_DIR.name,args.fetch)
        unpack("eqoa-esf-tools.zip","eqoa-esf-tools-"+ESF,"go-eqoa-esf-tools",args.fetch)
        go = unpack(GO,"go","go",args.fetch) / "bin" / "go.exe"
        print("Pinned archives verified.",flush=True)
    if args.build:
        overlay = windows_overlay(server)
        subprocess.run([go,"build","-overlay="+str(overlay),"-mod=readonly","-buildvcs=false","-trimpath","-o",
                        LOCAL/"gameserver.exe","./cmd/gameserver"], cwd=server,env=go_env(),check=True)
        subprocess.run([go,"mod","verify"],cwd=server,env=go_env(),check=True)
        print("gameserver.exe", digest(LOCAL/"gameserver.exe"))


if __name__=="__main__":
    main()
