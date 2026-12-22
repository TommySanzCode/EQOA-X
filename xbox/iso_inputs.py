"""Pinned public inputs for the ISO builder. No player or host files are used."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
XBOX = ROOT / "xbox"
CLIENT = "eqoa-rust-client-vanilla"
ARCHIVE_HASH = "4cdee6de7588f2ab076ad4ef2573f1619122b72a9484c58090feaa3afcadf853"
BINS = ("interface", "rings", "actors", "disc", "atlas", "flora", "sound")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def prepare(offline=False, cache=None):
    import fetch_sources
    from server import prepare as seed
    rev = fetch_sources.REPOS[CLIENT]
    src = XBOX / "references"
    src.mkdir(exist_ok=True)
    note = src / (CLIENT + ".json")
    cached = cache / "xbox/references" if cache else None
    if not (src / CLIENT).exists():
        if cached and (cached / CLIENT).is_dir():
            # Only for a trusted offline source checkout. Never copy its compiled target.
            shutil.copyfile(cached / note.name, note)
            shutil.copytree(cached / CLIENT, src / CLIENT,
                            ignore=shutil.ignore_patterns(".git", "target", ".github"))
        elif not offline:
            fetch_sources.fetch(CLIENT, rev)
        else:
            raise FileNotFoundError("Offline conversion needs the pinned community Rust sources.")
    pin = json.loads(note.read_text(encoding="utf-8"))
    if pin["commit"] != rev or pin["sha256"] != ARCHIVE_HASH:
        raise ValueError("Wrong community reader revision or source archive checksum.")
    seed.LOCAL.mkdir(parents=True, exist_ok=True)
    for name in (seed.DB_GZ, seed.WORLD_GZ, seed.SERVER_ZIP, seed.GO):
        if cache and not (seed.LOCAL / name).exists():
            source = cache / "xbox/server/local" / name
            if source.is_file():
                shutil.copyfile(source, seed.LOCAL / name)
        seed.archive(name, not offline)
    seed.prepare(False)
    # Only the source builder needs a compiler. The standalone converter
    # includes this reader with the pinned recipes, no database or Go SDK.
    folder=seed.unpack(seed.SERVER_ZIP,"eqoa-server-"+seed.SERVER,seed.SERVER_DIR.name,False)
    go=seed.unpack(seed.GO,"go","go",False)/"bin/go.exe"
    import extra_worlds
    env=seed.go_env()
    env["GOPROXY"]="off"
    extra_worlds.tools(folder,go,env,XBOX/"host/target/release")


def cargo(offline=False):
    cmd = ["cargo", "build", "--locked", "--release", "--manifest-path", "xbox/host/Cargo.toml"]
    if offline:
        cmd.append("--offline")
    for name in BINS:
        cmd.extend(("--bin", name))
    subprocess.run(cmd, cwd=ROOT, check=True)


def tables():
    for name in ("starter_routes", "gear_levels"):
        subprocess.run([sys.executable, "-B", XBOX / "validation" / (name + ".py")],
                       cwd=ROOT, check=True)


def audio():
    program = "sound.exe" if os.name == "nt" else "sound"
    subprocess.run([XBOX / "host/target/release" / program], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-B", XBOX / "music.py"], cwd=ROOT, check=True)
