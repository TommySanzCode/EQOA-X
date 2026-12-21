"""Read bounded ESF/CSF metadata directly from the inventoried ISO (stdlib only).

No asset payloads are written. CSF decompression is capped at 4 MiB per file.
Object type names are research labels, not proof of payload decoding.
Run from the workspace: python reverse_engineering/asset_research/probe_assets.py
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import struct
import zlib


MAX_CSF_OUTPUT = 4 * 1024 * 1024
MAX_CSF_INPUT = 4 * 1024 * 1024
MAX_NODES = 250_000
MAX_DEPTH = 64
SELECTED = ("/DATA/CHAR.ESF", "/DATA2/ARIAL.CSF", "/DATA2/DEBUG.CSF", "/DATA2/UI.CSF")
TYPE_NAMES = {
    0x1000: "Surface", 0x1001: "SurfaceArray", 0x1100: "Material",
    0x1101: "MaterialArray", 0x1110: "MaterialPalette", 0x1111: "MaterialPaletteHeader",
    0x1200: "PrimBuffer", 0x1210: "SkinPrimBuffer", 0x2000: "SimpleSprite",
    0x2001: "SimpleSpriteHeader", 0x2200: "HSprite", 0x2210: "HSpriteHeader",
    0x2220: "HSpriteArray", 0x2310: "SimpleSubSprite", 0x2311: "SimpleSubSpriteHeader",
    0x2320: "SkinSubSprite", 0x2321: "SkinSubSpriteHeader", 0x2400: "HSpriteHierarchy",
    0x2450: "HSpriteTriggers", 0x2500: "HSpriteAttachments", 0x2600: "HSpriteAnim",
    0x2610: "AnimationContainer", 0x2700: "CSprite", 0x2710: "CSpriteHeader",
    0x2800: "CSpriteArray", 0x2910: "CPlayList", 0x2A10: "LODSprite",
    0x4200: "CollBuffer", 0x5000: "RefMap", 0x7000: "Font",
    0x7010: "FontHeader", 0x7020: "FontWidths", 0x7030: "FontPixels",
    0x9000: "ResourceTable", 0xA000: "ResourceDir", 0xA010: "ResourceDirContents",
}
REFERENCES = [
    "https://github.com/joukop/ESF-file-format/blob/main/src/tv/kiekko/eqoa/file/CSFFile.java",
    "https://github.com/joukop/ESF-file-format/blob/main/src/tv/kiekko/eqoa/file/ObjFile.java",
    "https://github.com/joukop/ESF-file-format/blob/main/src/tv/kiekko/eqoa/file/ObjInfo.java",
    "https://github.com/joukop/ESF-file-format/blob/main/src/tv/kiekko/eqoa/file/ObjType.java",
    "https://github.com/DabDavis/eqoa-esf-tools/blob/main/pkg/esf/animation.go",
    "https://github.com/DabDavis/eqoa-esf-tools/blob/main/pkg/esf/font.go",
]


class BoundedReader:
    def __init__(self, stream, base: int, size: int):
        if base < 0 or size < 0:
            raise ValueError("negative extent")
        self.stream, self.base, self.size = stream, base, size
        self.bytes_read = 0

    def read(self, offset: int, count: int) -> bytes:
        if offset < 0 or count < 0 or offset > self.size or count > self.size - offset:
            raise ValueError(f"read beyond extent: offset={offset}, count={count}, size={self.size}")
        self.stream.seek(self.base + offset)
        data = self.stream.read(count)
        if len(data) != count:
            raise ValueError("truncated source extent")
        self.bytes_read += count
        return data


def decompress_csf(reader: BoundedReader):
    header = reader.read(0, 40)
    magic, blocks, compressed_total, declared_total, start, field32, field36 = struct.unpack("<4sIQQQII", header)
    if magic != b"CESF" or not 1 <= blocks <= 256:
        raise ValueError("unsupported CSF header")
    if reader.size > MAX_CSF_INPUT or declared_total > MAX_CSF_OUTPUT:
        raise ValueError("CSF probe size cap exceeded")
    if start < 40 or start > reader.size:
        raise ValueError("invalid CSF block offset")
    pos, output, block_metadata = start, bytearray(), []
    compressed_seen = 0
    for index in range(blocks):
        compressed, declared = struct.unpack("<II", reader.read(pos, 8))
        if compressed == 0 or declared == 0 or declared > MAX_CSF_OUTPUT - len(output):
            raise ValueError("invalid/oversized CSF block")
        payload = reader.read(pos + 8, compressed)
        inflater = zlib.decompressobj()
        part = inflater.decompress(payload, declared + 1)
        if len(part) != declared or not inflater.eof or inflater.unconsumed_tail or inflater.unused_data:
            raise ValueError("CSF block length or zlib boundary mismatch")
        output.extend(part)
        block_metadata.append({"index": index, "header_offset": pos, "compressed_size": compressed,
                               "decompressed_size": len(part), "zlib_stream_complete": True})
        compressed_seen += compressed
        pos += 8 + compressed
    if compressed_seen != compressed_total or len(output) != declared_total or pos != reader.size:
        raise ValueError("CSF aggregate length mismatch or trailing bytes")
    return bytes(output), {
        "magic": "CESF", "blocks": blocks, "compressed_payload_total": compressed_total,
        "decompressed_total": declared_total, "block_data_offset": start,
        "uninterpreted_field_32": field32, "uninterpreted_field_36_hex": f"0x{field36:08X}",
        "block_metadata": block_metadata, "decompressed_sha256": hashlib.sha256(output).hexdigest(),
        "all_length_checks_passed": True,
    }


def inventory_esf(reader: BoundedReader):
    raw_header = reader.read(0, 32)
    magic, roots, filetype, field12, start, field24 = struct.unpack("<4sIIIQQ", raw_header)
    if magic != b"FJBO" or not 1 <= roots <= MAX_NODES or not 32 <= start <= reader.size:
        raise ValueError("unsupported ESF header")
    if roots > (reader.size - start) // 12:
        raise ValueError("root count exceeds available object headers")
    types, versions, examples = Counter(), Counter(), defaultdict(list)
    root_nodes = []
    count = maximum_depth = payload_bytes = 0

    def parse_node(pos: int, parent_end: int, depth: int):
        nonlocal count, maximum_depth, payload_bytes
        if depth > MAX_DEPTH or count >= MAX_NODES or pos + 12 > parent_end:
            raise ValueError("object tree bounds/resource limit exceeded")
        kind, version, body_size, children = struct.unpack("<HHII", reader.read(pos, 12))
        body_start = pos + 12
        end = body_start + body_size
        if end > parent_end or children > body_size // 12:
            raise ValueError(f"object overflows parent at 0x{pos:X}")
        count += 1
        maximum_depth = max(maximum_depth, depth)
        types[kind] += 1
        versions[(kind, version)] += 1
        sample = {"header_offset": pos, "type_hex": f"0x{kind:04X}", "version": version,
                  "body_size": body_size, "children": children, "depth": depth, "end_offset": end}
        if len(examples[kind]) < 3:
            examples[kind].append(sample)
        child_pos = body_start
        for _ in range(children):
            child_pos, _ = parse_node(child_pos, end, depth + 1)
        payload_bytes += end - child_pos
        return end, sample

    pos = start
    for _ in range(roots):
        pos, root = parse_node(pos, reader.size, 0)
        root_nodes.append(root)
    if pos != reader.size:
        raise ValueError(f"unexplained trailing bytes: {reader.size - pos}")
    return {
        "header": {"raw_magic_ascii": "FJBO", "community_name_for_magic": "OBJF",
                   "root_count_field": roots, "file_type_hex": f"0x{filetype:08X}",
                   "uninterpreted_field_12": field12, "root_offset": start,
                   "uninterpreted_field_24_hex": f"0x{field24:016X}", "hex": raw_header.hex()},
        "logical_size": reader.size, "root_nodes": root_nodes, "node_count": count,
        "maximum_depth": maximum_depth, "object_header_bytes": count * 12,
        "unparsed_payload_bytes": payload_bytes, "metadata_read_bytes": reader.bytes_read,
        "all_object_bounds_passed": True, "tree_reaches_exact_file_end": True,
        "type_histogram": [{"type_hex": f"0x{kind:04X}", "research_label": TYPE_NAMES.get(kind),
                            "count": number, "versions": {str(ver): n for (k, ver), n in sorted(versions.items()) if k == kind},
                            "sample_headers": examples[kind]}
                           for kind, number in sorted(types.items())],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=Path(__file__).resolve().parents[1] / "iso_inventory.json")
    args = parser.parse_args()
    inv = json.loads(args.inventory.read_text(encoding="utf-8-sig"))
    source = Path(inv["source"])
    size = source.stat().st_size
    if size != inv["image_size"]:
        raise ValueError("source size changed from inventory")
    entries = {e["path"]: e for e in inv["entries"] if not e["directory"]}
    results = []
    with source.open("rb") as iso:
        for logical_path in SELECTED:
            entry = entries[logical_path]
            if entry["offset"] < 0 or entry["size"] <= 0 or entry["offset"] + entry["size"] > size:
                raise ValueError("ISO entry outside image")
            reader = BoundedReader(iso, entry["offset"], entry["size"])
            result = {"iso_path": logical_path, "iso_extent_sector": entry["extent"],
                      "iso_byte_offset": entry["offset"], "stored_size": entry["size"]}
            if logical_path.endswith(".CSF"):
                data, result["csf"] = decompress_csf(reader)
                result["esf"] = inventory_esf(BoundedReader(io.BytesIO(data), 0, len(data)))
            else:
                result["esf"] = inventory_esf(reader)
            result["iso_bytes_read"] = reader.bytes_read
            results.append(result)
    report = {
        "source": str(source), "source_size": size,
        "inventory_sha256_not_recomputed_by_this_probe": inv.get("sha256"),
        "scope": "Metadata only. No meshes, images, animation frames, or executable code decoded.",
        "verified_layout": "ESF 32-byte file header; 12-byte object headers; body_size excludes all 12 header bytes. Children begin at body start, remaining bytes are uninterpreted payload.",
        "research_label_caveat": "Type labels come from public community research. Numeric types, counts, versions and bounds are observed; label semantics are not independently verified here.",
        "limits": {"max_csf_input": MAX_CSF_INPUT, "max_csf_output": MAX_CSF_OUTPUT,
                   "max_nodes": MAX_NODES, "max_depth": MAX_DEPTH},
        "references": REFERENCES, "assets": results,
    }
    output = Path(__file__).resolve().parent / "asset_metadata.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for result in results:
        print(f"{result['iso_path']}: {result['esf']['node_count']} objects, {result['esf']['logical_size']} logical bytes; all bounds passed")
    print(f"Metadata written to {output}; no asset payloads written")


if __name__ == "__main__":
    main()
