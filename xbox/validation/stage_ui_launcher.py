"""Build a private Xbox launcher, validate it against Build 05 and leave player installs alone."""
import argparse
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
XBOX = HERE.parent
sys.path.insert(0, str(XBOX))
import boot_build
from verify_release import check, digest

BASE = XBOX / "dist/playtests/Build-05"
LAB = HERE / "runs/boot-focus"
ORIGINAL_XBE = "6d2252702c28c625ba890338cf355746a09a90fd596d01b006f86c9df9070d5d"


BASE07_META = "12ace4dc2073ea2231890e0640665a64266fec0139574afa5dcb8cd85fa00a18"
ADAPTERS08 = {"xbox/boot/stage.py", "xbox/boot_build.py", "xbox/src/pad_icons.h",
              "xbox/boot/movie_input.hpp", "xbox/boot/pad_button.inc", "xbox/boot/panels.py",
              "xbox/boot/timing.py"}


def snapshot(folder):
    """Freeze the adapter sources which can change after this XBE ships."""
    records = folder / "records"
    for name, sha in json.loads((records / "boot.json").read_bytes())["sources"].items():
        if name.startswith("xbox/"):
            src = XBOX.parent / name
            check(digest(src) == sha, "Changed since launcher compile " + name)
            dst = records / "reviewed" / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            with dst.open("xb") as out:
                out.write(src.read_bytes())


def verify(folder):
    prior = json.loads((BASE / "build-details/boot.json").read_bytes())
    records = folder / "records"
    meta = json.loads((records / "boot.json").read_bytes())
    package = folder / "EQOA"
    check(prior["xbe"] == digest(BASE / "EQOA/default.xbe") == ORIGINAL_XBE, "Changed base launcher")
    check(meta["audio"] == prior["audio"] == "analog-stereo", "Changed audio output")
    check(meta["assets"] == prior["assets"] and len(prior["assets"]) == 9, "Changed media manifest")
    files = {p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()}
    check(files == set(meta["assets"]) | {"default.xbe"}, "Unexpected launcher files")
    for name, sha in meta["assets"].items():
        check(digest(package / name) == digest(BASE / "EQOA" / name) == sha, "Changed " + name)
    check(prior["sources"].keys() <= meta["sources"].keys(), "Missing source")
    changes = sorted(k for k, v in meta["sources"].items() if prior["sources"].get(k) != v)
    # boot_build records every helper under boot/, including client-only menu extraction.
    expected = ["xbox/boot/platform_text.py", "xbox/boot/stage.py"]
    if folder.name == "ui08launcher":
        base07 = LAB / "ui07launcher/records/boot.json"
        check(digest(base07) == BASE07_META, "Changed 07e launcher manifest")
        before = json.loads(base07.read_bytes())
        delta = {k for k, v in meta["sources"].items() if before["sources"].get(k) != v}
        check(before["sources"].keys() <= meta["sources"].keys() and delta == ADAPTERS08,
              "Review launcher changes " + repr(delta ^ ADAPTERS08))
        check(meta["xbe"] != before["xbe"], "Unchanged launcher")
    else:
        check([k for k in changes if k != "xbox/boot/menu_art.py"] == expected, "Review changes " + repr(changes))
        if folder.name == "ui07launcher":
            check(digest(records / "boot.json") == BASE07_META, "Changed launcher history")
    for name, sha in meta["sources"].items():
        if name.startswith("xbox/"):
            frozen = records / "reviewed" / name
            src = frozen if frozen.is_file() else XBOX.parent / name
            check(digest(src) == sha, "Stale launcher source " + name)
    xbe = package / "default.xbe"
    check(digest(xbe) == meta["xbe"] != ORIGINAL_XBE, "Invalid launcher identity")
    data = xbe.read_bytes()
    check(data.startswith(b"XBEH") and (records / "boot.map").stat().st_size, "Missing Xbox image or map")
    for label in (b"No Xbox controller detected.", b"press |x to continue.",
                  b"Checking the Xbox hard disk.", b"Saving game options. Do not reset or turn off your Xbox."):
        check(label in data, "Missing prompt " + repr(label))
    for obsolete in (b"DUALSHOCK", b"memory card (PS2)", b"MEMORY CARD slot", b"Network Configuration File"):
        check(obsolete not in data, "Obsolete prompt " + repr(obsolete))
    return dict(xbe=meta["xbe"], size=len(data), map_sha256=digest(records / "boot.map"),
                base=ORIGINAL_XBE, matched_media=sorted(meta["assets"]), changed_sources=changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", default="ui07launcher")
    parser.add_argument("--verify", action="store_true", help="Recheck an existing staging directory only")
    args = parser.parse_args()
    check(re.fullmatch(r"ui[0-9]+launcher[a-z0-9]*", args.name), "Expected a dedicated UI staging name")
    folder = LAB / args.name
    check(folder.resolve() == folder, "Indirect output path")
    receipt = folder / "records/launcher-check.json"
    if not args.verify:
        folder.mkdir()
        boot_build.DIST = folder
        boot_build.BUILD = folder / "records"
        boot_build.build(dual=False)
        snapshot(folder)
    result = verify(folder)
    if not args.verify:
        with receipt.open("x", encoding="ascii") as dst:
            json.dump(result, dst, indent=2)
    check(json.loads(receipt.read_bytes()) == result, "Launcher verification record changed")
    print(folder, result["size"], result["xbe"], len(result["matched_media"]), "matching media files")


if __name__ == "__main__":
    main()
