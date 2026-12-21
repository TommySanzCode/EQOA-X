"""Read verified CLIENT evidence and index ownership and stream reachability."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import struct

if __package__:
    from . import character_stream as cs
    from .map_systems import CLIENT, OUT, Evidence, check, hx, word
else:
    import character_stream as cs
    from map_systems import CLIENT, OUT, Evidence, check, hx, word

ROOTS = (0x4f4370, 0x4f4558, 0x4f4658)


def reachability(e):
    """Look beyond module-local relocations. Keep raw code hits as candidates."""
    meta = json.loads((OUT / "linked.json").read_bytes())
    bases = {m["name"]: m["synthetic_base"] for m in meta["modules"]}
    images = (OUT / "Frontiers.elf").read_bytes()
    ph, = struct.unpack_from("<I", images, 28)
    stride, count = struct.unpack_from("<HH", images, 42)
    segments = {}
    for i in range(count):
        kind, pos, va, _, n = struct.unpack_from("<5I", images, ph + stride*i)
        if kind == 1:
            segments[va] = images[pos:pos+n]
    check(len(segments) == len(bases), "unexpected PT_LOAD segments")
    imports = json.loads((OUT / "linked.imports.json").read_bytes())
    exports = json.loads((OUT / "linked.symbols.json").read_bytes())
    patches = json.loads((OUT / "linked.patches.json").read_bytes())
    check(meta["unresolved_relocations"] == 0 and len(patches) == meta["applied_relocations"],
          "link incomplete")
    symbols = {(r["module"], r["symbol"]): r["address"] for r in imports if r["resolved"]}
    xrefs = defaultdict(list)
    for r in patches:
        base = symbols[(r["module"], r["symbol"])] if r["symbol"] else bases[r["module"]]
        target = (base + r["addend"]) & 0xffffffff
        xrefs[target].append(r["address"])

    ranges = {root: e.body(root) for root in ROOTS}
    owners = {pc: root for root, body in ranges.items() for pc in body}
    hits, pointers, relocation_sites = [], [], []
    table, nrecords = struct.unpack_from("<II", e.images[CLIENT], 4)
    scanned = 0
    for va, buf in segments.items():
        for off in range(0, len(buf)-3, 4):
            a, w = va+off, word(buf, off)
            op = w >> 26
            scanned += 1
            if w in owners:
                # SNR1 keeps the address of each patched instruction as
                # the first word of its relocation record in the linked image.
                if (table <= a < table + 12*nrecords and (a-table) % 12 == 0
                        and w in e.reloc and e.reloc[w]["type"] == 4):
                    relocation_sites.append(w)
                else:
                    pointers.append([hx(a), hx(w)])
            if op in (2, 3):
                target = ((a+4) & 0xf0000000) | ((w & 0x3ffffff) << 2)
            elif (op in (4, 5, 6, 7, 20, 21, 22, 23) or
                  (op == 1 and (w >> 16 & 31) in (0, 1, 2, 3, 16, 17, 18, 19)) or
                  (op in (16, 17, 18) and (w >> 21 & 31) == 8)):
                target = a+4+4*(((w & 65535) ^ 32768) - 32768)
            else:
                continue
            if target in owners and owners.get(a) != owners[target]:
                hits.append([hx(a), hx(target), hx(w)])
    preceding = {}
    for root in ROOTS:
        ret = root - (12 if e.read(root-4) == 0 else 8)
        check(e.read(ret) == 0x03e00008, "check preceding jr ra")
        preceding[hx(root)] = hx(ret)
    return {
        "primary_entry": hx(meta["entry_address"]),
        "segments": len(segments), "aligned_words": scanned,
        "client_exports": [r["original_name"] for r in exports if r["module"] == "CLIENT"],
        "imports_from_client": [r["module"] + "/" + r["symbol"]
                                for r in imports if r["provider"] == "CLIENT"],
        "relocations_checked": len(patches),
        "body_bytes": {hx(root): len(body)*4 for root, body in ranges.items()},
        "preceding_jr_ra": preceding,
        "relocations_into_bodies": [[hx(a), hx(t)] for t, sites in xrefs.items()
                                    if any(root <= t < body.stop for root, body in ranges.items())
                                    for a in sites],
        "raw_aligned_pointers": pointers,
        "relocation_site_fields": {hx(root): sum(owners[pc] == root for pc in relocation_sites)
                                   for root in ROOTS},
        "raw_external_branch_or_jump_candidates": hits,
        "limits": "Static linked inputs only. Computed addresses, runtime overlays, other revisions and dynamic execution remain open.",
    }


def report(e):
    check(e.callees(0x407a38) == [0x407960, 0x4079c0], "array assignment")
    check(e.callees(0x44e3f8) == e.callees(0x407a38), "Mods.Init")
    check(e.callees(0x407960) == [0x406de8, 0x515e90], "array cleanup")
    check(e.callees(0x4079c0) == [0x515f08], "array allocation")
    check(0x44e3f8 in e.callees(0x506058) and 0x407a38 in e.callees(0x4091b8),
          "nested array cross references")
    rows = []
    readers = e.callees(0x4f4658)[1:] + [0x4f5398]
    for layout, reader in zip((*cs.ARRAYS, cs.CHAT_ITEM), readers, strict=True):
        read_count, init, diagnostic, row = e.callees(reader)
        check((read_count, diagnostic) == (0x503c90, 0x8003c8), "reader shape")
        release, allocate = e.callees(init)
        destroy, delete = e.callees(release)
        check(delete == 0x515e90 and e.callees(allocate)[0] == 0x515f08, "heap pair")
        rows.append({"inferred_name": layout.label, "offset_in_parent": hex(layout.offset),
                     "stride": layout.stride, "read_array": hx(reader), "init": hx(init),
                     "release": hx(release), "destroy_rows": hx(destroy),
                     "allocate": hx(allocate), "read_row": hx(row)})
    return {"verified_inputs_sha256": e.hashes,
            "assignment": {"producer_assert": e.strings[0x53e258], "file": e.strings[0x53e280],
                           "producer": hx(0x506058), "init": hx(0x44e3f8),
                           "assign": hx(0x407a38), "release": hx(0x407960),
                           "allocate": hx(0x4079c0), "stride": 8},
            "assertion": [e.strings[0x53d6d8], e.strings[0x53d6e8], 71],
            "reader_ownership": rows, "reachability": reachability(e)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="create or compare the evidence report")
    args = parser.parse_args()
    data = report(Evidence())
    if args.write:
        path = OUT / "inventory_ownership.json"
        raw = (json.dumps(data, indent=2) + "\n").encode()
        if path.exists():
            check(path.read_bytes() == raw, "preserving a different existing report")
        else:
            with path.open("xb") as f:
                f.write(raw)
    print(json.dumps(data["reachability"], indent=2))


if __name__ == "__main__":
    main()
