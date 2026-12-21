"""Index the disc's ESF/CSF archives or extract a verified object by logical offset."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
from tempfile import TemporaryDirectory
import wave

from asset_formats import (PREDICTORS, ee_pcm, objects, open_archive, require, resource_entries,
                           resource_hash, spell_events, stream_info, surface_mips, surface_png,
                           tracker, wave_info)

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "analysis"
EXTRACTED = ROOT / "extracted"
ASSETS = ROOT / "assets"
DB = ASSETS / "frontiers.sqlite"

# Observed branches in VIESFParse::ParseObject and ParseSubSprite.
PARSERS = {
    0x1000: "SurfaceObj", 0x1001: "SurfaceArrayObj", 0x1110: "MaterialPalObj",
    0x2000: "SimpleSpriteObj", 0x2200: "HSpriteObj", 0x2600: "HSpriteAnimObj",
    0x2700: "CSpriteObj", 0x2a00: "LODSpriteObj", 0x2b00: "PointLightObj",
    0x2c00: "GroupSpriteObj", 0x2d00: "PointSpriteObj", 0x2e00: "StreamAudioSpriteObj",
    0x2f00: "FloraSpriteObj", 0x6000: "ActorObj", 0x7000: "FontObj", 0x8000: "WorldObj",
    0x2310: "SimpleSubSpriteObj", 0x2320: "SkinSubSpriteObj", 0x2a40: "SkinLODSpriteObj",
    0xa000: "ResourceDirObj", 0xb000: "AdpcmObj",
    0xb030: "XmObj", 0xb100: "SoundSpriteObj", 0xc000: "ParticleDefinitionObj",
    0xc100: "ParticleSpriteObj", 0xc200: "SpellEffectObj", 0xc300: "EffectVolumeSpriteObj",
}

# Each of these checks a numeric object type inside a more specific read path.
CHECKS = {
    0x1100: "Material", 0x1101: "MaterialPalObj", 0x1111: "MaterialPalObj",
    0x1200: "PrimBuffer", 0x1210: "SkinPrimBuffer", 0x1220: "ColorBuffer",
    0x1230: "FloraPrimBuffer", 0x2220: "HSpriteSpriteArray", 0x2400: "HSpriteHierarchy",
    0x2450: "HSpriteTriggers", 0x2500: "HSpriteAttachments", 0x2610: "HSpriteAnimArray",
    0x2800: "CSpriteSpriteArray", 0x2900: "CSpriteSkinList", 0x2910: "CSpritePlayList",
    0x2915: "CSpriteNodeIDList", 0x2920: "CSpriteASlotList", 0x2930: "CSpriteTSlotList",
    0x2940: "CSpriteContSound", 0x2950: "CSpritePartDefinitions", 0x2960: "CSpritePartEmitters",
    0x2a10: "LODSpriteObj", 0x2a20: "LODSpriteSpriteArray", 0x2a30: "LODSpriteLevels",
    0x2a50: "SkinLODSpriteObj", 0x2a60: "SkinLODSpriteSpriteArray", 0x2a70: "SkinLODSpriteLevels",
    0x2c10: "GroupSpriteObj", 0x2c20: "GroupSpriteSpriteArray", 0x2c30: "GroupSpriteMembers",
    0x3000: "WorldZones", 0x3100: "ZoneResources", 0x3200: "ZoneBase",
    0x3220: "ZoneTree", 0x3230: "ZoneRooms", 0x3240: "ZoneRoom", 0x3250: "ZonePreTranslations",
    0x3270: "ZoneRoomActors", 0x3280: "ZoneRoomActorsObj", 0x32a0: "ZoneRoomStaticLightingsObj",
    0x32b0: "ZoneStaticLightings", 0x32c0: "ZoneStaticTable", 0x32d0: "ZoneFlora",
    0x32e0: "ZoneFloraSpriteArray", 0x32f0: "ZoneFloraSets", 0x32f4: "ZoneFloraSets",
    0x32f8: "ZoneFloraSets", 0x4200: "CollBuffer", 0x5000: "RefMap",
    0x6010: "StaticLighting", 0x6020: "StaticLightingObj", 0x6030: "ZoneRoomStaticLightingsObj",
    0x6040: "ZoneRoomActorsObj", 0x8100: "WorldObj", 0x8200: "WorldBase",
    0x8210: "WorldZoneProxies", 0x8220: "WorldBaseHeader", 0x8230: "WorldTree",
    0x8240: "WorldRegions", 0x9000: "ResourceTable", 0xa010: "ResourceDirObj",
    0xb010: "AdpcmObj", 0xb020: "AdpcmObj", 0xb040: "XmObj", 0xb060: "XmObj",
    0xb070: "SoundArray", 0xc320: "EffectVolumeSpriteObj", 0xc330: "EffectVolumeSpriteObj",
}

# Inferred from nesting. Do not pretend that a parser explicitly tests these IDs.
CHILDREN = {
    0x2001: 0x2000, 0x2210: 0x2200, 0x2311: 0x2310, 0x2321: 0x2320, 0x2710: 0x2700,
    0x2f01: 0x2f00, 0x7010: 0x7000, 0x7020: 0x7000, 0x7030: 0x7000, 0xb101: 0xb100,
    0xc010: 0xc000, 0xc020: 0xc000, 0xc101: 0xc100, 0xc210: 0xc200, 0xc220: 0xc200, 0xc310: 0xc300,
}

SCHEMA = """
CREATE TABLE archive(id INTEGER PRIMARY KEY, path TEXT UNIQUE, stored_size, stored_sha256,
                     logical_size, logical_sha256, iso_offset);
CREATE TABLE csf_block(id, compressed_offset, compressed_bytes, logical_offset, logical_bytes);
CREATE TABLE object(id INTEGER, pos INTEGER, parent, kind INTEGER, version, children,
                    payload, end_pos, PRIMARY KEY(id, pos)) WITHOUT ROWID;
CREATE TABLE parser(kind INTEGER, parent_kind, basis, name, analysis_va, support_offset, sn_symbol);
CREATE VIEW object_parser AS
    SELECT o.*, p.name, p.basis, p.analysis_va, p.support_offset
    FROM object o LEFT JOIN object parent ON o.id=parent.id AND o.parent=parent.pos
    LEFT JOIN parser p ON o.kind=p.kind AND (p.parent_kind IS NULL OR p.parent_kind=parent.kind);
CREATE TABLE resource(id, table_pos, ordinal, resource_id, pos, size);
CREATE TABLE stream(id, pos, resource_id, relative_path, loop, priority,
                    min_x, min_y, min_z, max_x, max_y, max_z, disc_path);
CREATE TABLE audio(id, pos, resource_id, hz, blocks, trim, gain, pan, bank_pos, bank_sha256);
CREATE TABLE mip(id, pos, resource_id, format, level, width, height, stride, texel_pos);
CREATE TABLE xm(id, pos, resource_id, gain, pan, sequence_pos, bank_pos, orders, restart,
                channels, patterns, instruments, flags, speed, bpm);
CREATE TABLE xm_cell(id, pos, pattern, row_number, channel, event_pos,
                     note, instrument, volume, effect, parameter);
CREATE TABLE xm_sample(id, pos, instrument, sample_number, blocks, loop_start, loop_end,
                       flags, volume, pan, fine_tune, relative_note, sample_pos);
CREATE TABLE spell_event(id, pos, spell_id, list_index, ordinal, event_pos, opcode,
                         arg1, arg2_u32, arg3, arg4, f5, f6, f7, f8, f9, f10);
CREATE TABLE header_key(id, pos, header_pos, kind, resource_id);
CREATE TABLE ui_name(source, line, name, resource_id, expected_kind);
CREATE TABLE literal(module, rel_pos, text, disc_path);
CREATE TABLE relocation(module, literal_pos, site_rel_pos, site_analysis_va, type, original_word);
CREATE VIEW spell_link AS
    SELECT e.id, e.spell_id, e.list_index, e.ordinal, e.opcode, e.arg2_u32, k.pos AS target_pos,
           k.kind AS target_kind FROM spell_event e LEFT JOIN header_key k
      ON e.id=k.id AND k.resource_id=e.arg2_u32 AND k.kind=CASE e.opcode
        WHEN 3 THEN 0xc010 WHEN 8 THEN 0xc010 WHEN 9 THEN 0x2210 WHEN 11 THEN 0xb101 END
    WHERE e.opcode IN (3,8,9,11);
CREATE VIEW ui_match AS
    SELECT u.*, a.path, k.pos FROM ui_name u LEFT JOIN header_key k
      ON u.expected_kind=k.kind AND u.resource_id=k.resource_id
      LEFT JOIN archive a ON a.id=k.id;
"""


def manifest():
    return {row["path"]: row for row in json.loads(
        (ROOT / "analysis/disc.json").read_text("utf8"))["files"]}


def index_archive(db, ident, entry, files):
    path = entry["path"]
    with open_archive(EXTRACTED, entry) as (buf, spans):
        logical_sha = hashlib.sha256(buf).hexdigest() if spans else entry["sha256"]
        db.execute("INSERT INTO archive VALUES (?,?,?,?,?,?,?)",
                   (ident, path, entry["size"], entry["sha256"], len(buf), logical_sha,
                    entry["offset"]))
        db.executemany("INSERT INTO csf_block VALUES (?,?,?,?,?)", ((ident, *s) for s in spans))
        batch = []
        for o in objects(buf):
            batch.append((ident, *o))
            if len(batch) == 8192:
                db.executemany("INSERT INTO object VALUES (?,?,?,?,?,?,?,?)", batch)
                batch.clear()
            prefix = (ident, o.offset)
            if o.kind == 0x9000:
                db.executemany("INSERT INTO resource VALUES (?,?,?,?,?,?)",
                               ((*prefix, *t) for t in resource_entries(buf, o)))
            elif o.kind == 0x2e00:
                info = stream_info(buf, o)
                bgm = "MUSIC/" + info[1].replace("\\", "/").upper()
                db.execute("INSERT INTO stream VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (*prefix, *info, bgm if bgm in files else None))
            elif o.kind == 0xb000:
                db.execute("INSERT INTO audio VALUES (?,?,?,?,?,?,?,?,?,?)",
                           (*prefix, *wave_info(buf, o)))
            elif o.kind == 0xb030:
                header, cells, samples = tracker(buf, o)
                db.execute("INSERT INTO xm VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (*prefix, *header))
                db.executemany("INSERT INTO xm_cell VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                               ((*prefix, *cell) for cell in cells))
                db.executemany("INSERT INTO xm_sample VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               ((*prefix, *sample) for sample in samples))
            elif o.kind == 0xc200:
                db.executemany("INSERT INTO spell_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               ((*prefix, *ev) for ev in spell_events(buf, o)))
            elif o.kind in (0xb010, 0xb040, 0xb101, 0xc010, 0xc210, 0x2210, 0x1000):
                require(o.payload+4 <= o.end, "short resource ID")
                key, = struct.unpack_from("<I", buf, o.payload)
                target = o.offset if o.kind == 0x1000 else o.parent
                db.execute("INSERT INTO header_key VALUES (?,?,?,?,?)",
                           (ident, target, o.offset, o.kind, key))
                if o.kind == 0x1000:
                    db.executemany("INSERT INTO mip VALUES (?,?,?,?,?,?,?,?,?)",
                                   ((*prefix, *m) for m in surface_mips(buf, o)))
        db.executemany("INSERT INTO object VALUES (?,?,?,?,?,?,?,?)", batch)
        print(f"{path}  {len(buf):,} logical bytes")


def parser_links(db, support):
    symbols = json.loads((ANALYSIS / "linked.symbols.json").read_text("utf8"))
    exports = {s["original_name"]: s["address"] for s in symbols if s["module"]=="SUPPORT"}
    links = [(k, None, "dispatch", v) for k, v in PARSERS.items()]
    links.extend((k, None, "type check", v) for k, v in CHECKS.items())
    links.extend((k, p, "inferred parent", PARSERS[p]) for k, p in CHILDREN.items())
    # Same numeric type used at two different levels of a world zone.
    links.extend([(0x3290, 0x3000, "type check", "ZoneActors"),
                  (0x3290, 0x32b0, "type check", "ZoneRoomStaticLightings")])
    for kind, parent, basis, suffix in links:
        name = "VIESFParse::Parse" + suffix
        symbol = "Parse"+suffix+"__10VIESFParse"
        if symbol not in exports:
            symbol, = (n for n in exports if n.startswith(symbol))
        va = exports[symbol]
        off = va - 0x800000
        if basis == "type check":
            end = min(x for x in exports.values() if x > va) - 0x800000
            words = struct.iter_unpack("<I", support[off:end])
            require(any(w & 0xffff == kind for w, in words), f"missing type immediate {name}")
        db.execute("INSERT INTO parser VALUES (?,?,?,?,?,?,?)",
                   (kind, parent, basis, name, va, off, symbol))


def code_links(db, files):
    """Keep synthetic addresses and original offsets distinct. No string implies execution."""
    modules, found = {}, set()
    report = json.loads((ANALYSIS / "linked.json").read_text("utf8"))
    for module in ("SUPPORT", "CLIENT", "SETUP", "STATION"):
        data = (ANALYSIS / f"modules/{module}.REL").read_bytes()
        modules[module] = data
        info = next(t for t in report["modules"] if t["name"] == module)
        require(hashlib.sha256(data).hexdigest() == info["input_sha256"], "changed REL")
        for match in re.finditer(rb"[ -~]+\.(?:csf|esf|bgm)(?=\0)", data, flags=re.I):
            text = match.group().decode("ascii")
            path = text.replace("\\", "/").upper()
            db.execute("INSERT INTO literal VALUES (?,?,?,?)",
                       (module, match.start(), text, path if path in files else None))
            found.add((module, match.start()))
    for patch in json.loads((ANALYSIS / "linked.patches.json").read_text("utf8")):
        mod, target = patch["module"], patch["addend"]
        if patch["symbol"] or (mod, target) not in found:
            continue
        site = patch["source_offset"]
        word, = struct.unpack_from("<I", modules[mod], site)
        require(word == patch["old_word"], "changed relocation site")
        db.execute("INSERT INTO relocation VALUES (?,?,?,?,?,?)",
                   (mod, target, site, patch["address"], patch["type"], word))

    support = modules["SUPPORT"]
    parser_links(db, support)
    require(tuple(struct.iter_unpack("<dd", support[0x1070d8:0x107128])) == PREDICTORS,
            "EE coefficient table mismatch")
    icon = support[0x109460:].split(b"\0", 1)[0].decode("ascii")
    for path, fmt, kind in (("DATA/UISOUND.TXT", "%s", 0xb010), ("DATA/TEXTURES.TXT", icon, 0x1000)):
        data = (EXTRACTED / path).read_bytes()
        require(hashlib.sha256(data).hexdigest() == files[path]["sha256"], "changed UI table")
        for line, row in enumerate(data.decode("utf16").splitlines(), 1):
            if row:
                name = row.split("\t")[-1]
                db.execute("INSERT INTO ui_name VALUES (?,?,?,?,?)",
                           (path, line, name, resource_hash(fmt % name), kind))
    return {mod: hashlib.sha256(data).hexdigest() for mod, data in modules.items()}


def summarize(db):
    def scalar(query):
        return db.execute(query).fetchone()[0]

    bad = scalar("""SELECT COUNT(*) FROM resource r LEFT JOIN object o
                    ON o.id=r.id AND o.pos=r.pos
                    WHERE o.pos IS NULL OR o.end_pos!=r.pos+r.size""")
    require(not bad, "resource target was not an object")
    require(scalar("PRAGMA integrity_check") == "ok", "SQLite integrity check")
    stats = {name: scalar(f"SELECT COUNT(*) FROM {name}") for name in (
        "archive", "csf_block", "object", "parser", "resource", "audio", "stream", "spell_event",
        "spell_link", "literal", "relocation", "mip", "xm", "xm_cell", "xm_sample")}
    stats.update(
        kinds=scalar("SELECT COUNT(DISTINCT kind) FROM object"),
        parser_kinds=dict(db.execute("SELECT basis,COUNT(DISTINCT kind) FROM parser GROUP BY basis")),
        logical_files=scalar("SELECT COUNT(DISTINCT logical_sha256) FROM archive"),
        surfaces=scalar("SELECT COUNT(*) FROM mip WHERE level=0"),
        audio_banks=scalar("SELECT COUNT(DISTINCT bank_sha256) FROM audio"),
        spell_ids=scalar("SELECT COUNT(DISTINCT spell_id) FROM spell_event"),
        spell_targets=scalar("SELECT COUNT(*) FROM spell_link WHERE target_pos IS NOT NULL"),
        music_paths=scalar("SELECT COUNT(DISTINCT disc_path) FROM stream"),
        music_unmatched=scalar("SELECT COUNT(*) FROM stream WHERE disc_path IS NULL"),
        ui_matches=dict(db.execute("SELECT source,COUNT(DISTINCT line) FROM ui_match "
                                   "WHERE path IS NOT NULL GROUP BY source")),
        archive_literals=scalar("SELECT COUNT(DISTINCT path) FROM archive JOIN literal ON path=disc_path"))
    return stats


def build():
    files = manifest()
    ASSETS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ASSETS) as temp:
        new_db = Path(temp) / DB.name
        with closing(sqlite3.connect(new_db)) as db:
            db.executescript(SCHEMA)
            archives = sorted(k for k in files if k.endswith((".ESF", ".CSF")))
            for ident, name in enumerate(archives, 1):
                index_archive(db, ident, files[name], files)
            hashes = code_links(db, files)
            db.executescript("""
                CREATE INDEX by_kind ON object(kind,id);
                CREATE INDEX parser_kind ON parser(kind);
                CREATE INDEX by_resource ON resource(resource_id);
                CREATE INDEX by_key ON header_key(kind,resource_id,id);
                CREATE INDEX by_spell ON spell_event(spell_id);
            """)
            stats = summarize(db)
            reports = []
            for ident, path, stored, _, logical, sha, _ in db.execute("SELECT * FROM archive ORDER BY id"):
                kinds = {f"{k:04x}": n for k, n in db.execute(
                    "SELECT kind, COUNT(*) FROM object WHERE id=? GROUP BY kind ORDER BY kind", (ident,))}
                reports.append(dict(path=path, stored=stored, logical=logical, logical_sha256=sha,
                                    objects=sum(kinds.values()), kind_counts=kinds))
        new_db.replace(DB)
    result = dict(totals=stats, module_sha256=hashes, archives=reports)
    (ASSETS/"summary.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf8")
    print(json.dumps(stats, indent=2))


def extract(path, offset, dest, mode, level=0):
    entry = manifest()[path]
    require(path.endswith((".ESF", ".CSF")), "expected archive")
    require(mode in ("wav", "png", "payload", "object") and (mode == "png" or level == 0),
            "mip level only applies to PNG")
    with open_archive(EXTRACTED, entry) as (buf, _):
        selected = None
        for obj in objects(buf):
            if obj.offset == offset:
                selected = obj
        require(selected is not None, "offset is not an object header")
        if mode == "png":
            image = surface_png(buf, selected, level)
            with dest.open("xb") as f:
                f.write(image)
        elif mode == "wav":
            _, hz, _, trim, _, _, start, _ = wave_info(buf, selected)
            pcm = ee_pcm(buf[start+16:selected.end-16*trim])
            with dest.open("xb") as f, wave.open(f, "wb") as out:
                out.setparams((1, 2, hz, 0, "NONE", "not compressed"))
                out.writeframes(pcm)
        else:
            begin = selected.payload if mode == "payload" else selected.offset
            with dest.open("xb") as f:
                for i in range(begin, selected.end, 1 << 20):
                    f.write(buf[i:min(i+(1 << 20), selected.end)])
    with dest.open("rb") as f:
        print(dest, dest.stat().st_size, hashlib.file_digest(f, "sha256").hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    actions.add_parser("index", help="regenerate assets/frontiers.sqlite and summary.json")
    export = actions.add_parser("extract", help="extract one object into a new file")
    export.add_argument("archive", help="disc-relative archive path, e.g. DATA2/UI.CSF")
    export.add_argument("offset", type=lambda x: int(x, 0), help="logical header offset")
    export.add_argument("output", type=Path)
    export.add_argument("--mode", choices=["object", "payload", "wav", "png"], default="object")
    export.add_argument("--level", type=int, default=0, help="PNG mip level, zero is largest")
    args = cli.parse_args()
    if args.action == "index":
        build()
    else:
        extract(args.archive, args.offset, args.output, args.mode, args.level)
