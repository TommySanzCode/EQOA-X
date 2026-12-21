"""Audit the missing plaque key and malformed Station page against disc inputs."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sqlite3
import struct
import xml.parsers.expat as expat

if __package__:
    from .asset_formats import resource_hash
    from .platform_evidence import PlatformEvidence, DISC, OUT, check, hx, word
else:
    from asset_formats import resource_hash
    from platform_evidence import PlatformEvidence, DISC, OUT, check, hx, word
from containers import unpack_pak

STATION, TABLE = 0xc00000, 0x909df8
TEXTURE_SHA = "9929f66087f46a3474ab7fd84a5cb10e968c5a5c28b28610c8e96e1375e3ec63"


class UIEvidence(PlatformEvidence):
    def read(self, pc):
        if STATION <= pc < STATION + len(self.loads[STATION]):
            return word(self.loads[STATION], pc-STATION)
        return super().read(pc)

    def sites(self, source, dest):
        calls = [hx(a) for a in self.body(source) if self.read(a) == (0x0c000000 | (dest >> 2))]
        check(bool(calls), f"missing call from {source:08x} to {dest:08x}")
        return calls


def malformed(raw):
    parser = expat.ParserCreate()
    stack = []
    parser.StartElementHandler = lambda tag, attrs: stack.append([tag, parser.CurrentLineNumber])
    parser.EndElementHandler = lambda tag: stack.pop()
    try:
        parser.Parse(raw, True)
    except expat.ExpatError as ex:
        return {"error": str(ex), "line": ex.lineno, "column": ex.offset, "open_elements": stack}
    return None


def station(e):
    files = {item["name"]: item for item in json.loads((OUT/"station.json").read_bytes())["files"]}
    pages, errors, mentions = [], {}, []
    raw_station = (OUT/"modules/STATION.REL").read_bytes().lower()
    for name, offset, raw in unpack_pak((DISC/"STATION.PAK").read_bytes()):
        if not name.lower().endswith(".xml"):
            continue
        meta = files[name]
        check(offset == meta["offset"] and hashlib.sha256(raw).hexdigest() == meta["sha256"],
              "Station archive mismatch")
        check(raw == (OUT.parent/"assets/station"/name).read_bytes(), name)
        pages.append(name)
        if (failure := malformed(raw)):
            errors[name] = failure
        if b"loginplaquetile" in raw.lower().replace(b"\0", b""):
            mentions.append(name)
    check(list(errors) == ["data/ui/ChangeCC.xml"], "unexpected malformed pages")
    variants = {}
    for name in ("ChangeCC.xml", "ChangeCC2.xml"):
        key = "data/ui/" + name
        variants[key] = {"sha256": files[key]["sha256"], "offset": files[key]["offset"],
                         "station_literals": files[key]["station_literals"],
                         "ascii_filename_occurrences": raw_station.count(name.lower().encode())}
    check(e.literal(0xca08f0) == "data/ui/ChangeCC2.xml", "page path")
    check(e.read(0xc18024) == 0x3c0500ca and e.read(0xc18030) == 0x24a508f0 and
          hx(0xc1802c) in e.sites(0xc16598, 0xc14a50), "ChangeCC2 load site")
    check(hx(0xc14ac0) in e.sites(0xc14a50, 0xc0fc28), "Station page loader")
    chain = [0xc0fc28, 0xc3e698, 0xc64e38, 0xc64d98, 0xc61328, 0xc5f780, 0xc5e940, 0xc52530]
    return {"pages": len(pages), "parse_failures": errors, "variants": variants,
            "plaque_mentions": mentions, "end_tag_call_chain": [
                {"caller": hx(f), "sites": e.sites(f, g), "target": hx(g)}
                for f, g in zip(chain, chain[1:])],
            "mismatch_message": e.literal(0xcb6218)}


def textures(e, db):
    raw = (DISC/"DATA/TEXTURES.TXT").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == TEXTURE_SHA, "different texture table")
    lines = raw.decode("utf16").splitlines()
    fmt = e.literal(0x909460)
    name = e.literal(0xc9f098)
    check(name == lines[30].split("\t")[0] == lines[30].split("\t")[-1], "texture line")
    check(e.read(0xc0ddfc) == 0x0c04cb94 and e.read(0xc0de10) == 0x240200a7, "image ID")
    descriptors = [struct.unpack_from("<9I", e.loads[0x800000], TABLE-0x800000+36*i)
                   for i in range(252)]
    users = [i for i, row in enumerate(descriptors) if row[1] == 31]
    check(users == [0xa7], "unexpected texture users")
    key = resource_hash(fmt % name)
    keys = {r[0] for r in db.execute("SELECT DISTINCT resource_id FROM header_key WHERE kind=4096")}
    hits = []
    for chars in itertools.product(*[(c.lower(), c.upper()) for c in name]):
        variant = "".join(chars)
        if resource_hash(fmt % variant) in keys:
            hits.append(variant)
    return {"texture_list_sha256": TEXTURE_SHA, "name": name, "name_va": hx(0xc9f098),
            "descriptor_va": hx(TABLE+36*users[0]), "descriptor_words": list(descriptors[users[0]]),
            "texture_rows": sum(bool(row) for row in lines), "line": 31, "template": fmt,
            "resource_key": hx(key), "indexed_archives": db.execute("SELECT COUNT(*) FROM archive").fetchone()[0],
            "distinct_surface_keys": len(keys), "case_variants_checked": 1 << len(name),
            "case_variant_matches": hits,
            "exact_directory_hits": db.execute("SELECT COUNT(*) FROM resource WHERE resource_id=?", (key,)).fetchone()[0],
            "exact_header_hits": db.execute("SELECT COUNT(*) FROM header_key WHERE resource_id=?", (key,)).fetchone()[0],
            "blit_calls": {e.name(k): e.sites(0x8c1410, k) for k in e.callees(0x8c1410)}}


def report(e):
    db = sqlite3.connect((OUT.parent/"assets/frontiers.sqlite").as_uri()+"?mode=ro", uri=True)
    try:
        return {"link_sha256": e.hashes["Frontiers.elf"], "texture": textures(e, db),
                "station": station(e)}
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = report(UIEvidence())
    if args.write:
        path = OUT/"ui_gap.json"
        raw = (json.dumps(data, indent=2) + "\n").encode()
        if path.exists():
            check(path.read_bytes() == raw, "preserving different report")
        else:
            with path.open("xb") as out:
                out.write(raw)
    print(data["texture"]["resource_key"], data["texture"]["case_variant_matches"])
    print(data["station"]["parse_failures"])


if __name__ == "__main__":
    main()
