"""Build an original Xbox folder from a user-selected Frontiers PS2 ISO."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import time

import iso_sdk

ROOT = Path(__file__).resolve().parents[1]
DISC_SIZE = 3_056_369_664
GIB = 1024**3
RUST = "stable-x86_64-pc-windows-gnu"


def choose_iso():
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError as exc:
        raise RuntimeError("Drop the ISO onto Build Xbox.cmd or pass its path on the command line.") from exc
    parent = tk.Tk()
    parent.withdraw()
    try:
        result = filedialog.askopenfilename(parent=parent, title="Choose your Frontiers PS2 ISO",
                                            filetypes=[("Disc image", "*.iso"), ("All files", "*")])
    finally:
        parent.destroy()
    if not result:
        raise SystemExit("No image selected.")
    return Path(result)


def inputs(source):
    manifest = source / "xbox/conversion/inputs.txt"
    for line in manifest.read_text(encoding="utf8").splitlines():
        path = PurePosixPath(line)
        if not line or path.is_absolute() or ".." in path.parts or ":" in line or "\\" in line:
            raise ValueError("Invalid source list entry")
        src = source / path
        if not src.is_file() or src.is_symlink() or not src.resolve().is_relative_to(source):
            raise FileNotFoundError(f"Missing source file {line}. Extract the entire source ZIP first.")
        yield path


def tools(offline):
    if sys.version_info < (3, 11) or sys.maxsize < 2**32:
        raise RuntimeError("Install 64-bit Python 3.11 or newer.")
    if os.name != "nt":
        raise RuntimeError("The Xbox compiler currently runs on Windows.")
    if not shutil.which("rustup"):
        raise RuntimeError("Install Rust with rustup, then run rustup toolchain install " + RUST)
    env = os.environ.copy()
    env.update(RUSTUP_TOOLCHAIN=RUST, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    for key in ("CARGO_TARGET_DIR", "CARGO_BUILD_TARGET", "RUSTFLAGS", "PYTHONPATH"):
        env.pop(key, None)
    for tool in ("cargo", "rustc"):
        find = subprocess.run(["rustup", "which", "--toolchain", RUST, tool],
                              capture_output=True, text=True, env=env)
        if find.returncode:
            raise RuntimeError("Install the Rust GNU toolchain with rustup toolchain install " + RUST)
    # Rust's GNU toolchain also bundles DLLs used by GCC. Resolve MSYS2's
    # matching runtime first and let the rustup shims select the toolchain.
    env["PATH"] = str(iso_sdk.MSYS / "mingw64/bin") + os.pathsep + env["PATH"]
    probe = subprocess.run([iso_sdk.MSYS / "mingw64/bin/gcc.exe", "-E", "-x", "c", "-"],
                           input=b"", capture_output=True, env=env)
    if probe.returncode:
        raise RuntimeError("MSYS2 GCC could not preprocess C. Check the MINGW64 compiler installation.")
    if offline:
        env.update(CARGO_NET_OFFLINE="true", GIT_ALLOW_PROTOCOL="file")
    return env


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def publish(root, destination):
    """Check the final transfer copy before giving the folder its public name."""
    source = root / "xbox/dist/EQOA"
    expected = json.loads((source.parent / "transfer.json").read_text(encoding="utf8"))
    files = sorted(p for p in source.rglob("*") if p.is_file())
    if len(files) != 317 or set(expected) != {p.relative_to(source).as_posix() for p in files}:
        raise ValueError("Unexpected Xbox file set")
    if destination.exists():
        raise FileExistsError(f"Choose a new output directory. {destination} already exists.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="eqoa-transfer-", dir=destination.parent) as tmp:
        package = Path(tmp) / "result"
        for file in files:
            name = file.relative_to(source)
            if file.is_symlink() or not file.resolve().is_relative_to(source.resolve()):
                raise ValueError(f"Unsafe output {name}")
            target = package / "EQOA" / name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(file, target)
            if sha(target) != expected[name.as_posix()]:
                raise ValueError(f"Transfer verification failed for {name}")
        sums = "".join(f"{h}  EQOA/{k}\n" for k, h in sorted(expected.items()))
        (package / "SHA256SUMS.txt").write_text(sums, encoding="ascii")
        # Windows may briefly hold a handle on a freshly scanned file in
        # this directory. Retry only transient sharing/access errors. Never
        # replace an existing output, even if it appeared during the wait.
        for attempt in range(11):
            if destination.exists():
                raise FileExistsError(f"Choose a new output directory. {destination} already exists.")
            try:
                package.rename(destination)
                break
            except OSError as exc:
                if getattr(exc, 'winerror', None) not in (5, 32, 33) or attempt == 10:
                    raise
                time.sleep(min(.1 * 2**attempt, 1.0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", nargs="?", type=Path, help="omit to open the file picker")
    parser.add_argument("--output", type=Path, default=ROOT / "XboxBuild", help="new output folder")
    parser.add_argument("--work", type=Path, help="keep intermediates in this new, empty folder")
    parser.add_argument("--buttons", type=Path, help="optional custom controller PNG directory")
    parser.add_argument("--cache-root", type=Path, help="trusted prepared source tree for dependencies")
    parser.add_argument("--offline", action="store_true", help="require cached dependencies")
    parser.add_argument("--check", action="store_true", help="check source and tools without building")
    a = parser.parse_args()
    source_files = list(inputs(ROOT))
    env = tools(a.offline)
    opts = []
    if a.offline:
        opts.append("--offline")
    for flag, folder in (("--cache-root", a.cache_root), ("--buttons", a.buttons)):
        if folder:
            folder = folder.resolve(strict=True)
            if not folder.is_dir():
                raise NotADirectoryError(folder)
            opts.extend([flag, folder])
    dest = a.output.resolve()
    if a.check:
        iso_sdk.check(ROOT)
        print(f"Found the Windows build tools and {len(source_files)} source inputs.")
        if not a.iso:
            return
    elif dest.exists():
        raise FileExistsError(f"{dest} already exists. Rename it or pass a new --output path.")
    iso = (a.iso or choose_iso()).resolve(strict=True)
    if not iso.is_file() or iso.stat().st_size != DISC_SIZE:
        raise ValueError("Expected the uncompressed 3,056,369,664-byte North American Frontiers PS2 ISO.")
    if a.check:
        from runpy import run_path
        if sha(iso) != run_path(str(ROOT / "tools/disc.py"))["EXPECTED"]:
            raise ValueError("Unsupported ISO revision")
        print("Disc hash verified.")
        return
    if a.work:
        work = a.work.resolve()
        if work.is_relative_to(dest) or dest.is_relative_to(work):
            raise ValueError("Use separate build and output folders.")
        work.mkdir(parents=True, exist_ok=False)
        scratch = contextlib.nullcontext(work)
    else:
        scratch = tempfile.TemporaryDirectory(prefix="EQOAX-")
    with scratch as directory:
        root = Path(directory).resolve()
        parent = next(p for p in dest.parents if p.exists())
        same_drive = parent.drive.casefold() == root.drive.casefold()
        if shutil.disk_usage(root).free < (12 if same_drive else 9)*GIB or shutil.disk_usage(parent).free < 3*GIB:
            raise RuntimeError("Allow 12 GiB free, or 9 GiB for work plus 3 GiB for a separate output drive.")
        for rel in source_files:
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        iso_sdk.check(root)
        print("[1/8] Checking and extracting the original disc", flush=True)
        subprocess.run([sys.executable,"-B","tools/disc.py","--iso",iso], cwd=root, env=env, check=True)
        # Use a private import directory if the PC has no compatible image or array libraries.
        have_art_libs = subprocess.run([sys.executable, "-c", "from PIL import Image, ImageDraw; import numpy; Image.Transpose; assert tuple(map(int,numpy.__version__.split('.')[:2])) >= (1,26)"],
                                     env=env, cwd=root, capture_output=True)
        if have_art_libs.returncode:
            if a.offline:
                raise RuntimeError("Offline builds require Pillow 11.3 or newer and NumPy 1.26 or newer.")
            packages = root / "packages"
            subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                            "--target", packages, "Pillow>=11.3,<13", "numpy==1.26.4" if sys.version_info[:2] < (3,13) else "numpy>=2.1,<3"], cwd=root, env=env, check=True)
            env["PYTHONPATH"] = str(packages)
        subprocess.run([sys.executable, "-B", "-u", "xbox/iso_pipeline.py", "--iso", iso, *opts],
                       cwd=root, env=env, check=True)
        print("[8/8] Copying and verifying your Xbox folder", flush=True)
        publish(root, dest)
    print(f"\nReady. Transfer the entire folder to your Xbox:\n{dest / 'EQOA'}")
    print("Launch default.xbe. Keep the two XBE files and all subfolders together.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as err:
        sys.exit(f"\nBuild stopped. {err}")
