"""Preserve exact, reproducible replay and survey disc layouts. No deletion or overwrite."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import zlib

from verify_release import check, digest, xbox_image

ROOT = Path(__file__).resolve().parent
LAB = ROOT / "runs" / "boot-focus"
DATA = ROOT.parent / "dist" / "playtests" / "Build-05" / "EQOA" / "data"
SOURCE = LAB / "compact69" / "xbox" / "dist" / "EQOA" / "data"
LIMIT = 4 * 1024 * 1024
# Diagnostic images before compact69 took their inputs from the original
# Xbox work tree. Each member must still match the original image exactly.
OLD_SKY = frozenset(("baseline25", "share26b", "scenery27", "nearold34", "close35"))
OLD_TERRAIN = OLD_SKY.union(("shadow36", "shadow37", "far38"))
LEGACY = OLD_TERRAIN.union(("zones68", "guard67", "swap66", "props65", "cadence64",
                    "pose63", "layers62", "paths61", "worlds60", "pages59",
                    "spill58", "overlay57", "prompt56", "merged55", "state54",
                    "pace53", "stream52", "shade51", "worlds50", "zones49",
                    "base46", "fog45", "fog44", "zone42", "actors41", "opaque40",
                    "ranges39"))
UNPACKED = ROOT.parent / "dist" / "EQOA" / "data"


def read(path):
    return json.loads(path.read_bytes())


# Four private full handoff tests use retained public-build inputs with a
# separate diagnostic launcher. Check every member against the test receipt.
HANDOFF = {"entry05": ("02", "title"), "final19": ("03", "movie"),
           "handoff31": ("04", "movie"), "film05check": ("05", "movie")}


# These tests contain a client compiled only for the experiment. Archive
# the small missing binary beside its original launcher on first preserve.
PRIVATE_CLIENT = {"film09": "movie", "handoff08": "title", "modes11": "title",
                  "pair28": "movie", "slots15": "movie", "speed10": "title", "sweep14": "movie"}
HANDOFF.update({tag: ("03", mode) for tag, mode in PRIVATE_CLIENT.items()})


def keep_client(work, iso, extent, original):
    path = work / "saved-client.xbe"
    start, size = extent
    check(path.resolve() == path and not path.is_symlink() and 0 < size <= 16*1024*1024,
          "Invalid test client extent")
    if not path.exists():
        with iso.open("rb") as src:
            src.seek(start)
            raw = src.read(size)
        check(raw.startswith(b"XBEH") and len(raw) == size and
              hashlib.sha256(raw).hexdigest() == original, "Wrong private test client")
        with path.open("xb") as out:
            out.write(raw)
    check(path.is_file() and digest(path) == original, "Test client receipt")


def inputs(name):
    check(re.fullmatch("[a-z]+[0-9]+[a-z]*", name), "Expected an experiment tag")
    check(LAB.resolve() == LAB and not list(LAB.glob("*/active.pid")), "Stop boot tests first")
    work = LAB / name
    iso = LAB / (name + ".iso")
    rec = work / "disc-layout.json"
    for p in (work, iso, rec, work / "build.json", work / "default.xbe"):
        check(p.resolve() == p and not p.is_symlink(), "Indirect path " + str(p))
    meta = read(work / "build.json")
    if name in HANDOFF:
        check(meta["start"] == HANDOFF[name][1] and meta["handoff"] is True and
              len(meta["files"]) == (177 if name == "entry05" else 178), "Expected private handoff")
        folded = {k.lower(): v for k, v in meta["files"].items()}
        check(len(folded) == len(meta["files"]), "Ambiguous handoff member")
        meta["files"] = folded
        meta["disc"] = meta["iso"]
        meta["xbe"] = meta["files"]["default.xbe"]
    else:
        check(meta["start"] in ("survey", "replay"), "Expected an offline scene replay")
    if name in HANDOFF or name in LEGACY:
        check(meta.get("media") is None, "Unexpected media override")
    else:
        check(Path(meta["media"]["source"]).resolve() == SOURCE, "Expected retained compact media")
    check(digest(work / "default.xbe") == meta["xbe"], "Missing original diagnostic XBE")
    return work, iso, rec, meta


def file_for(work, key):
    if key == "default.xbe":
        return work / key
    if work.name in HANDOFF:
        check(re.fullmatch(r"(?:[A-Za-z0-9_-]+/){0,2}[A-Za-z0-9_-]+\.[A-Za-z0-9]+", key),
              "Unexpected handoff file " + key)
        if work.name in PRIVATE_CLIENT and key == "client.xbe":
            f = work / "saved-client.xbe"
        else:
            f = ROOT.parent / "dist/playtests" / ("Build-" + HANDOFF[work.name][0]) / "EQOA" / key
        check(f.is_file() and f.resolve() == f, "Missing handoff input " + key)
        return f
    check(re.fullmatch(r"data/[a-z0-9_\-]+\.[a-z0-9]+", key), "Unexpected media file " + key)
    # These replays predate the revised UI palette and terrain export.
    # Use the retained export that actually produced each member. Both
    # preservation and assembly require the original member SHA-256.
    early = ("zone42", "actors41", "opaque40", "ranges39")
    if ((work.name in OLD_TERRAIN and key in ("data/w0.geo", "data/w0.idx", "data/ui.pix"))
            or (work.name in OLD_SKY and key in ("data/sky.tex", "data/sky.idx"))):
        f = ROOT.parent / "dist/playtests/Build-04/EQOA" / key
    elif work.name in early and key == "data/ui.pix":
        f = ROOT.parent / "dist/playtests/Build-04/EQOA/data/ui.pix"
    elif work.name in early[1:] and key in ("data/w0.geo", "data/w0.idx"):
        f = LAB / "world05" / key[5:]
    else:
        f = (UNPACKED if work.name in LEGACY else DATA) / key[5:]
    check(f.is_file() and f.resolve() == f, "Missing release input " + key)
    return f


def encode(f, size):
    check(0 <= size <= LIMIT, "Unexpected gap or overlapping members")
    gap = f.read(size)
    check(len(gap) == size, "Short read")
    return base64.b64encode(zlib.compress(gap, 9)).decode("ascii")


def preserve(work, iso, meta):
    check(iso.is_file() and iso.stat().st_nlink == 1 and digest(iso) == meta["disc"], "Disc receipt")
    spans = {}
    hashes = xbox_image(iso, extents=spans)
    check(hashes["default.xbe"] == meta["xbe"] and len(hashes) > 10, "Wrong disc")
    if work.name in HANDOFF:
        check(hashes == meta["files"], "Wrong handoff members")
        if work.name in PRIVATE_CLIENT:
            keep_client(work, iso, spans["client.xbe"], hashes["client.xbe"])
    expected = {} if work.name in LEGACY or work.name in HANDOFF else meta["media"]["files"]
    pos, members = 0, []
    with iso.open("rb") as f:
        for key, (start, size) in sorted(spans.items(), key=lambda v: v[1]):
            source = file_for(work, key)
            if key != "default.xbe":
                # Some files, including audio, were supplied by the base package.
                original = hashes[key] if work.name in HANDOFF else expected.get(key[5:]) or digest(source)
                check(hashes[key] == original, "Unexpected disc data " + key)
            f.seek(pos)
            members.append(dict(key=key, sha256=hashes[key], bytes=size, gap=encode(f, start-pos)))
            pos = start + size
        f.seek(pos)
        tail = encode(f, iso.stat().st_size - pos)
    return dict(version=1, disc=iso.name, bytes=iso.stat().st_size, sha256=meta["disc"],
                members=members, tail=tail)


def assemble(work, iso, meta, record, out=None):
    check(record["version"] == 1 and record["disc"] == iso.name and
          record["sha256"] == meta["disc"], "Unexpected recipe")
    total = 0
    sha = hashlib.sha256()

    def put(block):
        nonlocal total
        total += len(block)
        sha.update(block)
        if out:
            out.write(block)

    def padding(s):
        obj = zlib.decompressobj()
        gap = obj.decompress(base64.b64decode(s, validate=True), LIMIT + 1)
        check(obj.eof and not obj.unused_data and len(gap) <= LIMIT, "Bad padding")
        put(gap)

    if work.name in HANDOFF:
        check({item["key"]: item["sha256"] for item in record["members"]} == meta["files"] and
              len(record["members"]) == len(meta["files"]), "Changed file list")
    for item in record["members"]:
        padding(item["gap"])
        path = file_for(work, item["key"])
        check(path.stat().st_size == item["bytes"], "Wrong length " + path.name)
        member = hashlib.sha256()
        with path.open("rb") as f:
            while data := f.read(1024 * 1024):
                member.update(data)
                put(data)
        check(member.hexdigest() == item["sha256"], "Changed member " + path.name)
    padding(record["tail"])
    check(total == record["bytes"] and sha.hexdigest() == meta["disc"], "Reconstruction differs")


def run(cmd, name):
    work, iso, rec, meta = inputs(name)
    if cmd == "preserve" and not rec.exists():
        record = preserve(work, iso, meta)
        assemble(work, iso, meta, record)
        with rec.open("x", encoding="ascii") as f:
            json.dump(record, f, indent=2)
            f.write("\n")
    else:
        record = read(rec)
        assemble(work, iso, meta, record)
        if cmd == "restore":
            with iso.open("xb") as out:
                assemble(work, iso, meta, record, out)
        if iso.exists():
            check(digest(iso) == meta["disc"], "Existing disc differs")
    print(iso.name, record["bytes"], len(record["members"]), record["sha256"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["preserve", "verify", "restore"])
    p.add_argument("names", nargs="+")
    args = p.parse_args()
    for name in args.names:
        run(args.command, name)
