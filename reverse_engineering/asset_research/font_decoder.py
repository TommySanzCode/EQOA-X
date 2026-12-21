"""Decode DATA2/ARIAL.CSF directly from the inventoried ISO, without modifying it.

Layout follows the game's VIESFParse::ParseFontObj (analysis VA 0x00856b30),
VIRFont::InitChars (0x00831ba0), and VIESFParse::Convert8 (0x0085a228).
This bounded decoder intentionally accepts the observed one-font, 8-bit-indexed
layout only. It uses the shared read-only CSF/ESF probing helpers unchanged.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import struct
import zlib

from probe_assets import BoundedReader, decompress_csf, inventory_esf


SAMPLE_LINES = ["EverQuest Online Adventures", "Frontiers - original disc font",
                "The quick brown fox jumps.", "0123456789 !? @#$% & () []"]
SOURCE_ROUTINES = {
    "font_object_dispatch": "0x0084dd38 VIESFParse::ParseObject",
    "serialized_layout": "0x00856b30 VIESFParse::ParseFontObj",
    "font_fields": "0x00830990 VIRFont::Init",
    "glyph_code_and_pointer": "0x00830bf8 VIRFont::BeginChar",
    "glyph_width_and_row_bytes": "0x00831ba0 VIRFont::InitChars",
    "string_width": "0x00831830 VIRFont::GetStringWidth(char const *, int)",
    "indexed_pixel_copy": "0x0085a228 VIESFParse::Convert8",
    "palette_byte_layout": "0x00859d90 VIESFParse::Convert32",
    "resource_blend_selector": "0x00830c48 VIRFont::CreateResources",
}


def require(condition, description):
    if not condition:
        raise ValueError(description)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def png_indexed(width, height, pixels, palette):
    require(len(pixels) == width * height, "PNG pixel count mismatch")
    require(1 <= len(palette) <= 256, "Invalid PNG palette")
    rows = b"".join(b"\0" + pixels[y * width:(y + 1) * width] for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
            + chunk(b"PLTE", bytes(c for p in palette for c in p[:3]))
            + chunk(b"tRNS", bytes(p[3] for p in palette))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def parse_font(data):
    reader = BoundedReader(io.BytesIO(data), 0, len(data))
    tree = inventory_esf(reader)
    require(tree["header"]["root_count_field"] == 1, "Only one-font files are supported")
    root = tree["root_nodes"][0]
    require(root["type_hex"] == "0x7000" and root["children"] == 3, "Unexpected font object tree")
    children, pos = [], root["header_offset"] + 12
    for expected in (0x7010, 0x7020, 0x7030):
        kind, version, length, count = struct.unpack("<HHII", reader.read(pos, 12))
        require(kind == expected and count == 0, "Unexpected font child type/children")
        body = pos + 12
        reader.read(body, length)
        children.append({"type": kind, "version": version, "header_offset": pos,
                         "payload_offset": body, "payload_size": length, "end_offset": body + length})
        pos = body + length
    require(pos == root["end_offset"] == len(data), "Font tree does not reach exact EOF")
    header, widths_node, pixels_node = children
    require(header["version"] in (0, 1), "Unsupported font header version")
    require(header["payload_size"] == (16 if header["version"] == 0 else 20), "Font header size mismatch")
    resource_id, count, height, depth = struct.unpack("<IiiI", reader.read(header["payload_offset"], 16))
    blend_selector = 1 if header["version"] == 0 else struct.unpack("<i", reader.read(header["payload_offset"] + 16, 4))[0]
    require(1 <= count <= 4096 and 1 <= height <= 256, "Font dimensions exceed decoder limits")
    require(depth == 1, "Only the observed 8-bit indexed source format is decoded")
    require(widths_node["payload_size"] == count, "Width count mismatch")
    widths = reader.read(widths_node["payload_offset"], count)
    require(all(widths), "Zero-width glyph is outside the observed layout")
    pos = pixels_node["payload_offset"]
    palette_count = struct.unpack("<i", reader.read(pos, 4))[0]
    require(1 <= palette_count <= 256, "Invalid font palette count")
    palette_offset = pos + 4
    palette_bytes = reader.read(palette_offset, palette_count * 4)
    palette = [list(palette_bytes[j:j + 4]) for j in range(0, len(palette_bytes), 4)]
    # No channel-order assumption is required for this specific grayscale file.
    require(all(r == g == b for r, g, b, a in palette), "Non-grayscale palette requires further channel-order review")
    pos = palette_offset + len(palette_bytes)
    glyphs, payloads, histogram = [], [], Counter()
    for index, width in enumerate(widths):
        record_offset = pos
        code, stride = struct.unpack("<Hi", reader.read(pos, 6))
        pos += 6
        require(width <= stride <= 256, "Glyph source row stride invalid")
        size = stride * height
        require(pos + size <= pixels_node["end_offset"], "Glyph pixels exceed FontPixels body")
        source_pixels = reader.read(pos, size)
        pixels = b"".join(source_pixels[y * stride:y * stride + width] for y in range(height))
        require(max(pixels) < palette_count, "Glyph index exceeds palette")
        histogram.update(pixels)
        ink = [(x, y) for y in range(height) for x in range(width) if palette[pixels[y * width + x]][3] != 0]
        bounds = None if not ink else [min(x for x, y in ink), min(y for x, y in ink),
                                       max(x for x, y in ink) + 1, max(y for x, y in ink) + 1]
        glyphs.append({"index": index, "code_unit": code, "code_unit_hex": f"0x{code:04X}",
                       "ascii_character": chr(code) if 32 <= code <= 126 else None,
                       "advance_width": width, "bitmap_width": width, "bitmap_height": height,
                       "source_row_stride_bytes": stride,
                       "width_value_offset": widths_node["payload_offset"] + index,
                       "record_offset": record_offset, "pixel_offset": pos, "stored_pixel_bytes": size,
                       "pixel_indices_sha256": sha(pixels), "ink_bounds_exclusive": bounds})
        payloads.append(pixels)
        pos += size
    require(pos == pixels_node["end_offset"] == len(data), "Unparsed or truncated FontPixels bytes")
    codes = [g["code_unit"] for g in glyphs]
    require(codes == sorted(set(codes)), "Glyph codes are not unique and sorted for FindChar")
    return {"tree": tree, "children": children, "resource_id_hex": f"0x{resource_id:08X}",
            "header_version": header["version"], "glyph_count": count, "glyph_height": height,
            "source_bit_depth_enum": depth, "source_bits_per_pixel": 8,
            "material_blend_selector": blend_selector, "maximum_glyph_width": max(widths),
            "palette_offset": palette_offset, "palette_count": palette_count, "palette_rgba_bytes": palette,
            "used_index_counts": {str(k): v for k, v in sorted(histogram.items())},
            "glyphs": glyphs, "final_offset": pos, "all_bounds_passed": True,
            "font_pixels_reaches_exact_eof": True, "codes_unique_and_sorted": True}, payloads


def write_examples(font, payloads, output):
    output.mkdir(parents=True, exist_ok=True)
    columns, padding = 16, 1
    cell_width, cell_height = font["maximum_glyph_width"] + 2 * padding, font["glyph_height"] + 2 * padding
    rows = (font["glyph_count"] + columns - 1) // columns
    width, height = columns * cell_width, rows * cell_height
    atlas = bytearray(width * height)
    require(font["palette_rgba_bytes"][0][3] == 0, "Atlas gap index must be transparent")
    for glyph, pixels in zip(font["glyphs"], payloads):
        x = (glyph["index"] % columns) * cell_width + padding
        y = (glyph["index"] // columns) * cell_height + padding
        glyph["atlas_rect"] = {"x": x, "y": y, "width": glyph["bitmap_width"], "height": glyph["bitmap_height"]}
        for row in range(glyph["bitmap_height"]):
            start = (y + row) * width + x
            atlas[start:start + glyph["bitmap_width"]] = pixels[row * glyph["bitmap_width"]:(row + 1) * glyph["bitmap_width"]]
    atlas_data = png_indexed(width, height, bytes(atlas), font["palette_rgba_bytes"])
    (output / "arial_atlas.png").write_bytes(atlas_data)
    font["atlas"] = {"path": "font_examples/arial_atlas.png", "width": width, "height": height,
                     "columns": columns, "cell_width": cell_width, "cell_height": cell_height,
                     "transparent_padding_pixels": padding, "png_sha256": sha(atlas_data)}
    mapping = {g["code_unit"]: (g, p) for g, p in zip(font["glyphs"], payloads)}
    spacing, margin, line_gap = 0, 8, 6
    advances = [sum(mapping[ord(c)][0]["advance_width"] + spacing for c in line) for line in SAMPLE_LINES]
    sample_width = max(advances) + 2 * margin
    sample_height = len(SAMPLE_LINES) * font["glyph_height"] + (len(SAMPLE_LINES) - 1) * line_gap + 2 * margin
    sample = bytearray(sample_width * sample_height)
    for row, line in enumerate(SAMPLE_LINES):
        x, y = margin, margin + row * (font["glyph_height"] + line_gap)
        for char in line:
            glyph, pixels = mapping[ord(char)]
            for yy in range(font["glyph_height"]):
                start = (y + yy) * sample_width + x
                sample[start:start + glyph["bitmap_width"]] = pixels[yy * glyph["bitmap_width"]:(yy + 1) * glyph["bitmap_width"]]
            x += glyph["advance_width"] + spacing
    sample_data = png_indexed(sample_width, sample_height, bytes(sample), font["palette_rgba_bytes"])
    (output / "arial_sample.png").write_bytes(sample_data)
    font["sample"] = {"path": "font_examples/arial_sample.png", "lines": SAMPLE_LINES,
                      "string_advances_pixels": advances, "spacing_parameter": spacing,
                      "width": sample_width, "height": sample_height, "margin": margin,
                      "presentation_line_gap": line_gap, "png_sha256": sha(sample_data)}
    (output / "arial_glyph_metrics.json").write_text(json.dumps({
        "resource_id_hex": font["resource_id_hex"], "glyph_height": font["glyph_height"],
        "atlas": font["atlas"], "palette_rgba_bytes": font["palette_rgba_bytes"],
        "glyphs": font["glyphs"]}, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=Path(__file__).resolve().parents[1] / "iso_inventory.json")
    args = parser.parse_args()
    inv = json.loads(args.inventory.read_text(encoding="utf-8-sig"))
    source = Path(inv["source"])
    require(source.stat().st_size == inv["image_size"], "ISO size changed from inventory")
    entry = next(e for e in inv["entries"] if e["path"] == "/DATA2/ARIAL.CSF" and not e["directory"])
    require(0 <= entry["offset"] <= source.stat().st_size - entry["size"], "ISO extent outside source")
    with source.open("rb") as stream:
        reader = BoundedReader(stream, entry["offset"], entry["size"])
        stored = reader.read(0, entry["size"])
        data, csf = decompress_csf(reader)
    font, payloads = parse_font(data)
    output = Path(__file__).resolve().parent
    write_examples(font, payloads, output / "font_examples")
    report = {"source_iso": str(source), "logical_asset": entry["path"], "iso_byte_offset": entry["offset"],
              "stored_size": entry["size"], "stored_sha256": sha(stored), "decompressed_size": len(data),
              "decompressed_sha256": sha(data), "iso_read_only": True, "csf": csf,
              "source_decompilation": "../decompiled/client_engine/decompiled.c", "source_routines": SOURCE_ROUTINES,
              "palette_interpretation": "Source entries preserve four bytes. Convert32 preserves byte 3 as alpha; Convert8 either copies indexes or looks up entries. All RGB components are equal in this font, so RGB/BGR channel order cannot affect the exported image. Alpha uses only observed endpoints 0 and 255.",
              "metric_interpretation": "Widths are both bitmap widths and advance widths, as stored by InitChars and summed by GetStringWidth. No independent bearing, kerning, or baseline field is present in this parsed structure; none is invented. Glyph identifiers remain raw unsigned 16-bit codes; only ASCII labels are supplied.",
              "preview_scope": "Atlas placement, padding, and sample line gaps are presentation choices. The game creates a 256x256 runtime glyph cache, whose allocation order is not reproduced by this contact-sheet atlas.",
              "font": font}
    (output / "font_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Decoded {font['glyph_count']} glyphs, height {font['glyph_height']}, max width {font['maximum_glyph_width']}; exact EOF at {len(data)}.")
    print(f"Atlas: {font['atlas']['width']}x{font['atlas']['height']}; sample widths: {font['sample']['string_advances_pixels']}")
    print(f"Report: {output / 'font_report.json'}")


if __name__ == "__main__":
    main()
