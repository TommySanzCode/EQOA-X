"""Bounded EQOA hierarchy/animation decoder derived from recovered SUPPORT code.

Reads the inventoried ISO, never modifies it. Writes a compact validation report
and selected JSON examples only. No third-party packages or client execution.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path
import struct

from probe_assets import BoundedReader, decompress_csf, MAX_DEPTH, MAX_NODES

MAX_PAYLOAD = 8 * 1024 * 1024
MAX_BONES = 4096
MAX_FRAMES = 100000
MAX_EXAMPLE_FRAMES = 80
FRAME_COMPONENTS = ["qx", "qy", "qz", "qw", "scale", "x", "y", "z"]


def object_tree(reader):
    magic, roots, filetype, _, start, _ = struct.unpack("<4sIIIQQ", reader.read(0, 32))
    if magic != b"FJBO" or filetype != 0xAB4F or not 1 <= roots <= MAX_NODES:
        raise ValueError("unsupported ESF header")
    if not 32 <= start <= reader.size:
        raise ValueError("invalid ESF root start")
    nodes = []

    def visit(pos, limit, depth, parent):
        if depth > MAX_DEPTH or len(nodes) >= MAX_NODES or pos + 12 > limit:
            raise ValueError("object tree limit exceeded")
        kind, version, body_size, nchildren = struct.unpack("<HHII", reader.read(pos, 12))
        end = pos + 12 + body_size
        if end > limit or nchildren > body_size // 12:
            raise ValueError(f"object bounds at 0x{pos:X}")
        node = {"type": kind, "version": version, "offset": pos, "end": end,
                "children": [], "parent": parent, "index": len(nodes)}
        nodes.append(node)
        p = pos + 12
        for _ in range(nchildren):
            child, p = visit(p, end, depth + 1, node["index"])
            node["children"].append(child["index"])
        node["payload_offset"] = p
        node["payload_size"] = end - p
        return node, end

    pos = start
    for _ in range(roots):
        _, pos = visit(pos, reader.size, 0, None)
    if pos != reader.size:
        raise ValueError("ESF tree does not end at file boundary")
    return nodes


class Payload:
    def __init__(self, reader, node):
        if node["children"] or node["payload_size"] > MAX_PAYLOAD:
            raise ValueError("expected bounded leaf payload")
        self.data = reader.read(node["payload_offset"], node["payload_size"])
        self.pos = 0
        self.base = node["payload_offset"]

    def get(self, fmt):
        size = struct.calcsize("<" + fmt)
        if size > len(self.data) - self.pos:
            raise ValueError(f"payload truncated at 0x{self.base + self.pos:X}")
        result = struct.unpack_from("<" + fmt, self.data, self.pos)
        self.pos += size
        for v in result:
            if isinstance(v, float) and not math.isfinite(v):
                raise ValueError(f"nonfinite float at 0x{self.base + self.pos - size:X}")
        return result[0] if len(result) == 1 else list(result)

    def count(self, maximum, label):
        count = self.get("i")
        if not 0 <= count <= maximum:
            raise ValueError(f"invalid {label} count {count}")
        return count

    def finish(self):
        if self.pos != len(self.data):
            raise ValueError(f"unconsumed payload: {len(self.data) - self.pos} bytes")


def source_fields(node):
    return {"object_offset": node["offset"], "object_offset_hex": f"0x{node['offset']:X}",
            "payload_offset": node["payload_offset"], "payload_size": node["payload_size"],
            "type_hex": f"0x{node['type']:04X}", "version": node["version"]}


def decode_hierarchy(reader, node):
    ver = node["version"]
    if node["type"] != 0x2400 or ver not in (0, 1, 2):
        raise ValueError("unsupported hierarchy type/version")
    p = Payload(reader, node)
    lods = [p.get("f") for _ in range(p.count(128, "LOD"))] if ver else []
    count = p.count(MAX_BONES, "bone")
    record_size = 36 + (4 if ver else 0) + (12 if ver >= 2 else 0)
    if len(p.data) - p.pos != count * record_size:
        raise ValueError("hierarchy count/record size mismatch")
    bones = []
    for index in range(count):
        record_offset = p.base + p.pos
        parent = p.get("i")
        if parent < -1 or parent >= index:
            raise ValueError(f"bone {index}: parent {parent} is not root/preceding bone")
        quat, scale, pos = p.get("4f"), p.get("f"), p.get("3f")
        extra = p.get("i") if ver else None
        fix = p.get("3f") if ver >= 2 else [1.0, 1.0, 1.0]
        bones.append({"index": index, "parent": parent, "source_offset": record_offset,
                      "bind_quaternion_xyzw": quat, "bind_scale": scale,
                      "bind_position_xyz": pos, "node_field_0x0c": extra,
                      "fix_scale_xyz": fix})
    p.finish()
    return {**source_fields(node), "lod_distance_thresholds": lods, "node_count": count,
            "bind_transform_space": "model/global inferred from SetNodeBindPose; runtime unverified",
            "nodes": bones, "exact_payload_consumed": True}


def decode_refmap(reader, node):
    if node["type"] != 0x5000 or node["version"] != 0:
        raise ValueError("unsupported refmap type/version")
    p = Payload(reader, node)
    ident = p.get("I")
    count = p.count(100000, "refmap")
    if len(p.data) - p.pos != count * 8:
        raise ValueError("refmap record size mismatch")
    pairs = [p.get("ii") for _ in range(count)]
    p.finish()
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError("duplicate refmap keys")
    return {**source_fields(node), "dictionary_id": ident, "entries": pairs}


def decode_animation(reader, node, retain_frames=False):
    ver = node["version"]
    if node["type"] != 0x2600 or ver not in (0, 1, 2, 3):
        raise ValueError("unsupported animation type/version")
    p = Payload(reader, node)
    ident = p.get("I")
    fmt = p.get("i") if ver > 1 else 0
    if fmt not in (0, 1):
        raise ValueError(f"unsupported input animation format {fmt}")
    ntracks = p.count(MAX_BONES, "track")
    nframes = p.count(MAX_FRAMES, "frame")
    nkeys = p.count(100000, "keyframe") if ver >= 3 else 0
    play_rate = p.get("f")
    play_speed, playback_type = (p.get("f"), p.get("i")) if ver else (1.0, 0)
    stride = 16 if fmt else 32
    if len(p.data) - p.pos != ntracks * (4 + nframes * stride) + nkeys * 8:
        raise ValueError("animation counts/record size mismatch")
    tracks = []
    minnorm, maxnorm, maxabspos, maxabsscale = math.inf, 0.0, 0.0, 0.0
    changed_tracks = 0
    for index in range(ntracks):
        ref_offset = p.base + p.pos
        ref = p.get("i")
        frames, first, changed = [], None, False
        track = {"track_index": index, "node_ref_id": ref, "node_ref_id_hex": f"0x{ref & 0xFFFFFFFF:08X}",
                 "source_offset": ref_offset, "frame_source_offset": ref_offset + 4}
        for frame_index in range(nframes):
            raw = p.get("8h" if fmt else "8f")
            values = ([v / 32767.0 for v in raw[:4]] + [v / 512.0 for v in raw[4:]]) if fmt else raw
            norm = math.sqrt(sum(v * v for v in values[:4]))
            minnorm, maxnorm = min(minnorm, norm), max(maxnorm, norm)
            maxabspos = max(maxabspos, *(abs(v) for v in values[5:]))
            maxabsscale = max(maxabsscale, abs(values[4]))
            if first is None:
                first = raw
            elif raw != first:
                changed = True
            if retain_frames:
                frames.append(values)
        if retain_frames:
            track["frames"] = frames
        track["changes_between_stored_frames"] = changed
        changed_tracks += int(changed)
        tracks.append(track)
    keys = [{"ref_id": p.get("i"), "time": p.get("f")} for _ in range(nkeys)]
    p.finish()
    return {**source_fields(node), "dictionary_id": ident, "dictionary_id_hex": f"0x{ident:08X}",
            "format": fmt, "frame_components": FRAME_COMPONENTS, "track_count": ntracks,
            "frame_count_per_track": nframes, "keyframe_count": nkeys, "play_rate": play_rate,
            "play_speed": play_speed, "playback_type": playback_type, "tracks": tracks, "keyframes": keys,
            "stats": {"quaternion_norm_min": None if minnorm == math.inf else minnorm,
                      "quaternion_norm_max": maxnorm, "max_abs_position_component": maxabspos,
                      "max_abs_scale": maxabsscale, "changed_tracks": changed_tracks},
            "all_floats_finite": True, "exact_payload_consumed": True}


def decode_playlist(reader, node):
    ver = node["version"]
    if node["type"] != 0x2910 or ver not in (0, 1, 2, 3):
        raise ValueError("unsupported playlist type/version")
    p = Payload(reader, node)
    count = p.count(100000, "playlist")
    result = []
    for _ in range(count):
        ids = [p.get("I"), p.get("I") if ver else 0]
        slot, speed, flags = p.get("i"), p.get("f"), p.get("i")
        sounds = []
        if ver > 1:
            for _ in range(2):
                sounds.append({"dictionary_id": p.get("I"), "volume": p.get("f"),
                               "time": p.get("f") if ver > 2 else 0.0})
        result.append({"animation_ids": ids, "slot_index": slot, "speed": speed,
                       "playback_type_or_flags": flags, "sounds": sounds})
    p.finish()
    return {**source_fields(node), "entries": result, "exact_payload_consumed": True}


def ancestor_sprite(nodes, node):
    idx = node["parent"]
    while idx is not None:
        candidate = nodes[idx]
        if candidate["type"] in (0x2200, 0x2700):
            return candidate
        idx = candidate["parent"]
    return None


def sprite_id(reader, nodes, sprite):
    header_type = 0x2710 if sprite["type"] == 0x2700 else 0x2210
    for idx in sprite["children"]:
        header = nodes[idx]
        if header["type"] == header_type and header["payload_size"] >= 4:
            return struct.unpack("<I", reader.read(header["payload_offset"], 4))[0]
    return None


def inspect_archive(reader, archive_name, examples_dir, requested_offsets):
    nodes = object_tree(reader)
    errors, hierarchies, maps, playlists = [], {}, {}, {}
    sprites = {n["index"]: n for n in nodes if n["type"] in (0x2200, 0x2700)}
    example_sprites, examples = set(), []
    counts = Counter()

    def fail(node, exc):
        errors.append({**source_fields(node), "error": str(exc)})

    for node in nodes:
        if node["type"] not in (0x2400, 0x2910):
            continue
        try:
            sprite = ancestor_sprite(nodes, node)
            if sprite is None:
                raise ValueError("no enclosing sprite")
            if node["type"] == 0x2910:
                playlists[sprite["index"]] = decode_playlist(reader, node)
                counts["playlists_validated"] += 1
                continue
            hierarchy = decode_hierarchy(reader, node)
            if sprite["index"] in hierarchies:
                raise ValueError("multiple direct hierarchies for sprite")
            hierarchies[sprite["index"]] = hierarchy
            siblings = sprite["children"]
            position = siblings.index(node["index"])
            if position + 1 >= len(siblings) or nodes[siblings[position + 1]]["type"] != 0x5000:
                raise ValueError("no RefMap immediately following hierarchy")
            refmap = decode_refmap(reader, nodes[siblings[position + 1]])
            for key, value in refmap["entries"]:
                if value < -1 or value >= hierarchy["node_count"]:
                    raise ValueError(f"RefMap key {key} maps outside hierarchy: {value}")
            maps[sprite["index"]] = refmap
            counts["hierarchies_validated"] += 1
            counts["bones_validated"] += hierarchy["node_count"]
            counts[f"hierarchy_version_{node['version']}"] += 1
            if archive_name.endswith("DEBUG.CSF") or sprite["offset"] in requested_offsets:
                example_sprites.add(sprite["index"])
            elif not requested_offsets and 8 <= hierarchy["node_count"] <= 80:
                already = [hierarchies[i]["version"] for i in example_sprites]
                if hierarchy["version"] not in already or len(example_sprites) < 3:
                    example_sprites.add(sprite["index"])
        except (ValueError, struct.error) as exc:
            fail(node, exc)

    selected_anims = {i: [] for i in example_sprites}
    catalog = []
    norm_min, norm_max, position_max = math.inf, 0.0, 0.0
    frame_total = 0
    for node in nodes:
        if node["type"] != 0x2600:
            continue
        try:
            sprite = ancestor_sprite(nodes, node)
            animation = decode_animation(reader, node)
            counts["animations_validated"] += 1
            counts[f"animation_version_{node['version']}"] += 1
            counts[f"animation_format_{animation['format']}"] += 1
            counts["tracks_validated"] += animation["track_count"]
            counts["keyframes_validated"] += animation["keyframe_count"]
            counts["changing_tracks"] += animation["stats"]["changed_tracks"]
            frame_total += animation["track_count"] * animation["frame_count_per_track"]
            if animation["stats"]["quaternion_norm_min"] is not None:
                norm_min = min(norm_min, animation["stats"]["quaternion_norm_min"])
            norm_max = max(norm_max, animation["stats"]["quaternion_norm_max"])
            position_max = max(position_max, animation["stats"]["max_abs_position_component"])
            if sprite is None or sprite["index"] not in maps:
                raise ValueError("animation has no decoded enclosing sprite RefMap")
            mapping = dict(maps[sprite["index"]]["entries"])
            linked = 0
            for track in animation["tracks"]:
                track["bone_index"] = mapping.get(track["node_ref_id"], -1)
                linked += int(track["bone_index"] != -1)
            counts["linked_tracks"] += linked
            counts["unmapped_tracks_skipped_by_original_AddPlay"] += animation["track_count"] - linked
            if sprite["index"] in selected_anims and len(selected_anims[sprite["index"]]) < 3:
                if (animation["frame_count_per_track"] <= MAX_EXAMPLE_FRAMES and
                        animation["track_count"] <= 80):
                    decoded = decode_animation(reader, node, retain_frames=True)
                    for track in decoded["tracks"]:
                        track["bone_index"] = mapping.get(track["node_ref_id"], -1)
                    selected_anims[sprite["index"]].append(decoded)
            catalog.append({"offset": node["offset"], "dictionary_id": animation["dictionary_id"],
                            "sprite_offset": sprite["offset"], "frames": animation["frame_count_per_track"],
                            "tracks": animation["track_count"]})
        except (ValueError, struct.error) as exc:
            fail(node, exc)

    # Only small example exports; the 15k-entry animation catalog stays in memory.
    for index in sorted(example_sprites):
        sprite = sprites[index]
        ident = sprite_id(reader, nodes, sprite)
        example = {"schema_version": 1, "archive": archive_name,
                   "offset_basis": "offsets within decompressed ESF; CHAR.ESF is stored uncompressed",
                   "sprite": {**source_fields(sprite), "dictionary_id": ident,
                              "dictionary_id_hex": None if ident is None else f"0x{ident:08X}"},
                   "hierarchy": hierarchies[index], "bone_ref_map": maps.get(index),
                   "playlist": playlists.get(index), "animations": selected_anims[index],
                   "coordinate_caveats": ["Coordinates and quaternion order preserved; axes, handedness and units unvalidated.",
                     "Hierarchy bind positions are inferred model/global coordinates, not local offsets.",
                     "Animation values are stored samples, not evaluated skinning matrices or invented poses.",
                     "Track references absent from RefMap are skipped by original AddPlay; bone_index is -1."]}
        name = f"{Path(archive_name).stem.lower()}_sprite_{sprite['offset']:08x}.json"
        output = examples_dir / name
        serialized = json.dumps(example, separators=(",", ":"), allow_nan=False) + "\n"
        if len(serialized.encode()) > 2 * 1024 * 1024:
            raise ValueError("example JSON exceeds 2 MiB cap")
        output.write_text(serialized, encoding="utf-8")
        examples.append({"path": str(output), "sprite_offset": sprite["offset"], "dictionary_id": ident,
                         "bones": hierarchies[index]["node_count"], "animations": len(selected_anims[index]),
                         "json_bytes": output.stat().st_size,
                         "sha256": hashlib.sha256(output.read_bytes()).hexdigest()})

    return {"archive": archive_name, "object_count": len(nodes), "sprite_count": len(sprites),
            "all_object_tree_bounds_passed": True, "decoded_counts": dict(sorted(counts.items())),
            "frame_records_checked": frame_total,
            "animation_quaternion_norm_range": [None if norm_min == math.inf else norm_min, norm_max],
            "maximum_absolute_animation_position_component": position_max,
            "maximum_frames_per_track": max((a["frames"] for a in catalog), default=0),
            "maximum_animation_track_count": max((a["tracks"] for a in catalog), default=0),
            "decode_errors": errors, "examples": examples, "logical_bytes_read": reader.bytes_read}


def self_check():
    """Meaningful rejection checks for untrusted extents, payloads and parents."""
    def rejected(fn):
        try:
            fn()
        except ValueError:
            return
        raise AssertionError("malformed input was accepted")
    rejected(lambda: BoundedReader(io.BytesIO(b"123"), 0, 3).read(2, 2))
    def hierarchy(payload):
        node = {"type": 0x2400, "version": 0, "children": [], "offset": 0,
                "payload_offset": 0, "payload_size": len(payload)}
        return decode_hierarchy(BoundedReader(io.BytesIO(payload), 0, len(payload)), node)
    rejected(lambda: hierarchy(struct.pack("<ii8f", 1, 0, 0, 0, 0, 1, 1, 0, 0, 0)))
    rejected(lambda: hierarchy(struct.pack("<ii8f", 1, -1, 0, 0, 0, 1, 1, math.inf, 0, 0)))
    rejected(lambda: hierarchy(struct.pack("<i", 1)))
    def anim(payload, version):
        node = {"type": 0x2600, "version": version, "children": [], "offset": 0,
                "payload_offset": 0, "payload_size": len(payload)}
        return decode_animation(BoundedReader(io.BytesIO(payload), 0, len(payload)), node, True)
    floating = struct.pack("<Iiif", 7, 1, 1, 30.0) + struct.pack("<i8f", 9, 0, 0, 0, 1, 1, 2, 3, 4)
    a = anim(floating, 0)
    assert a["play_speed"] == 1 and a["tracks"][0]["frames"][0] == [0, 0, 0, 1, 1, 2, 3, 4]
    packed = (struct.pack("<Iiiiiffi", 7, 1, 1, 1, 1, 24.0, 0.5, 2) +
              struct.pack("<i8h", 9, -32767, 0, 0, 0, 512, -1024, 1536, 2048) + struct.pack("<if", 12, 0.5))
    a = anim(packed, 3)
    assert a["tracks"][0]["frames"][0] == [-1, 0, 0, 0, 1, -2, 3, 4]
    assert a["keyframes"] == [{"ref_id": 12, "time": 0.5}] and a["play_speed"] == 0.5
    rejected(lambda: anim(packed[:-1], 3))
    malformed = bytearray(packed)
    struct.pack_into("<i", malformed, 4, 2)
    rejected(lambda: anim(malformed, 3))
    return {"extent_overflow": "rejected", "self_parent": "rejected", "nonfinite_float": "rejected",
            "truncated_record_count": "rejected", "float_v0_defaults": "checked",
            "packed_v3_signed_scaling_and_keyframe": "checked", "truncated_animation": "rejected",
            "unsupported_animation_format": "rejected"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=Path(__file__).resolve().parents[1] / "iso_inventory.json")
    parser.add_argument("--archive", action="append", choices=["/DATA2/DEBUG.CSF", "/DATA/CHAR.ESF"])
    parser.add_argument("--character-offset", action="append", default=[], type=lambda v: int(v, 0))
    args = parser.parse_args()
    dest = Path(__file__).resolve().parent
    examples_dir = dest / "animation_examples"
    examples_dir.mkdir(exist_ok=True)
    inv = json.loads(args.inventory.read_text(encoding="utf-8-sig"))
    source = Path(inv["source"])
    before = source.stat()
    if before.st_size != inv["image_size"]:
        raise ValueError("source image size differs from inventory")
    entries = {e["path"]: e for e in inv["entries"] if not e["directory"]}
    results = []
    with source.open("rb") as iso:
        for name in args.archive or ["/DATA2/DEBUG.CSF", "/DATA/CHAR.ESF"]:
            entry = entries[name]
            if entry["offset"] < 0 or entry["size"] <= 0 or entry["offset"] + entry["size"] > before.st_size:
                raise ValueError("ISO entry outside source")
            physical = BoundedReader(iso, entry["offset"], entry["size"])
            reader, csf = physical, None
            if name.endswith(".CSF"):
                data, csf = decompress_csf(physical)
                reader = BoundedReader(io.BytesIO(data), 0, len(data))
            result = inspect_archive(reader, name, examples_dir, set(args.character_offset))
            result.update({"iso_byte_offset": entry["offset"], "stored_size": entry["size"],
                           "iso_bytes_read": physical.bytes_read, "csf": csf})
            results.append(result)
            print(name, result["decoded_counts"], "errors", len(result["decode_errors"]), flush=True)
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("source image changed during read-only analysis")
    report = {"schema_version": 1, "source": str(source), "source_size": before.st_size,
              "inventory_sha256_not_recomputed": inv.get("sha256"),
              "source_open_mode": "rb", "source_size_and_mtime_unchanged": True,
              "decoder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "basis": "Recovered SUPPORT binary pseudocode; see ANIMATION_DECODING.md for synthetic addresses",
              "scope": "All hierarchy, hierarchy-associated RefMap, playlist, animation records in selected archives; compact samples exported",
              "limits": {"max_single_payload": MAX_PAYLOAD, "max_bones": MAX_BONES,
                         "max_example_frames_per_track": MAX_EXAMPLE_FRAMES, "max_example_json_bytes": 2097152},
              "self_checks": self_check(), "archives": results,
              "not_validated": ["Original runtime equivalence", "axis/handedness/units", "quaternion interpolation",
                                "mesh skinning", "animation event semantics", "gameplay action slot names"]}
    out = dest / "animation_report.json"
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(out)
    if any(r["decode_errors"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
