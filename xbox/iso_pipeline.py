"""Conversion steps run by from_iso.py inside its private build directory."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import iso_buttons
import iso_frontend
import iso_inputs
import iso_sdk
import iso_world

ROOT = Path(__file__).resolve().parents[1]
XBOX = ROOT / "xbox"
SOUND_AND_TABLES = {
    "dist/EQOA/data/sounds.bin":"b2488349ba5e315b15c193e50c6e0b45e124d2d8da9edff156f42dba29f58031",
    "dist/EQOA/data/sounds.idx":"727b1f62aa10dedd5ab83265dba7e0b19ef9308283a02aa280ac7770259f22ca",
    "dist/EQOA/data/title.ui":"dbdb391548123556168a27d824ec5b2c902f7c89c3d6b02fe0ad8cf85d8add98",
    "src/gear_levels.hpp":"1ef290ad26b8919fee0ed49dd98b07aa3e8963394f2b162e0f738a21ca3adf71",
    "src/starter_routes.hpp":"3fccbed2b75a69566d12e5ec311a7b6681a5d51bf77627d1eee8752841be59ef",
}


def runtime_manifest():
    """Check the delivery set against independent disc, world and compile records."""
    player = XBOX / "dist/EQOA"
    expected = {}
    for file, key in (("client","client_sha256"),("boot","xbe")):
        receipt = json.loads((XBOX / f"build/{file}.json").read_text())
        name = "client.xbe" if file == "client" else "default.xbe"
        binary = (player / name).read_bytes()
        if not binary.startswith(b"XBEH") or len(binary) < 1024**2:
            raise ValueError(f"Invalid Xbox executable {name}")
        if file == "client" and b"Graphics revision 0.15.1" not in binary:
            raise ValueError("Unexpected client version")
        expected[name] = receipt[key]
    import extra_worlds
    expected.update(extra_worlds.reference())
    streams = json.loads((XBOX / "iso_world.json").read_text())
    for k, h in streams.items():
        if k.startswith("xbox/dist/EQOA/"):
            expected[k.removeprefix("xbox/dist/EQOA/")] = h
    for k, h in SOUND_AND_TABLES.items():
        if k.startswith("dist/EQOA/"):
            expected[k.removeprefix("dist/EQOA/")] = h
        elif iso_inputs.digest(XBOX / k) != h:
            raise ValueError(f"Incorrect generated table {k}")
    disc = json.loads((ROOT / "analysis/disc.json").read_text(encoding="utf8"))
    for item in disc["files"]:
        src = item["path"].replace("\\","/")
        if src.upper().endswith(".BGM"):
            expected[src.removeprefix("MUSIC/")] = item["sha256"]
        elif src.upper() == "MOVIES/EQOA.PSS":
            expected["movies/eqoa.pss"] = item["sha256"]
    actual = {p.relative_to(player).as_posix() for p in player.rglob("*") if p.is_file()}
    if len(expected) != 317 or actual != set(expected):
        raise ValueError(f"Unexpected media inventory. Missing {set(expected)-actual}, extra {actual-set(expected)}")
    return expected


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--iso", type=Path, required=True)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--cache-root", type=Path)
    ap.add_argument("--buttons", type=Path)
    args = ap.parse_args()
    # Never reuse an existing game folder, build output or prior research tree.
    if any((XBOX / name).exists() for name in ("dist","content","build","server/local","references","vendor")):
        raise RuntimeError("Run Build Xbox.cmd from the source folder to create a fresh private build.")
    print("[2/8] Preparing the pinned community files and Xbox compiler")
    iso_inputs.prepare(args.offline, args.cache_root)
    with ThreadPoolExecutor(max_workers=1) as pool:
        sdk = pool.submit(iso_sdk.install, ROOT, offline=args.offline, cache_root=args.cache_root)
        print("[3/8] Building the seven disc converters")
        iso_inputs.cargo(args.offline)
        print("[4/8] Recreating startup, controller prompts, sound and music")
        iso_buttons.build(ROOT, args.buttons)
        iso_frontend.build(ROOT)
        iso_inputs.audio()
        print("[5/8] Converting the disc and community worlds, characters, foliage, UI and maps")
        iso_world.build(ROOT, iso=args.iso)
        import extra_worlds
        extra_worlds.convert(ROOT,args.iso)
        iso_inputs.tables()
        sdk.result()
    print("[6/8] Compiling the Xbox launcher and game client")
    for name in ("boot_build.py", "build.py"):
        subprocess.run([sys.executable, "-B", XBOX / name], cwd=ROOT, check=True)
    print("[7/8] Checking the complete file list and build records")
    files = runtime_manifest()
    (XBOX / "dist/transfer.json").write_text(json.dumps(files, indent=2), encoding="ascii")


if __name__ == "__main__":
    main()
