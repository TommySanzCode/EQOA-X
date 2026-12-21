"""Prepare the pinned original Xbox SDK and build tools in an isolated source tree.

The host PC needs Git for Windows and an existing MSYS2 MINGW64 installation.
No pacman commands, system changes or edits to the optional cache are made.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import configparser
import hashlib
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


MSYS = Path("C:/msys64")
SDK = Path("reverse_engineering/vendor/nxdk")
SAMPLE = Path("reverse_engineering/native_prototype/nxdk_build/build_sample.py")
NXDK_URL = "https://github.com/XboxDev/nxdk.git"
PBKIT = "07323e1b5e7c3f3206868ed0b6b91ed3afe445bfc571d628fbd3bceedbba3e2a"
PACKAGES = ("make bash findutils grep sed coreutils mingw-w64-x86_64-gcc "
            "mingw-w64-x86_64-clang mingw-w64-x86_64-llvm-tools mingw-w64-x86_64-lld")


def check(root: Path) -> None:
    """Check installed host tools and source prerequisites without fetching or building."""
    root = Path(root).resolve()
    if os.name != "nt":
        raise RuntimeError("The Xbox build requires Windows and MSYS2 MINGW64.")
    if not shutil.which("git"):
        raise RuntimeError("Install Git for Windows and make git.exe available on PATH.")
    for path in (SAMPLE, "xbox/fetch_network.py", "xbox/network/build.py", "xbox/network/jent_nxdk.h"):
        if not (root / path).is_file():
            raise RuntimeError(f"Incomplete source folder, missing {path}")
    missing = []
    for folder, tools in (
        ("usr/bin", "bash make sh grep find sed sha256sum uname"),
        ("mingw64/bin", "cc c++ clang clang++ llvm-lib llvm-dlltool lld"),
    ):
        missing.extend(f"{folder}/{tool}.exe" for tool in tools.split()
                       if not (MSYS / folder / (tool + ".exe")).is_file())
    if missing:
        raise RuntimeError(f"Missing MSYS2 tools under {MSYS}: {', '.join(missing)}. "
                           f"Install the MINGW64 prerequisites with pacman -S --needed {PACKAGES}")
    short_posix = runpy.run_path(str(root / SAMPLE))["short_posix"]
    # The nxdk makefiles pass paths through both make and an MSYS2 shell.
    if not re.fullmatch(r"/[a-z]/[a-zA-Z0-9/_.~-]+", short_posix(root / "xbox")):
        raise RuntimeError("Use a short local build directory such as C:/EQOAX/work.")


def _git(path: Path, *args, local_only=False) -> str:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    if local_only:
        env["GIT_ALLOW_PROTOCOL"] = "file"
    cmd = ["git", "-c", "core.autocrlf=false", "-c", "core.longpaths=true", "-C", path, *args]
    p = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, encoding="utf-8", errors="replace", timeout=600)
    if p.returncode:
        raise RuntimeError(f"git {args[0]} in {path} failed. {p.stderr.strip()[-1200:]}")
    return p.stdout.strip()


def _verify(path: Path, pin: str) -> None:
    if not (path / ".git").exists() or _git(path, "rev-parse", "HEAD") != pin:
        raise RuntimeError(f"{path} must be a separate checkout at {pin}. Use an empty build folder.")
    modified = _git(path, "diff", "--name-only", "--ignore-submodules=all", "HEAD", "--")
    if modified:
        raise RuntimeError(f"Modified dependency in {path}: {modified.splitlines()[0]}")


def _checkout(root, relative, url, pin, offline, cache_root):
    """Fetch into a sibling folder, validate, then publish the checkout. Keep retries safe."""
    if not re.fullmatch(r"[0-9a-f]{40}", pin):
        raise RuntimeError(f"Bad source pin for {relative}")
    path = root / relative
    if (path / ".git").exists():
        _verify(path, pin)
        return
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise RuntimeError(f"Will not overwrite {path}. Use a fresh build directory.")
    cached = cache_root / relative if cache_root else None
    use_cache = cached is not None and (cached / ".git").exists()
    if offline and not use_cache:
        raise RuntimeError(f"Offline build needs the {relative} checkout at {pin} in the cache.")
    source = str(cached) if use_cache else url
    path.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="sdk-", dir=path.parent) as tmp:
        work = Path(tmp) / "checkout"
        work.mkdir()
        _git(work, "init", "--quiet")
        _git(work, "config", "core.autocrlf", "false")
        _git(work, "config", "core.longpaths", "true")
        _git(work, "remote", "add", "origin", url)
        # BearSSL also supports older Git servers without shallow fetch.
        if not use_cache and url.startswith("https://www.bearssl.org/"):
            _git(work, "fetch", "--quiet", "--no-tags", "origin")
        else:
            _git(work, "fetch", "--quiet", "--no-tags", "--no-recurse-submodules",
                 "--depth=1", "--", source, pin, local_only=use_cache)
        _git(work, "checkout", "--quiet", "--detach", pin)
        _verify(work, pin)
        # Git creates empty directories for submodules. Never remove a nonempty path.
        if path.exists():
            path.rmdir()
        work.rename(path)


def _modules(sdk):
    """Read the gitlinks and URLs from the pinned tree, not a local branch or remote HEAD."""
    pins = {name: rev for rev, name in re.findall(
        r"^160000 commit ([0-9a-f]{40})\t(.+)$", _git(sdk, "ls-tree", "-r", "HEAD"), re.M)}
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string(_git(sdk, "show", "HEAD:.gitmodules"))
    modules = []
    for key in cfg.sections():
        name, url = cfg[key]["path"], cfg[key]["url"]
        if (name not in pins or ".." in Path(name).parts or not re.fullmatch(r"[a-zA-Z0-9_/-]+", name)
                or name.startswith("/") or not url.startswith("https://github.com/")):
            raise RuntimeError(f"Unexpected nxdk dependency {name}")
        modules.append((SDK / name, url, pins.pop(name)))
    if pins or not modules:
        raise RuntimeError("The nxdk submodule manifest does not match its source tree.")
    return modules


def _build_sdk(root, sdk, short_posix):
    # Building the SDL sample pulls in all libraries used by both XBEs and links
    # a small test executable. The gameplay build also needs vp20compiler up front.
    env = dict(os.environ, MSYSTEM="MINGW64", CHERE_INVOKING="1", EQOA_NXDK_DIR=short_posix(sdk))
    env["PATH"] = str(MSYS / "mingw64/bin") + os.pathsep + env["PATH"]
    script = r"""
set -euo pipefail
export NXDK_DIR="$EQOA_NXDK_DIR"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
sample="$NXDK_DIR/samples/sdl"
cd "$sample"
clang --version
make -j4 NXDK_DIR="$NXDK_DIR" CURDIR="$sample" GEN_XISO= vp20compiler all
"""
    log = root / "xbox/build/sdk.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb") as out:
        proc = subprocess.run([MSYS / "usr/bin/bash.exe", "--login", "-c", script],
                              cwd=sdk, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=1800)
    if proc.returncode:
        raise RuntimeError(f"nxdk build failed. See {log}\n{log.read_text(errors='replace')[-2000:]}")
    for file in ("tools/cxbe/cxbe.exe", "tools/vp20compiler/vp20compiler.exe",
                 "lib/libSDL2.lib", "lib/libpbkit.lib", "lib/libnxdk_net.lib", "lib/nxdk_usb.lib"):
        if not (sdk / file).is_file():
            raise RuntimeError(f"nxdk did not produce {file}. See {log}")
    if (sdk / "samples/sdl/bin/default.xbe").read_bytes()[:4] != b"XBEH":
        raise RuntimeError(f"nxdk sample did not produce a valid XBE header. See {log}")


def install(root: Path, *, offline=False, cache_root=None) -> None:
    """Prepare pinned sources and build inside root. The cache only supplies Git objects."""
    root = Path(root).resolve()
    check(root)
    cache = Path(cache_root).resolve() if cache_root is not None else None
    if cache == root:
        raise RuntimeError("The source cache must be separate from the build directory.")
    sample = runpy.run_path(str(root / SAMPLE))
    print("Preparing nxdk and the Xbox network sources", flush=True)
    _checkout(root, SDK, NXDK_URL, sample["REVISION"], offline, cache)
    sdk = root / SDK
    if hashlib.sha256((sdk / "lib/pbkit/pbkit.c").read_bytes()).hexdigest() != PBKIT:
        raise RuntimeError("pbkit.c differs from the Xbox renderer's expected source. Check LF line endings.")
    modules = _modules(sdk)
    net = runpy.run_path(str(root / "xbox/fetch_network.py"))["DEPS"]
    jobs = modules + [(Path("xbox/vendor") / name, url, pin) for name, url, pin in net]
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = [pool.submit(_checkout, root, *job, offline, cache) for job in jobs]
        for task in tasks:
            task.result()
    _git(sdk, "submodule", "init", "--quiet")
    print("Building the nxdk tools and Xbox libraries", flush=True)
    _build_sdk(root, sdk, sample["short_posix"])
    subprocess.run([sys.executable, "-B", root / "xbox/network/build.py"], cwd=root,
                   check=True, timeout=900)
    network = root / "xbox/build/network/network.lib"
    if not network.is_file() or network.stat().st_size == 0:
        raise RuntimeError(f"Missing Xbox network library at {network}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="only check host prerequisites")
    parser.add_argument("--offline", action="store_true", help="never download missing sources")
    parser.add_argument("--cache-root", type=Path, help="reuse git sources from a separate EQOA-X tree")
    args = parser.parse_args()
    here = Path(__file__).resolve().parents[1]
    if args.check:
        check(here)
        print("Xbox host build prerequisites found.")
    else:
        install(here, offline=args.offline, cache_root=args.cache_root)
