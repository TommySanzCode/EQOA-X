# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collect the licenses from the server build's local Go and Cargo caches.

Call after compiling the three Go programs and the session executable. All
lookups are offline. The manager's packager supplies project and tool notices.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

TARGET = "x86_64-pc-windows-gnu"
TERMS = ("license", "licence", "copying", "notice", "copyright", "unlicense")


def _terms(root):
    return [f for f in sorted(root.iterdir())
            if f.name.lower().startswith(TERMS) and f.is_file() and not f.is_symlink()]


def _copy(files, directory, name):
    if not files:
        raise RuntimeError(f"Missing license for {name}. Inspect its cached upstream source.")
    if not re.fullmatch(r"[A-Za-z0-9_+.@-]+", name) or name in (".", ".."):
        raise ValueError(f"Invalid package name {name!r}")
    out = directory / name
    out.mkdir(parents=True, exist_ok=True)
    for f in files:
        if f.is_symlink() or not f.is_file() or not f.stat().st_size:
            raise ValueError(f"Invalid license file for {name}: {f.name}")
        shutil.copyfile(f, out / f.name)


def _rust(xbox, out):
    args = ["cargo", "+stable-" + TARGET, "metadata", "--locked", "--offline",
            "--format-version", "1", "--filter-platform", TARGET]
    data = json.loads(subprocess.check_output(args, cwd=xbox / "host"))
    packages = {p["name"]: p for p in data["packages"]}
    listing = []
    for pkg in data["packages"]:
        # Local crates fall under the three project notices in the parent folder.
        if not pkg["source"]:
            continue
        name = pkg["name"] + "-" + pkg["version"]
        root = Path(pkg["manifest_path"]).parent
        files = _terms(root)
        if pkg["license_file"]:
            p = (root / pkg["license_file"]).resolve(strict=True)
            if p.is_relative_to(root.resolve()) and p not in files:
                files.append(p)
        attribution = pkg["license"] or pkg["license_file"] or "See license file"
        # This workspace crate ships only its SPDX declaration. Its parent
        # crate and matching derive crate carry the repository's two licenses.
        if not files and name == "asn1-rs-impl-0.2.0":
            parent = packages["asn1-rs"]
            if (pkg["repository"] != parent["repository"] or
                    pkg["authors"] != parent["authors"] or pkg["license"] != "MIT/Apache-2.0"):
                raise ValueError("Review asn1-rs-impl license metadata.")
            files = _terms(Path(parent["manifest_path"]).parent)
            attribution += " (license texts from the same asn1-rs repository)"
        _copy(files, out / "rust", name)
        listing.append(f"{name}   {attribution}   {pkg['repository'] or ''}")
    return sorted(listing)


def _go(xbox, out):
    local = xbox / "server/local"
    from prepare import SERVER_DIR
    project = local / SERVER_DIR.name
    env = os.environ.copy()
    env.update(GOWORK="off", GOFLAGS="", CGO_ENABLED="0", GOPROXY="off",
               GOOS="windows", GOARCH="amd64")
    exe = local / "go/bin/go.exe"
    if exe.is_file():
        env.update(GOROOT=str(local / "go"), GOMODCACHE=str(local / "mod"),
                   GOCACHE=str(local / "cache"), GOPATH=str(local / "gopath"),
                   GOTOOLCHAIN="local", GOENV="off")
    else:
        exe = shutil.which("go")
        if not exe:
            raise FileNotFoundError("Go is required to locate the cached server modules.")
    vendored = (project / "vendor/modules.txt").is_file()
    mode = "-mod=vendor" if vendored else "-mod=readonly"
    # Identify modules used by the Windows programs, including indirect imports.
    # Avoid including unrelated modules that merely share the same cache.
    fmt = "{{if .Module}}{{.Module.Path}}|{{.Module.Version}}|{{.Module.Dir}}{{end}}"
    args = [exe, "list", mode, "-buildvcs=false", "-deps", "-f", fmt,
            "./cmd/gameserver", "./cmd/modelbake", "./cmd/groundbake", "./cmd/worldbuild"]
    records = subprocess.check_output(args, cwd=project, env=env, encoding="utf-8")
    listing = []
    for row in sorted(set(records.splitlines())):
        if not row:
            continue
        module, version, directory = row.split("|")
        if module in ("github.com/eqoa/server", "github.com/eqoa/pkg"):
            continue
        name = module.replace("/", "_") + "@" + version
        if not vendored and not directory:
            raise RuntimeError(f"Compile the server first to cache {module}.")
        root = project / "vendor" / module if vendored else Path(directory)
        _copy(_terms(root), out / "go", name)
        listing.append(f"{name}   {module} {version}")
    return listing


def collect(xbox_path: Path, dest_notices_path: Path):
    xbox = xbox_path.resolve(strict=True)
    target = dest_notices_path.resolve()
    rust, go = _rust(xbox, target), _go(xbox, target)
    if not rust or not go:
        raise RuntimeError("Incomplete dependency notices.")
    index = ["Rust packages", "", *rust, "", "Go modules", "", *go, ""]
    (target / "Dependencies.txt").write_text("\n".join(index), encoding="utf-8")
    print(f"Dependency notices: {len(rust)} Rust packages, {len(go)} Go modules.")
