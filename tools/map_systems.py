"""Rebuild the static system index for the supplied Frontiers disc.

Read-only inputs: current Frontiers link + Ghidra export, recovered SNR1
modules, and extracted/DATA2/SPELLFX.CSF. See docs/SYSTEMS.md for limits.
"""
from __future__ import annotations

import bisect
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import re
import struct

if __package__:
    from . import asset_formats as assets, character_stream as stream
else:
    import asset_formats as assets
    import character_stream as stream

ROOT = Path(__file__).resolve().parents[1]
GHIDRA = ROOT / "decompiled/Frontiers"
OUT = ROOT / "analysis"
CLIENT, SUPPORT = 0x400000, 0x800000
# SHA-256 of the two PT_LOAD file portions from the earlier CLIENT.analysis.elf.
PRIOR_SEGMENTS = {
    CLIENT: "ff257220725758bac6b81dc592c146f99af0becdb9d825cb75ee75f37f309e6e",
    SUPPORT: "da03fc4786be418963e9b72c0e1a8daf7b1e39c8b5d58fd2dd26cc0f33d49533",
}
SPELL_SHA = "e4167afcfe5ac62665d0b84b3ba2ab978bc29de7708bb3f43a11421400df00c5"


def hx(value):
    return f"0x{value:08x}"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def word(buf, offset):
    return struct.unpack_from("<I", buf, offset)[0]


class Evidence:
    """Check original relocation records and compare every linked module byte."""
    def __init__(self):
        elf = (OUT / "linked.elf").read_bytes()
        self.hashes = {"linked.elf": hashlib.sha256(elf).hexdigest()}
        meta = json.loads((OUT / "linked.json").read_bytes())
        check(self.hashes["linked.elf"] == meta["output_sha256"], "wrong link")
        ph = word(elf, 28)
        size, count = struct.unpack_from("<HH", elf, 42)
        segments = {}
        for i in range(count):
            kind, pos, va, _, n = struct.unpack_from("<5I", elf, ph + size*i)
            if kind == 1:
                segments[va] = elf[pos:pos+n]
        records = json.loads((OUT / "linked.patches.json").read_bytes())
        imports = {(r["module"], r["symbol_index"]): r for r in
                   json.loads((OUT / "linked.imports.json").read_bytes())}
        self.reloc = {}
        self.refs = defaultdict(list)
        self.images = {}
        self.definitions = {}
        self.local_count = 0
        for module in meta["modules"]:
            name = module["name"]
            if name not in ("CLIENT", "SUPPORT"):
                continue
            base = module["synthetic_base"]
            raw = (OUT / "modules" / (name + ".REL")).read_bytes()
            digest = self.hashes[name + ".REL"] = hashlib.sha256(raw).hexdigest()
            check(digest == module["input_sha256"] and raw[:4] == b"SNR1", name)
            ro, nr, so, ns = struct.unpack_from("<4I", raw, 4)
            linked = bytearray(raw)
            for offset in (4, 12, 24, 28, 32):
                struct.pack_into("<I", linked, offset, word(raw, offset) + base)
            names, symbols = [], []
            for j in range(ns):
                ptr, value, packed = struct.unpack_from("<3I", raw, so + 12*j)
                sym = raw[ptr:raw.index(b"\0", ptr)].decode("ascii")
                names.append(sym)
                if packed >> 16 == 2:
                    self.definitions[base + value] = sym
                if packed >> 16 == 1:
                    imp = imports[(name, j)]
                    check(imp["symbol"] == sym and imp["resolved"], sym)
                    value = imp["address"]
                elif packed >> 16 in (0, 2):
                    value += base
                symbols.append(value)
                struct.pack_into("<II", linked, so + 12*j, ptr + base, value)
            by_site = {p["address"]: p for p in records if p["module"] == name}
            check(len(by_site) == nr, name + " record count")
            for j in range(nr):
                offset, info, addend = struct.unpack_from("<3I", raw, ro + 12*j)
                site = base + offset
                kind, symbol = info & 255, names[info >> 8]
                patch = by_site.pop(site)
                old, new = word(raw, offset), patch["new_word"]
                check((offset, old, kind, symbol, addend) ==
                      tuple(patch[k] for k in ("source_offset", "old_word", "type", "symbol", "addend")),
                      f"relocation mismatch {site:#x}")
                struct.pack_into("<I", linked, ro + 12*j, site)
                value = (symbols[info >> 8] + addend) & 0xffffffff
                calculated = {2: value, 4: old & 0xfc000000 | value >> 2,
                              5: old & 0xffff0000 | (value + 0x8000) >> 16,
                              6: old & 0xffff0000 | value & 65535}[kind]
                check(calculated == new, f"relocation {site:#x}")
                if info >> 8 == 0:
                    self.local_count += 1
                    if kind in (2, 6):
                        self.refs[value].append(site)
                struct.pack_into("<I", linked, offset, new)
                self.reloc[site] = patch
            check(linked == segments[base], name + " linked contents")
            check(hashlib.sha256(linked).hexdigest() == PRIOR_SEGMENTS[base], name + " prior segment")
            self.images[base] = linked
        # The subsequent UTIL pass must leave these module bytes intact.
        fresh = (ROOT / "analysis/Frontiers.elf").read_bytes()
        self.hashes["Frontiers.elf"] = hashlib.sha256(fresh).hexdigest()
        size, count = struct.unpack_from("<HH", fresh, 42)
        found = set()
        for i in range(count):
            kind, pos, va, _, n = struct.unpack_from("<5I", fresh, word(fresh, 28) + size*i)
            if kind == 1 and va in self.images:
                check(self.images[va] == fresh[pos:pos+n], "different CLIENT or SUPPORT link")
                found.add(va)
        check(found == {CLIENT, SUPPORT}, "missing segments")
        with (GHIDRA / "functions.tsv").open(encoding="utf8") as f:
            self.func = {int(r["address"], 16): r for r in csv.DictReader(f, delimiter="\t")}
        self.starts = sorted(self.func)
        data = (GHIDRA / "decompiled.c").read_bytes()
        self.hashes["Frontiers/decompiled.c"] = hashlib.sha256(data).hexdigest()
        self.blocks = {int(m[1], 16): m[0] for m in re.finditer(
            r"/\* ===== ([0-9a-f]+) .*? ===== \*/.*?(?=/\* ===== |\Z)",
            data.decode("utf8").replace("\r\n", "\n"), re.S)}
        self.strings = {CLIENT + m.start(): m[1].decode("ascii") for m in re.finditer(
            rb"([ -~]{4,})\0", self.images[CLIENT]) if 0x119c00 <= m.start() < 0x14195c}

    def read(self, address):
        base = SUPPORT if address >= SUPPORT else CLIENT
        return word(self.images[base], address - base)

    def body(self, start):
        return range(start, start + int(self.func[start]["body_bytes"]), 4)

    def owner(self, site):
        start = self.starts[bisect.bisect_right(self.starts, site)-1]
        check(site in self.body(start), f"outside candidate body {site:#x}")
        return start

    def name(self, addr):
        return self.func.get(addr, {}).get("name")

    def target(self, pc):
        w = self.read(pc)
        check(w >> 26 == 3 and self.reloc[pc]["type"] == 4, f"expected JAL {pc:#x}")
        return (w & 0x03ffffff) << 2

    def calls(self, start):
        return [(pc, self.target(pc)) for pc in self.body(start)
                if pc in self.reloc and self.read(pc) >> 26 == 3]

    def callees(self, start):
        return [dest for _, dest in self.calls(start)]

    def pointer(self, pc):
        check(self.reloc[pc]["type"] == 2, f"expected pointer {pc:#x}")
        return self.read(pc)

    def pair(self, hi, lo):
        up, down = self.reloc[hi], self.reloc[lo]
        check((up["type"], down["type"]) == (5, 6) and up["addend"] == down["addend"]
              and not up["symbol"] and not down["symbol"], f"address load {hi:#x}")
        signed = ((self.read(lo) & 65535) ^ 32768) - 32768
        return ((self.read(hi) & 65535) << 16) + signed


def virtual_tables(e):
    # The first pair in these old C++ tables is a type-info function.
    # Tie method names to the base VIWnd table in SUPPORT, not to proximity.
    ref = [e.pointer(0x90c464 + 8*i) for i in range(7)]
    roles = [e.name(t) for t in ref]
    check(roles[2:] == ["VIWnd::OnDraw", "VIWnd::OnDrawSelf", "VIWnd::OnKeyUp",
                        "VIWnd::OnKeyDown", "VIWnd::OnMessage"], "VIWnd slot order")
    info = {}
    for ptr, text in e.strings.items():
        match = re.fullmatch(r"(\d+)(VI\w+)", text)
        if not match or int(match[1]) != len(match[2]):
            continue
        site, = e.refs[ptr]
        f = e.owner(site)
        check(e.reloc[site]["type"] == 6 and e.callees(f)[-1] in (0x516018, 0x516038),
              "unexpected RTTI initialization")
        info[f] = (match[2], ptr, site)
    result = []
    for f, (name, ptr, site) in info.items():
        parents = e.callees(f)[:-1]
        parent = info.get(parents[0], (e.name(parents[0]),))[0] if parents else None
        entry = dict(name=name, literal=hx(ptr), type_info=hx(f), name_use=hx(site),
                     base_candidate=parent, slots=[])
        result.append(entry)
        if not e.refs[f]:
            continue
        head, = e.refs[f]
        vt = head - 4
        entry["table"] = hx(vt)
        entry["table_uses"] = [dict(site=hx(s), function=hx(e.owner(s))) for s in e.refs[vt]]
        while head in e.reloc and e.reloc[head]["type"] == 2:
            role = None
            t = e.pointer(head)
            check(e.read(head - 4) == 0 and CLIENT <= t < 0x8e4f00, "unusual virtual entry")
            ordinal = len(entry["slots"])
            if ordinal == 0:
                role = "type_info"
            elif name.startswith("VIWnd") and ordinal < len(roles):
                role = roles[ordinal].split("::")[-1] if ordinal > 1 else "destructor"
            entry["slots"].append(dict(slot=hex(head-vt), role_candidate=role,
                                       target=hx(t), ghidra=e.name(t)))
            head += 8
        check(head <= ptr, "table overlaps name")
        if name.startswith("VIWnd"):
            check(entry["slots"][2]["target"] == hx(ref[2]), "VIWnd draw override")
    return result


def character_schema(e):
    # Recover the unreferenced six-instruction accessors from paired relocations.
    # Link labels by order only. They are not pointers read by the accessors.
    labels = [t for addr, t in e.strings.items() if 0x53d2c0 <= addr < 0x53d460]
    tables = sorted(t for t in e.refs if 0x523038 <= t <= 0x5230c8)
    check(len(labels) == len(tables) == 18, "character key tables")
    groups = {}
    for label, table in zip(labels, tables):
        lo, = e.refs[table]
        f = lo - 8
        check(e.pair(f, lo) == table, f"key accessor {f:#x}")
        words = [e.read(f + i*4) for i in range(6)]
        check(words[0] >> 16 == 0x3c02 and words[2] >> 16 == 0x2442 and
              words[1::2] == [0x42080, 0x822021, 0x8c820000] and words[4] == 0x03e00008,
              "key accessor body")
        keys = []
        while table + 4*len(keys) in e.reloc and (not keys or table + 4*len(keys) not in tables):
            keys.append(e.strings[e.pointer(table + 4*len(keys))])
        groups[label] = dict(accessor=hx(f), listed_by_ghidra=f in e.func, table=hx(table), keys=keys,
                             instructions=[hx(w) for w in words])
    for root, header, primitive, txt, raw in [(0x4f4558, 0x4f2670, 0x503c60, 0x503f20, 0x503ae0),
                                              (0x4f4658, 0x4f2838, 0x503c90, 0x503dc0, 0x503ba0)]:
        offsets = [e.read(pc) & 65535 for pc in e.body(root) if e.read(pc) >> 16 == 0x2605]
        check(offsets == [a.offset for a in stream.ARRAYS] and e.callees(root)[0] == header,
              f"array order {root:#x}")
        check(e.callees(header) == [primitive]*2 + [txt] + [primitive]*28 + [raw]*2,
              "header call sequence")
    writes, reads = e.callees(0x4f4558)[1:], e.callees(0x4f4658)[1:]
    rows = []
    for layout, w, r in zip(stream.ARRAYS + (stream.CHAT_ITEM,), writes + [0x4f5190],
                            reads + [0x4f5398], strict=True):
        row_w, row_r = e.callees(w)[-1], e.callees(r)[-1]
        key_w, key_r = e.callees(row_w)[0], e.callees(row_r)[0]
        g = groups[layout.label]
        # Some accessors follow the key writer, so use absolute distance.
        check(abs(key_w - int(g["accessor"], 16)) <= 0xd0, layout.label)
        count = len(g["keys"])
        check(e.callees(key_w) == [0x503c60]*count and e.callees(key_r) == [0x503c90]*count,
              layout.label + " key width")
        for mode, row, primitive, extra in [
                ("write", row_w, 0x503c60, {"word": [0x503ae0], "byte": [0x503ae0],
                                            "nested": [0x4f5190], "wide_strings": [0x503f98]*2}),
                ("read", row_r, 0x503c90, {"word": [0x503ba0], "byte": [0x503ba0],
                                          "nested": [0x4f5398], "wide_strings": [0x503e68]*2})]:
            check(e.callees(row)[1:] == [primitive]*(len(layout.signed)-count) + extra.get(layout.extra, []),
                  layout.label + " " + mode)
        rows.append(dict(label_inferred=layout.label, field=hex(layout.offset), stride=layout.stride,
                         signed_offsets=[hex(x) for x in layout.signed], extra=layout.extra,
                         write=hx(w), read=hx(r), write_row=hx(row_w), read_row=hx(row_r),
                         write_key=hx(key_w), read_key=hx(key_r)))
    return {"key_groups_by_inferred_name": groups, "arrays_in_order_then_nested": rows,
            "header_signed_offsets_after_string": [hex(x) for x in stream.HEADER_INTS]}


def spell_actions(e):
    packed = (ROOT / "extracted/DATA2/SPELLFX.CSF").read_bytes()
    e.hashes["DATA2/SPELLFX.CSF"] = hashlib.sha256(packed).hexdigest()
    check(e.hashes["DATA2/SPELLFX.CSF"] == SPELL_SHA, "wrong spell archive")
    data, _ = assets.expand_csf(packed)
    counts = Counter()
    records = {}
    for obj in assets.objects(data):
        if obj.kind != 0xc200:
            continue
        key = word(data, obj.offset + 24)
        check(key not in records, "duplicate spell key")
        groups = [[], [], []]
        for _, group, _, _, event, *_ in assets.spell_events(data, obj):
            groups[group].append(event)
            counts[event] += 1
        records[key] = (obj.offset, groups)
    # The dispatch subtracts 1 before the unsigned comparison and jump table.
    check(e.read(0x896a30) == 0x2463ffff and e.read(0x896a34) == 0x2c620011, "event index")
    table = e.pair(0x896a3c, 0x896a44)
    handlers = []
    for opcode in range(1, 18):
        slot = table + (opcode-1)*4
        pc = e.pointer(slot)
        target = e.target(pc)
        sym = e.definitions[target]
        check("VISpellEventDriver" in sym and sym.startswith("New"), sym)
        handlers.append(dict(opcode=opcode, slot=hx(slot), jal=hx(pc),
                             target=hx(target), symbol=sym, count=counts[opcode]))
    check(set(counts) <= set(range(1, 18)), "unknown event")
    names = e.pair(0x509740, 0x509748)
    delays = e.pair(0x509818, 0x509820)
    check(e.read(0x509738) == e.read(0x509810) == 0x2c82000c, "action index")
    actions = []
    for action in range(12):
        load = e.pointer(names + action*4)
        ptr = e.pair(load, load+8)
        check(e.target(load+4) == 0x808538, "action hash")
        text = e.strings[ptr]
        key = assets.resource_hash(text)
        start, groups = records[key]
        pc = e.pointer(delays + action*4)
        check(e.read(pc) == 0x03e00008 and e.read(pc+4) >> 16 == 0x2402, "delay stub")
        check(data.count(struct.pack("<I", key)) == 1, "nonunique byte match")
        actions.append(dict(action=action, name=text, string=hx(ptr), resource_id=hx(key),
                            delay_stub=hx(pc), interval=e.read(pc+4) & 65535,
                            expanded_object=hx(start), event_lists=groups))
    return actions, handlers, len(records)


SYSTEMS = {
    "initialization and main loop": [0x512530, 0x40ad18, 0x40b500, 0x40b718, 0x40e398, 0x413270, 0x40cd50],
    "rendering": [0x81c420, 0x49c1d8, 0x411b80, 0x87ea08, 0x81c4e8],
    "terrain and world loading": [0x41bcb0, 0x420768, 0x84db00, 0x881be8],
    "models and animation": [0x50a9c0, 0x8401d8, 0x852860, 0x84f298],
    "creature state and extrapolation": [0x50df50, 0x50e430, 0x50d9c0, 0x5084c0, 0x509540],
    "combat presentation": [0x412d20, 0x509578, 0x509728, 0x509810, 0x434560, 0x808538, 0x892670],
    "spells and abilities": [0x40c5a8, 0x859180, 0x8968f0, 0x897fa8, 0x41edb8, 0x4deff0, 0x4e0198],
    "inventory and equipment": [0x408ab0, 0x4091b8, 0x407a38, 0x407960, 0x4079c0, 0x506058, 0x50a9c0],
    "quest log": [0x4d1940, 0x4d1fc8, 0x4d2200, 0x41a628, 0x4d1df0, 0x41a6a0, 0x421598],
    "user interface": [0x8c7cc0, 0x49c1d8, 0x4ae970],
    "controller input": [0x8bce28, 0x8be390, 0x8bdf08, 0x4d1c68],
    "audio": [0x8b6d48, 0x8b7388, 0x8ba9f0],
    "progression": [0x4832a0, 0x483690, 0x4824c8, 0x484ec8],
    "networking": [0x41fcb0, 0x420290, 0x421598, 0x41c448],
    "serialization": [0x4f2670, 0x4f2838, 0x4f4370, 0x4f4558, 0x4f4658, 0x503ae0, 0x503ba0,
                      0x503c60, 0x503c90, 0x503cd8, 0x503d38, 0x503f20, 0x503f98, 0x503dc0, 0x503e68],
}


def describe(e, f):
    strings = []
    for pc in e.body(f):
        r = e.reloc.get(pc)
        if r and r["type"] == 6 and not r["symbol"] and r["module"] == "CLIENT":
            addr = CLIENT + r["addend"]
            if addr in e.strings:
                strings.append(dict(lo16=hx(pc), address=hx(addr), text=e.strings[addr]))
    return dict(name=e.name(f), body_bytes=int(e.func[f]["body_bytes"]), strings=strings,
                jal=[[hx(pc), hx(target), e.name(target)] for pc, target in e.calls(f)])


def inferred_names(e, classes, schema):
    """One conservative alias per stripped target. Keep addresses in the names."""
    guesses = defaultdict(set)
    for row in classes:
        for slot in row["slots"]:
            name = slot["role_candidate"]
            if name:
                guesses[int(slot["target"], 16)].add((row["name"] + "_" + name, "virtual slot"))
    for label, group in schema["key_groups_by_inferred_name"].items():
        guesses[int(group["accessor"], 16)].add((label.replace(".", "_") + "_key_name",
                                                 "key table and accessor"))
    for row in schema["arrays_in_order_then_nested"]:
        for key in ("write", "read", "write_row", "read_row", "write_key", "read_key"):
            guesses[int(row[key], 16)].add((row["label_inferred"] + "_" + key, "paired stream calls"))
    roles = {
        0x40ad18: "VIClient_construct", 0x40b500: "VIClient_startup",
        0x40b718: "VIClient_init_services", 0x40c5a8: "VIClient_load_world_assets",
        0x40e398: "VIClient_continue", 0x413270: "VIClient_frame", 0x40cd50: "VIClient_close",
        0x411b80: "VIClient_world_frame", 0x420768: "open_world", 0x50a9c0: "apply_actor_appearance",
        0x50df50: "VICreatureEntity_write_state", 0x50e430: "VICreatureEntity_read_state",
        0x5084c0: "extrapolate_with_collision", 0x509540: "VIAIExtrapolateFilter_test",
        0x412d20: "schedule_attack_effect", 0x509728: "attack_resource_id",
        0x509810: "attack_interval", 0x434560: "init_damage_material",
        0x41edb8: "play_effect_for_actors", 0x408ab0: "VIItemList_subtract_quantity",
        0x4091b8: "copy_item_body", 0x407a38: "copy_nested_array",
        0x407960: "release_nested_array", 0x4079c0: "allocate_nested_array",
        0x4d1fc8: "quest_adjust_selection", 0x4d2200: "quest_count_for_window",
        0x41a628: "quest_count", 0x41a6a0: "submit_quest_log_request",
        0x421598: "send_message_fb", 0x41fcb0: "dispatch_journal", 0x420290: "receive_messages",
        0x4f2670: "write_character_header", 0x4f2838: "read_character_header",
        0x4f4558: "write_character_snapshot", 0x4f4658: "read_character_snapshot",
        0x4f4370: "write_character_difference", 0x503ae0: "stream_write", 0x503ba0: "stream_read",
        0x503c60: "write_signed_varint", 0x503c90: "read_signed_varint",
        0x503cd8: "write_unsigned_varint", 0x503d38: "read_unsigned_varint",
        0x503f20: "write_string8", 0x503f98: "write_string16",
        0x503dc0: "read_string8", 0x503e68: "read_string16",
    }
    for addr, label in roles.items():
        guesses[addr].add((label, "behavior or call path"))
    result = {}
    for addr, candidates in sorted(guesses.items()):
        if len(candidates) != 1 or e.name(addr) not in (None, f"FUN_{addr:08x}"):
            continue
        (label, reason), = candidates
        result[addr] = (f"guess_{label}_{addr:08x}", reason)
    return result


def main():
    e = Evidence()
    classes = virtual_tables(e)
    schema = character_schema(e)
    actions, dispatch, effects = spell_actions(e)
    selected = {f for roots in SYSTEMS.values() for f in roots}
    for row in schema["arrays_in_order_then_nested"]:
        selected.update(int(v, 16) for k, v in row.items() if k.startswith(("write", "read")))
    focus = ROOT / "decompiled/systems_focus.c"
    focus.parent.mkdir(exist_ok=True)
    aliases = inferred_names(e, classes, schema)
    with (OUT / "systems_names.tsv").open("w", encoding="utf8", newline="") as out:
        tsv = csv.writer(out, delimiter="\t", lineterminator="\n")
        tsv.writerow(["address", "ghidra", "inferred_alias", "basis"])
        for f, (alias, basis) in aliases.items():
            tsv.writerow([hx(f), e.name(f), alias, basis])
    text = "".join(e.blocks[f] for f in sorted(selected))
    text = re.sub(r"\bFUN_([0-9a-f]{8})\b",
                  lambda m: aliases.get(int(m[1], 16), (m[0],))[0], text)
    focus.write_text("/* Ghidra analysis pseudocode at synthetic addresses. Names beginning with\n"
                     "   guess_ are analyst inferences. See analysis/systems_names.tsv. */\n\n" + text,
                     encoding="utf8", newline="\n")
    summary = dict(systems=len(SYSTEMS), selected_bodies=len(selected),
                   linked_bytes=sum(map(len, e.images.values())), relocations=len(e.reloc),
                   local_recalculated=e.local_count, type_names=len(classes),
                   window_tables=sum(c["name"].startswith("VIWnd") for c in classes),
                   tables=sum("table" in c for c in classes), slots=sum(len(c["slots"]) for c in classes),
                   inferred_aliases=len(aliases), key_accessors=len(schema["key_groups_by_inferred_name"]),
                   distinct_action_resources=len({a["resource_id"] for a in actions}),
                   effects=effects, events=sum(h["count"] for h in dispatch))
    report = dict(limits="Static evidence, not a runtime trace. All module addresses are synthetic. "
                         "Body sizes are treated as contiguous for selected JAL and LO16 searches. "
                         "Array labels and method roles are inferred. See docs/SYSTEMS.md.",
                  summary=summary, hashes=e.hashes, class_tables=classes, character_stream=schema,
                  attack_actions=actions, spell_dispatch=dispatch,
                  roots={k: [hx(f) for f in group] for k, group in SYSTEMS.items()},
                  bodies={hx(f): describe(e, f) for f in sorted(selected)})
    (OUT / "systems.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n")
    with (OUT / "systems_classes.tsv").open("w", encoding="utf8", newline="") as out:
        tsv = csv.writer(out, delimiter="\t", lineterminator="\n")
        tsv.writerow(["class", "base_candidate", "name_address", "vtable", "offset",
                      "role_candidate", "target", "previous_name"])
        for c in classes:
            for slot in c["slots"]:
                tsv.writerow([c["name"], c["base_candidate"], c["literal"], c["table"],
                              slot["slot"], slot["role_candidate"], slot["target"], slot["ghidra"]])
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
