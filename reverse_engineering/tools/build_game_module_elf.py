"""Build a non-runnable, static-analysis ELF from recovered SNR1 modules.

All inputs remain unchanged. The original boot ELF and explicitly supplied
providers are included so resolved references point at actual retained bytes.
The primary module requires an explicit exclusive text-end offset. Providers
without a text boundary use an untyped, non-executable image section.

Example (run from the workspace):
  python reverse_engineering/tools/build_game_module_elf.py \
    --module reverse_engineering/module_research/CLIENT.recovered.REL \
    --name CLIENT --base 0x400000 --text-end 0x119c00 \
    --text-end-note "Inferred from final tailcall, zero padding and data boundary" \
    --out reverse_engineering/game_modules/CLIENT.analysis.elf

Add providers with four arguments per occurrence:
  --provider SUPPORT 0x800000 path/to/SUPPORT.recovered.REL -
The last argument is an explicit exclusive text end, or '-' for untyped bytes.
Multiple differing exports of the same name/hash remain ambiguous unless an
explicit --prefer MODULE order selects one. Unresolved relocations are retained
unchanged and individually recorded; no fake code or import addresses are made.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "module_research"))
from inspect_snr import inspect_snr


def number(value):
    return int(value, 0)


def word(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def putword(data, offset, value):
    struct.pack_into("<I", data, offset, value & 0xffffffff)


def align(value, boundary=0x1000):
    return (value + boundary - 1) & -boundary


def patch_word(old, kind, value):
    """Literal operations recovered at boot address 0x001156d8."""
    value &= 0xffffffff
    if kind in (4, 5, 6) and old & 0xfc00003f == 13:
        raise ValueError("Loader rejects relocation of a BREAK instruction")
    if kind == 2:
        return value
    if kind == 4:
        return old & 0xfc000000 | value >> 2 & 0x03ffffff
    if kind == 5:
        return old & 0xffff0000 | ((value + 0x8000) >> 16) & 0xffff
    if kind == 6:
        return old & 0xffff0000 | value & 0xffff
    raise ValueError(f"Unsupported relocation type {kind}; do not guess its behavior")


def read_module(name, path, base, text_end=None, boot=False):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
        raise ValueError(f"Invalid module name {name!r}")
    path = Path(path).resolve()
    original = path.read_bytes()
    summary, symbols, relocations = inspect_snr(path)
    unknown = [s for s in symbols if s["kind"] == "unknown"]
    if unknown:
        raise ValueError(f"{name}: unsupported SNR symbol kinds: {unknown[:3]}")
    info = dict(name=name, path=path, original=original, data=bytearray(original),
                summary=summary, symbols=symbols, relocations=relocations,
                base=base, text_end=text_end, boot=boot, values={})
    if boot:
        po = word(original, 28)
        pe, pn = struct.unpack_from("<HH", original, 42)
        loads = [struct.unpack_from("<8I", original, po + i * pe) for i in range(pn)]
        loads = [p for p in loads if p[0] == 1]
        if len(loads) != 1:
            raise ValueError("Expected one original boot PT_LOAD")
        p = loads[0]
        info.update(start=p[2], end=p[2] + p[5], source_offset=p[1],
                    filesz=p[4], memsz=p[5], flags=p[6])
    else:
        if base < 0x10000 or base % 0x1000 or base + len(original) > 0x10000000:
            raise ValueError("Synthetic module bases must be page-aligned in one low MIPS jump region")
        if text_end is not None and not 0x100 < text_end <= len(original):
            raise ValueError(f"{name}: text end is outside the retained image")
        if text_end is not None and text_end % 4:
            raise ValueError(f"{name}: text end must be instruction aligned")
        info.update(start=base, end=base + len(original), source_offset=0,
                    filesz=len(original), memsz=len(original), flags=7 if text_end else 6)
    return info


def source_offset(module, address):
    if module["boot"]:
        offset = address - module["start"] + module["source_offset"]
    else:
        offset = address
    if offset < 0 or offset + 4 > len(module["data"]):
        raise ValueError(f"{module['name']}: relocation target outside source bytes")
    return offset


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--module", type=Path, required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--base", type=number, default=0x400000)
    ap.add_argument("--text-end", type=number, required=True)
    ap.add_argument("--text-end-note", default="Caller-supplied analysis boundary; not an original section header")
    ap.add_argument("--boot", type=Path, default=Path("reverse_engineering/extracted/SLUS_207.44"))
    ap.add_argument("--provider", nargs=4, action="append", default=[], metavar=("NAME", "BASE", "PATH", "TEXT_END_OR_DASH"))
    ap.add_argument("--prefer", action="append", default=[], metavar="MODULE")
    ap.add_argument("--entry-symbol", help="Primary module's named export to use as an analysis entry point")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    modules = [read_module("BOOT", args.boot, 0, boot=True),
               read_module(args.name, args.module, args.base, args.text_end)]
    for name, base, path, end in args.provider:
        modules.append(read_module(name, path, number(base), None if end == "-" else number(end)))
    names = [m["name"] for m in modules]
    if len(set(names)) != len(names) or any(n not in names for n in args.prefer):
        raise ValueError("Module names must be unique; --prefer must name a supplied module")
    for i, left in enumerate(modules):
        for right in modules[i + 1:]:
            if left["start"] < right["end"] and right["start"] < left["end"]:
                raise ValueError(f"Synthetic address ranges overlap: {left['name']} and {right['name']}")
    output = args.out.resolve()
    if output in [m["path"] for m in modules]:
        raise ValueError("Output may not overwrite an input")
    exports = collections.defaultdict(list)
    for m in modules:
        for s in m["symbols"]:
            if s["kind"] in ("definition", "absolute"):
                address = s["value"] + (m["base"] if s["kind"] == "definition" else 0)
                exports[(s["name"], s["hash16"])].append(dict(module=m["name"], address=address, symbol=s))

    def resolve(s):
        candidates = exports.get((s["name"], s["hash16"]), [])
        if len({c["address"] for c in candidates}) == 1:
            return candidates[0], None
        for preferred in args.prefer:
            chosen = [c for c in candidates if c["module"] == preferred]
            if len({c["address"] for c in chosen}) == 1:
                return chosen[0], None
        return None, "ambiguous providers" if candidates else "no matching name/hash export"

    import_records, patch_records, unresolved_relocations = [], [], []
    import_status = {}
    for m in modules:
        for s in m["symbols"]:
            if s["kind"] == "import":
                chosen, reason = resolve(s)
                value = chosen["address"] if chosen else None
                record = dict(module=m["name"], symbol=s["name"], symbol_index=s["index"],
                              hash16=s["hash16"], resolved=value is not None,
                              address=value, provider=chosen["module"] if chosen else None, reason=reason)
                if not chosen:
                    record["candidates"] = [{"module": c["module"], "address": c["address"]}
                                             for c in exports.get((s["name"], s["hash16"]), [])]
                import_records.append(record)
                import_status[(m["name"], s["index"])] = record
            elif s["kind"] in ("definition", "null"):
                value = s["value"] + m["base"]
            else:
                value = s["value"]
            m["values"][s["index"]] = None if value is None else value & 0xffffffff
        for r in m["relocations"]:
            sym = m["symbols"][r["symbol_index"]]
            # The boot ELF's local references are already linked; only bind its imports.
            if m["boot"] and sym["kind"] != "import":
                continue
            offset = source_offset(m, r["target"])
            old = word(m["data"], offset)
            value = m["values"][r["symbol_index"]]
            address = r["target"] + (0 if m["boot"] else m["base"])
            record = dict(module=m["name"], address=address, source_offset=offset,
                          type=r["type"], symbol=r["symbol_name"], addend=r["addend_candidate"], old_word=old)
            if value is None:
                record["reason"] = import_status[(m["name"], sym["index"])]["reason"]
                unresolved_relocations.append(record)
                continue
            new = patch_word(old, r["type"], value + r["addend_candidate"])
            putword(m["data"], offset, new)
            record["new_word"] = new
            patch_records.append(record)

        if not m["boot"]:
            # Keep SNR pointer metadata consistent, including the optional pointer table.
            original = m["original"]
            for offset in (4, 12, 20, 24, 28, 32):
                if word(original, offset):
                    putword(m["data"], offset, word(original, offset) + m["base"])
            ptr_table, ptr_count = word(original, 32), word(original, 36)
            for i in range(ptr_count):
                offset = ptr_table + i * 4
                value = word(original, offset)
                if value:
                    putword(m["data"], offset, value + m["base"])
            for r in m["relocations"]:
                putword(m["data"], m["summary"]["relocation_table_file_offset"] + r["index"] * 12,
                        r["target"] + m["base"])
        for s in m["symbols"]:
            offset = m["summary"]["symbol_table_file_offset"] + s["index"] * 12
            if not m["boot"]:
                putword(m["data"], offset, s["name_pointer"] + m["base"])
            value = m["values"][s["index"]]
            if value is not None:
                putword(m["data"], offset + 4, value)

    primary = modules[1]
    entries = [s for s in primary["symbols"] if s["kind"] == "definition"
               and 0x100 <= s["value"] < args.text_end
               and (not args.entry_symbol or s["name"] == args.entry_symbol)]
    if len(entries) != 1:
        raise ValueError("Specify --entry-symbol to select exactly one exported primary entry in the text range")
    entry = args.base + entries[0]["value"]
    elf = bytearray(0x1000)
    sections = [dict(name="", type=0, flags=0, address=0, offset=0, size=0, link=0, info=0, align=0, entsize=0)]
    phdrs = []

    def section(name, typ, flags, address, offset, size, alignment=4, link=0, info=0, entsize=0):
        sections.append(dict(name=name, type=typ, flags=flags, address=address, offset=offset,
                             size=size, link=link, info=info, align=alignment, entsize=entsize))
        return len(sections) - 1

    for m in modules:
        elf.extend(b"\0" * (align(len(elf)) - len(elf)))
        image_offset = len(elf)
        source = m["source_offset"]
        elf.extend(m["data"][source:source + m["filesz"]])
        phdrs.append((1, image_offset, m["start"], m["start"], m["filesz"], m["memsz"], m["flags"], 0x1000))
        m["output_offset"] = image_offset
        prefix = "." + m["name"].lower()
        if m["boot"]:
            original = m["original"]
            so = word(original, 32)
            se, sn, si = struct.unpack_from("<HHH", original, 46)
            ss = [struct.unpack_from("<10I", original, so + i * se) for i in range(sn)]
            ns = ss[si]
            strings = original[ns[4]:ns[4] + ns[5]]
            for s in ss:
                if s[2] & 2:
                    name = strings[s[0]:strings.index(0, s[0])].decode("ascii")
                    section(prefix + name, s[1], s[2], s[3], image_offset + s[3] - m["start"], s[5], s[8], entsize=s[9])
        elif m["text_end"] is None:
            section(prefix + ".image", 1, 3, m["base"], image_offset, m["filesz"], 64)
        else:
            end = m["text_end"]
            section(prefix + ".header", 1, 3, m["base"], image_offset, 0x100, 64)
            section(prefix + ".text", 1, 6, m["base"] + 0x100, image_offset + 0x100, end - 0x100, 4)
            section(prefix + ".data", 1, 3, m["base"] + end, image_offset + end, m["filesz"] - end, 4)

    strings = bytearray(b"\0")
    symtab = bytearray(16)
    symbol_map, used_names = [], {}

    def elf_symbol(name, value, shindex, typ, module, original_name, status):
        candidate = name
        if name in used_names and used_names[name] != (value, shindex):
            candidate = module + "__" + name
        if candidate in used_names and used_names[candidate] == (value, shindex):
            return
        used_names[candidate] = (value, shindex)
        at = len(strings)
        strings.extend(candidate.encode("ascii") + b"\0")
        symtab.extend(struct.pack("<IIIBBH", at, value, 0, 0x10 | typ, 0, shindex))
        symbol_map.append(dict(module=module, original_name=original_name, elf_name=candidate,
                               address=value, section_index=shindex, elf_type=typ, status=status))

    for m in modules:
        for s in m["symbols"]:
            if s["kind"] not in ("definition", "absolute"):
                continue
            value = m["values"][s["index"]]
            index, typ = 0xfff1, 0
            if s["kind"] != "absolute":
                for i, sec in enumerate(sections[1:], 1):
                    if sec["flags"] & 2 and sec["address"] <= value < sec["address"] + sec["size"]:
                        index = i
                        typ = 2 if sec["flags"] & 4 else 0
                        break
            elf_symbol(s["name"], value, index, typ, m["name"], s["name"], "export")
    for imp in import_records:
        if not imp["resolved"]:
            elf_symbol(imp["symbol"], 0, 0, 0, imp["module"], imp["symbol"], "unresolved import; references unchanged")
    elf.extend(b"\0" * (align(len(elf), 16) - len(elf)))
    at = len(elf)
    elf.extend(strings)
    strindex = section(".strtab", 3, 0, 0, at, len(strings), 1)
    elf.extend(b"\0" * (align(len(elf), 16) - len(elf)))
    at = len(elf)
    elf.extend(symtab)
    section(".symtab", 2, 0, 0, at, len(symtab), 4, strindex, 1, 16)
    shstrings = bytearray(b"\0")
    shnames = {}
    for name in [s["name"] for s in sections[1:]] + [".shstrtab"]:
        shnames[name] = len(shstrings)
        shstrings.extend(name.encode("ascii") + b"\0")
    at = len(elf)
    elf.extend(shstrings)
    shstrindex = section(".shstrtab", 3, 0, 0, at, len(shstrings), 1)
    elf.extend(b"\0" * (align(len(elf), 16) - len(elf)))
    shoff = len(elf)
    for sec in sections:
        elf.extend(struct.pack("<10I", shnames.get(sec["name"], 0), *[sec[k] for k in
                   ("type", "flags", "address", "offset", "size", "link", "info", "align", "entsize")]))
    ident = b"\x7fELF\x01\x01\x01" + b"\0" * 9
    elf[:52] = struct.pack("<16sHHIIIIIHHHHHH", ident, 2, 8, 1, entry, 52, shoff,
                          word(modules[0]["original"], 36), 52, 32, len(phdrs), 40, len(sections), shstrindex)
    if 52 + len(phdrs) * 32 > 0x1000:
        raise ValueError("Too many segments for reserved ELF header area")
    for i, p in enumerate(phdrs):
        struct.pack_into("<8I", elf, 52 + i * 32, *p)
    # Verify serialized patches and preserved unresolved reference words independently of section layout.
    by_name = {m["name"]: m for m in modules}
    for record in patch_records + unresolved_relocations:
        m = by_name[record["module"]]
        offset = m["output_offset"] + record["source_offset"] - m["source_offset"]
        expected = record.get("new_word", record["old_word"])
        if word(elf, offset) != expected:
            raise ValueError(f"Serialized relocation verification failed: {record}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(elf)
    report = dict(purpose="STATIC ANALYSIS ONLY; not a runnable or runtime-verified executable",
                  output=str(output), output_sha256=hashlib.sha256(elf).hexdigest(), output_size=len(elf),
                  primary=args.name, entry_symbol=entries[0]["name"], entry_address=entry,
                  primary_text_end=args.text_end, primary_text_end_note=args.text_end_note,
                  preference_order=args.prefer, modules=[],
                  applied_relocations=len(patch_records), unresolved_relocations=len(unresolved_relocations),
                  imports_total=len(import_records), imports_resolved=sum(i["resolved"] for i in import_records),
                  primary_imports_total=sum(i["module"] == args.name for i in import_records),
                  primary_imports_resolved=sum(i["module"] == args.name and i["resolved"] for i in import_records),
                  limits=["Synthetic bases and caller-supplied section boundaries; all source image bytes retained.",
                          "No constructors, module lifecycle, hardware, or game code executed.",
                          "Missing/ambiguous import relocation words remain original placeholders, not valid resolved targets.",
                          "Undefined ELF import symbols are names only; there are no fabricated code stubs or runtime values.",
                          "Text-range exported symbols are function candidates; zero sizes do not recover original types.",
                          "Providers with '-' text ends retain untyped bytes, which may require later function classification."])
    for m in modules:
        if m["path"].read_bytes() != m["original"]:
            raise ValueError(f"Input changed during build: {m['path']}")
        report["modules"].append(dict(name=m["name"], input=str(m["path"]),
            input_sha256=hashlib.sha256(m["original"]).hexdigest(), synthetic_base=m["base"],
            mapped_start=m["start"], mapped_end=m["end"], bytes=m["filesz"], text_end=m["text_end"]))
    for suffix, obj in [(".json", report), (".symbols.json", symbol_map), (".imports.json", import_records),
                        (".patches.json", patch_records), (".unresolved.json", unresolved_relocations)]:
        output.with_suffix(suffix).write_text(json.dumps(obj, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
