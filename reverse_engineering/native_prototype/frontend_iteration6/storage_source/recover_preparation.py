"""Pin SUPPORT preparation/async contracts without executing or modifying the game."""
import hashlib
import importlib.util
import json
import re
import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXPECTED_SUPPORT = "8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5"
ADDRESSES = [
    0x8034e0, 0x8034f0, 0x803518, 0x803528, 0x803550, 0x8035c8,
    0x8036f8, 0x803738, 0x803858, 0x803be8, 0x803c70, 0x803dd8,
    0x804000, 0x804108, 0x804130, 0x8042d0, 0x804398, 0x804450,
    0x804528, 0x8045e0, 0x805440, 0x805680, 0x8057b0, 0x805830, 0x805920,
]
STRINGS = {
    0x905de8: "/%s", 0x905e50: "/%s/icon.sys", 0x905e60: "/%s/%s",
    0x905e68: "12345678", 0x905e78: "%s", 0x905e80: "/%s/*",
    0x905e88: "pad.dat", 0x906010: "static.ico",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    spec = importlib.util.spec_from_file_location(
        "existing_elf", ROOT / "native_prototype/frontend_runtime/options_source/recover_defaults.py")
    elf_tools = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(elf_tools)
    paths = ["game_modules/CLIENT.analysis.elf", "module_research/recovered_AUT/SUPPORT.REL",
             "decompiled/client_engine/decompiled.c", "game_modules/CLIENT.analysis.patches.json",
             "decompiled/client_engine/functions.tsv", "extracted/SLUS_207.44"]
    source = {p: (ROOT / p).read_bytes() for p in paths}
    elf, support = source[paths[0]], source[paths[1]]
    assert sha(support) == EXPECTED_SUPPORT
    segments = elf_tools.loads(elf)
    patches = {(p["module"], p["source_offset"]): p for p in json.loads(source[paths[3]])}
    text = source[paths[2]].decode().replace("\r\n", "\n")
    heads = list(re.finditer(r"/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/", text))
    bodies = {int(m[1], 16): text[m.start(): heads[i + 1].start() if i + 1 < len(heads) else len(text)]
              for i, m in enumerate(heads)}
    entries = [line.split("\t") for line in source[paths[4]].decode().splitlines()[1:]]
    sizes = {int(c[0], 16): int(c[2]) for c in entries}
    names = {int(m[1], 16): m[2] for m in heads}
    records = []
    for address in ADDRESSES:
        size = sizes[address]
        assert size % 4 == 0
        offset = address - 0x800000
        original = support[offset:offset + size]
        assert len(original) == size
        _, normalized = elf_tools.at_va(elf, segments, address, size)
        relocations = []
        for i in range(0, size, 4):
            old_word = struct.unpack_from("<I", original, i)[0]
            patch = patches.get(("SUPPORT", offset + i))
            expected = old_word
            if patch:
                assert patch["old_word"] == old_word
                expected = patch["new_word"]
                relocations.append(patch)
            assert struct.unpack_from("<I", normalized, i)[0] == expected
        (HERE / f"{address:08x}.original_mips.bin").write_bytes(original)
        (HERE / f"{address:08x}.c").write_text(bodies[address], encoding="utf-8")
        records.append({"address": hex(address), "name": names[address], "source_offset": hex(offset),
                        "bytes": size, "sha256": sha(original), "relocations": relocations})

    strings = []
    for address, expected in STRINGS.items():
        offset = address - 0x800000
        original = support[offset:offset + len(expected) + 1]
        _, normalized = elf_tools.at_va(elf, segments, address, len(original))
        assert original == normalized == expected.encode("ascii") + b"\0"
        strings.append({"address": hex(address), "source_offset": hex(offset), "text": expected,
                        "bytes_hex": original.hex()})

    boot = source[paths[5]]
    frontiers_id = b"BASLUS-20744EQONLINE\0"
    frontiers_title = b"EverQuest Online\nAdv. Frontiers\0"
    assert boot.count(frontiers_id) == 1 and boot.count(frontiers_title) == 1
    main_body = bodies[0x100200]
    assert "VIMemCardSetProductId" in main_body and "VIMemCardSetProductTitle" in main_body
    (HERE / "00100200_frontiers_main.c").write_text(main_body, encoding="utf-8")
    icon_offset, icon_size = 0xe4f38, 0x17898
    icon = support[icon_offset:icon_offset + icon_size]
    assert len(icon) == icon_size
    (HERE / "original_static.ico.bin").write_bytes(icon)

    # The decompiler omitted the argument at AsyncIdle's sceMcFlush call.
    # Verify the raw register-flow facts rather than inferring a no-argument API.
    flow = {0x804068: 0x8c44f590, 0x80406c: 0x1086001f,
            0x804078: 0x8c43f58c, 0x80407c: 0x50600009,
            0x804084: 0x0c045206, 0x804088: 0x00000000}
    # JAL's address is relocated in CLIENT; pin original opcode class and recover target.
    checked_flow = []
    for address, expected in flow.items():
        _, data = elf_tools.at_va(elf, segments, address, 4)
        word = struct.unpack("<I", data)[0]
        if address == 0x804084:
            assert word >> 26 == 3
            assert ((word & 0x3ffffff) << 2) == 0x114818
        else:
            assert word == expected, (hex(address), hex(word), hex(expected))
        checked_flow.append({"address": hex(address), "normalized_word": hex(word)})

    objdump = Path("C:/msys64/mingw64/bin/llvm-objdump.exe")
    if objdump.exists():
        disasm = subprocess.run([str(objdump), "--triple=mipsel", "-d", "--start-address=0x804000",
                                 "--stop-address=0x804108", str(ROOT / paths[0])],
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
        (HERE / "00804000.disassembly.txt").write_text(disasm.stdout, encoding="utf-8")

    report = {
        "inputs": {p: sha(b) for p, b in source.items()}, "functions": records,
        "words_checked": sum(r["bytes"] // 4 for r in records),
        "relocations_checked": sum(len(r["relocations"]) for r in records),
        "mismatches": 0, "strings": strings,
        "frontiers": {"product_id": frontiers_id[:-1].decode(), "id_boot_offset": hex(boot.index(frontiers_id)),
                      "title": frontiers_title[:-1].decode(), "title_boot_offset": hex(boot.index(frontiers_title)),
                      "setter_caller": "0x100200"},
        "icon": {"source_offset": hex(icon_offset), "bytes": icon_size, "sha256": sha(icon)},
        "async_flush_argument_register_flow": checked_flow,
        "original_executed": False, "storage_operations_executed": False,
        "scope": "Source ranges, relocations, strings and bounded integer register flow only. Generic MIPS disassembly does not decode every R5900 instruction.",
    }
    (HERE / "source_evidence.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ["words_checked", "relocations_checked", "mismatches", "original_executed", "storage_operations_executed"]}))


if __name__ == "__main__":
    main()
