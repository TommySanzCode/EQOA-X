"""Run from the root after generating the asset index. No packages required."""
from contextlib import closing, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
import wave
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import asset_formats as fmt
import asset_index as index


def esf(children):
    return struct.pack("<4sIIIQQ", b"FJBO", 1, 0xab4f, 0, 32, 2**64-1) + children


def node(kind, payload, children=0):
    return struct.pack("<HHII", kind, 0, len(payload), children) + payload


def png_rgba(data):
    """Read back the simple no-filter PNG, checking each chunk independently."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("PNG signature")
    pos = 8
    chunks = {}
    while pos < len(data):
        n, tag = struct.unpack_from(">I4s", data, pos)
        content = data[pos+8:pos+8+n]
        if zlib.crc32(tag+content) != struct.unpack_from(">I", data, pos+8+n)[0]:
            raise ValueError("PNG checksum")
        chunks[tag] = content
        pos += n+12
    if list(chunks) != [b"IHDR", b"IDAT", b"IEND"]:
        raise ValueError("PNG chunk order")
    w, h = struct.unpack_from(">II", chunks[b"IHDR"])
    pixels = zlib.decompress(chunks[b"IDAT"])
    stride = w*4 + 1
    if len(pixels) != h*stride or any(pixels[::stride]):
        raise ValueError("row length/filter")
    return b"".join(pixels[p+1:p+stride] for p in range(0, len(pixels), stride))


class Structures(unittest.TestCase):
    def test_extent_and_parent(self):
        data = esf(node(2, node(3, b"abc")+b"tail", 1))
        child, parent = fmt.objects(data)
        self.assertEqual((child.parent, child.offset, parent.payload), (32, 44, 59))
        self.assertEqual(data[parent.payload:parent.end], b"tail")
        for bad in (data[:28], data[:-1], data+b"x", esf(node(2, b"a", 1)),
                    esf(node(2, node(3, b"abc")[:-1], 1))):
            with self.assertRaises(ValueError):
                list(fmt.objects(bad))

    def test_csf_boundaries(self):
        plain = esf(node(1, b"a"))
        stream = zlib.compress(plain)

        def pack(block, size):
            return struct.pack("<4sIQQQIIII", b"CESF", 1, len(block), size, 40, 0, 0,
                               len(block), size) + block
        self.assertEqual(fmt.expand_csf(pack(stream, len(plain)))[0], plain)
        for block, size in ((stream, len(plain)-1), (stream, len(plain)+1),
                            (stream+b"x", len(plain)), (stream[:-1], len(plain)),
                            (stream, 5 << 20)):
            with self.assertRaises(ValueError):
                fmt.expand_csf(pack(block, size))

    def test_resource_key_check(self):
        data = esf(node(2, node(0x1000, struct.pack("<I", 123)) +
                        node(0x9000, struct.pack("<IQII", 1, 44, 16, 123)), 2))
        _, table, _ = fmt.objects(data)
        self.assertEqual(list(fmt.resource_entries(data, table)), [(0, 123, 44, 16)])
        bad = bytearray(data)
        bad[56] ^= 1
        with self.assertRaises(ValueError):
            list(fmt.resource_entries(bad, table))

    def test_low_nibble_and_fallback_rounding(self):
        pcm = fmt.ee_pcm(bytes([0x0c, 0, 0xd2])+bytes(13))
        self.assertEqual(struct.unpack_from("<hh", pcm), (2, -2))
        for bad in (b"", bytes(15), bytes([0x50])+bytes(15)):
            with self.assertRaises(ValueError):
                fmt.ee_pcm(bad)

    def test_odd_4bit_width(self):
        payload = struct.pack("<6I", 77, 3, 1, 0, 1, 16) + bytes(range(64))
        data = esf(node(0x1000, payload + struct.pack("<IBB", 2, 0x31, 0xf7)))
        obj, = fmt.objects(data)
        self.assertEqual(png_rgba(fmt.surface_png(data, obj, 0)),
                         bytes([4,5,6,7,12,13,14,15,28,29,30,31]))
        with self.assertRaises(ValueError):
            fmt.surface_png(data, obj, 1)


class DiscEvidence(unittest.TestCase):
    def test_index_consistency(self):
        with closing(sqlite3.connect(index.DB.as_uri()+"?mode=ro", uri=True)) as db:
            summary = json.loads((index.ASSETS/"summary.json").read_text("utf8"))
            self.assertEqual(index.summarize(db), summary["totals"])
            self.assertEqual(db.execute("SELECT COUNT(*), COUNT(DISTINCT logical_sha256) "
                                        "FROM archive").fetchone(), (30, 28))
            # Every logical byte must be accounted for once by a header or a payload.
            accounting = db.execute("""SELECT id FROM object JOIN archive USING(id) GROUP BY id
                HAVING SUM(12+end_pos-payload)+32 != logical_size""")
            self.assertEqual(list(accounting), [])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM object").fetchone(), (1375510,))
            self.assertEqual(db.execute("SELECT COUNT(*), COUNT(name) FROM object_parser").fetchone(),
                             (1375510, 1375510))
            self.assertEqual(list(db.execute(
                "SELECT name,COUNT(*) FROM object_parser WHERE kind=0x3290 GROUP BY name ORDER BY name")),
                [("VIESFParse::ParseZoneActors", 252),
                 ("VIESFParse::ParseZoneRoomStaticLightings", 5100)])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM resource").fetchone(), (92214,))
            self.assertEqual(list(db.execute("""SELECT opcode,arg2_u32,COUNT(*) FROM spell_link
                WHERE target_pos IS NULL GROUP BY opcode,arg2_u32""")), [(8, 0xffffffff, 6)])
            self.assertEqual(db.execute("""SELECT COUNT(*) FROM spell_link s JOIN object o
                ON o.parent=s.target_pos AND o.id=s.id AND o.kind=0xb000
                WHERE s.opcode=11""").fetchone(), (527,))
            self.assertEqual(db.execute("""SELECT COUNT(*) FROM stream s JOIN resource r
                USING(id,pos,resource_id) WHERE s.disc_path IS NOT NULL""").fetchone(), (260,))
            self.assertEqual(list(db.execute("SELECT name FROM ui_match WHERE path IS NULL")),
                             [("LoginPlaqueTile",)])

    def test_compare_legacy_pcm(self):
        saved = ROOT/"reverse_engineering/native_prototype/front_end_fidelity/tests/ui_adpcm_verification.json"
        cases = json.loads(saved.read_text("utf8"))["effects"]
        self.assertEqual(len(cases), 5)
        entry = index.manifest()["DATA2/UI.CSF"]
        with fmt.open_archive(index.EXTRACTED, entry) as (buf, _):
            actual = {}
            for obj in fmt.objects(buf):
                if obj.kind != 0xb000:
                    continue
                key, _, _, trim, _, _, start, _ = fmt.wave_info(buf, obj)
                pcm = fmt.ee_pcm(buf[start+16:obj.end-trim*16])
                actual[key] = hashlib.sha256(pcm).hexdigest()
            self.assertEqual(len(actual), 16)
            for case in cases:
                self.assertEqual(actual[fmt.resource_hash(case["sound"])],
                                 case["source_fallback_sha256"])

    def test_sound_id_is_not_a_unique_bank(self):
        with fmt.open_archive(index.EXTRACTED, index.manifest()["DATA/CHAR.ESF"]) as (buf, _):
            banks, pcms = [], []
            for obj in fmt.objects(buf):
                if obj.offset in (25020798, 52246875):
                    key, _, _, trim, _, _, start, digest = fmt.wave_info(buf, obj)
                    self.assertEqual(key, 0x8b150560)
                    banks.append(digest)
                    pcms.append(fmt.ee_pcm(buf[start+16:obj.end-trim*16]))
            self.assertEqual(len(set(banks)), 2)
            self.assertEqual(pcms[0], pcms[1])

    def test_compare_legacy_rgba(self):
        saved = ROOT/"reverse_engineering/asset_research/character_texture_report.json"
        surfaces = json.loads(saved.read_text("utf8"))["surfaces"]
        targets = {s["object_offset"]: s["mipmaps"] for s in surfaces}
        count = 0
        with fmt.open_archive(index.EXTRACTED, index.manifest()["DATA/CHAR.ESF"]) as (buf, _):
            for obj in fmt.objects(buf):
                for mip in targets.get(obj.offset, ()):
                    rgba = png_rgba(fmt.surface_png(buf, obj, mip["level"]))
                    self.assertEqual(hashlib.sha256(rgba).hexdigest(), mip["rgba_sha256"])
                    count += 1
        self.assertEqual(count, 47)

    def test_tracker_against_title_evidence(self):
        saved = ROOT/"reverse_engineering/native_prototype/frontend_iteration2/audio_source/xm_inventory.json"
        report = json.loads(saved.read_text("utf8"))
        with fmt.open_archive(index.EXTRACTED, index.manifest()["DATA2/SETUP.CSF"]) as (buf, _):
            song, = (o for o in fmt.objects(buf) if o.kind == 0xb030)
            header, events, samples = fmt.tracker(buf, song)
            self.assertEqual(header[0], fmt.resource_hash("splash_screen"))
            self.assertEqual(len(samples), 9)
            self.assertEqual(len(events), 2880)
            expected = []
            for pattern in report["patterns"]:
                for e in pattern["events"]:
                    expected.append((pattern["index"], e["row"], e["channel"],
                                     header[3]+e["source_offset"], e["note"], e["instrument"],
                                     e["volume_column"], e["effect"], e["parameter"]))
            self.assertEqual([event for event in events if any(event[4:])], expected)
            corrupt = bytearray(buf)
            struct.pack_into("<I", corrupt, header[3]+0x11c+8, 1)
            with self.assertRaises(ValueError):
                fmt.tracker(corrupt, song)

    def test_extract_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            dest = Path(temp)/"sample.wav"
            index.extract("DATA2/SPELLFX.CSF", 68, dest, "wav")
            with wave.open(str(dest)) as f:
                self.assertEqual((f.getnchannels(), f.getframerate(), f.getnframes()),
                                 (1, 11025, 242*28))
            with self.assertRaises(FileExistsError):
                index.extract("DATA2/SPELLFX.CSF", 68, dest, "object")
            with self.assertRaises(ValueError):
                index.extract("DATA2/SPELLFX.CSF", 69, Path(temp)/"bad", "object")
            png = Path(temp)/"indexed.png"
            index.extract("DATA2/ADDART.CSF", 3440, png, "png")
            self.assertEqual(len(png_rgba(png.read_bytes())), 128*128*4)


if __name__ == "__main__":
    unittest.main()
