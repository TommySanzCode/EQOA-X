"""Bounded, read-only decoder for SUPPORT.REL's observed raster DMA/VIF upload.

This is a deliberately narrow DMA RET + zero NOP/MPG parser, not a PS2 emulator
or VU instruction disassembler. Only this directory receives generated files.
Python standard library only; run with --self-test for malformed-input checks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct


HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
SUPPORT = RESEARCH / "module_research/recovered_AUT/SUPPORT.REL"
SYMBOLS = RESEARCH / "game_modules/SUPPORT.REL.symbols.json"
RELOCATIONS = RESEARCH / "game_modules/SUPPORT.REL.relocations.json"
EXPECTED_SUPPORT_SHA256 = "8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5"
SUPPORT_SYNTHETIC_BASE = 0x800000
VU1_INSTRUCTION_CAPACITY = 0x800
MAX_MODULE_BYTES = 4 * 1024 * 1024
MAX_UPLOAD_BYTES = 64 * 1024

# Manually transcribed from FUN_00828758, the recovered C's initialization branch.
# These are entry labels, not recovered microprogram function boundaries.
ENTRY_INDICES = {
    "RMaterialOffset": 0x16,
    "RFanOffset": 0x1A,
    "RStripOffset": 0x13D,
    "RStrip2Offset": 0x1AD,
    "RStrip3Offset": 0x225,
    "RStrip4Offset": 0x29C,
    "RStrip5Offset": 0x327,
    "RStrip6Offset": 0x39C,
}


class DecodeError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise DecodeError(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def h(value: int) -> str:
    return f"0x{value:08X}"


def checked_slice(data: bytes, offset: int, count: int, label: str) -> bytes:
    require(offset >= 0 and count >= 0 and offset + count <= len(data),
            f"{label}: range [{offset:#x}, {offset + count:#x}) outside {len(data):#x} bytes")
    return data[offset:offset + count]


def read_bounded(path: Path, maximum: int) -> bytes:
    require(path.stat().st_size <= maximum, f"{path.name}: exceeds size cap {maximum}")
    with path.open("rb") as source:
        data = source.read(maximum + 1)
    require(len(data) <= maximum, f"{path.name}: changed beyond size cap during read")
    return data


def parse_upload(data: bytes, offset: int) -> tuple[dict, bytes]:
    """Parse one observed-profile RET tag and reconstruct its contiguous MPG image.

    Rejects valid-but-unobserved hardware forms (other DMA tags/opcodes, IRQ,
    NOP ignored fields, MPG address aliasing/wrap, overlaps or unloaded gaps).
    Nothing is executed and microinstruction bitfields are not interpreted.
    """
    require(offset % 16 == 0, "DMA tag is not quadword aligned")
    raw_tag = checked_slice(data, offset, 16, "DMA tag")
    low, high = struct.unpack("<QQ", raw_tag)
    qwc = low & 0xFFFF
    reserved = (low >> 16) & 0x3FF
    pce, tag_id, irq = (low >> 26) & 3, (low >> 28) & 7, (low >> 31) & 1
    address, spr = (low >> 32) & 0x7FFFFFFF, (low >> 63) & 1
    require(tag_id == 6, "expected observed DMA RET tag (ID 6)")
    require((reserved, pce, irq, address, spr, high) == (0, 0, 0, 0, 0, 0),
            "nonzero DMA tag fields outside observed profile")
    require(0 < qwc * 16 <= MAX_UPLOAD_BYTES, "empty or oversized DMA payload")
    payload_start = offset + 16
    payload_end = payload_start + qwc * 16
    checked_slice(data, payload_start, qwc * 16, "DMA payload")

    commands, blocks = [], []
    occupied = set()
    cursor = payload_start
    while cursor < payload_end:
        require(cursor + 4 <= payload_end, "truncated VIF command")
        word = struct.unpack_from("<I", data, cursor)[0]
        cmd, num, immediate, irq = (word >> 24) & 0x7F, (word >> 16) & 0xFF, word & 0xFFFF, word >> 31
        record = {"source_offset": h(cursor), "word_le_u32": h(word),
                  "command": cmd, "num_field": num, "immediate": immediate, "irq": irq}
        cursor += 4
        require(irq == 0, "VIF interrupt bit is outside observed profile")
        if cmd == 0:
            require(word == 0, "only all-zero VIF NOP supported")
            record["name"] = "NOP"
        elif cmd == 0x4A:
            record["name"] = "MPG"
            count = num or 256
            byte_count = count * 8
            require(immediate < VU1_INSTRUCTION_CAPACITY, "MPG destination aliases outside VU1 memory")
            require(immediate + count <= VU1_INSTRUCTION_CAPACITY, "MPG destination wraps VU1 memory")
            require(cursor + byte_count <= payload_end, "MPG data extends beyond DMA payload")
            destination_indices = set(range(immediate, immediate + count))
            require(not occupied.intersection(destination_indices), "overlapping MPG destination")
            occupied.update(destination_indices)
            payload = checked_slice(data, cursor, byte_count, "MPG data")
            block = {
                "block_index": len(blocks),
                "vif_command_offset": record["source_offset"],
                "vif_command_word": record["word_le_u32"],
                "num_field": num,
                "instruction_count": count,
                "vu_instruction_start": immediate,
                "vu_instruction_end_exclusive": immediate + count,
                "vu_byte_start": h(immediate * 8),
                "vu_byte_end_exclusive": h((immediate + count) * 8),
                "source_start": h(cursor),
                "source_end_exclusive": h(cursor + byte_count),
                "byte_count": byte_count,
                "sha256": sha256(payload),
            }
            blocks.append(block)
            record["block_index"] = block["block_index"]
            cursor += byte_count
        else:
            raise DecodeError(f"unsupported VIF opcode {cmd:#x} at {cursor - 4:#x}")
        commands.append(record)

    require(cursor == payload_end, "VIF stream did not consume exact DMA payload")
    require(blocks, "no MPG blocks")
    ordered = sorted(blocks, key=lambda item: item["vu_instruction_start"])
    expected_index = 0
    stitched = bytearray()
    for block in ordered:
        require(block["vu_instruction_start"] == expected_index,
                "unloaded gap: refusing to synthesize VU memory")
        stitched.extend(checked_slice(data, int(block["source_start"], 16), block["byte_count"], "stitch"))
        expected_index = block["vu_instruction_end_exclusive"]
    require(len(stitched) == len(occupied) * 8, "reconstructed size mismatch")
    return {
        "dma_tag": {"source_offset": h(offset), "raw_bytes": raw_tag.hex(),
                    "low_u64": f"0x{low:016X}", "qwc": qwc, "id": tag_id, "name": "RET",
                    "reserved": reserved, "pce": pce, "irq": (low >> 31) & 1,
                    "address": h(address), "spr": spr, "upper_u64": f"0x{high:016X}"},
        "payload_start": h(payload_start), "payload_end_exclusive": h(payload_end),
        "payload_bytes": qwc * 16, "tag_and_payload_bytes": qwc * 16 + 16,
        "command_count": len(commands), "nop_count": sum(c["name"] == "NOP" for c in commands),
        "mpg_count": len(blocks), "commands": commands, "blocks": blocks,
        "loaded_vu_instruction_start": 0, "loaded_vu_instruction_end_exclusive": expected_index,
        "loaded_vu_instruction_count": len(occupied), "loaded_vu_byte_end_exclusive": h(len(stitched)),
        "unloaded_tail_instruction_count": VU1_INSTRUCTION_CAPACITY - len(occupied),
        "microcode_bytes": len(stitched), "microcode_sha256": sha256(stitched),
        "payload_fully_consumed": True, "destination_overlaps": 0, "destination_gaps": 0,
    }, bytes(stitched)


def locate_entry(data: bytes, upload: dict, instruction: int) -> dict:
    matches = [block for block in upload["blocks"]
               if block["vu_instruction_start"] <= instruction < block["vu_instruction_end_exclusive"]]
    require(len(matches) == 1, f"entry {instruction:#x} not mapped exactly once")
    block = matches[0]
    source = int(block["source_start"], 16) + (instruction - block["vu_instruction_start"]) * 8
    return {"vu_instruction_index": instruction, "vu_instruction_index_hex": h(instruction),
            "vu_byte_pc": h(instruction * 8), "block_index": block["block_index"],
            "source_offset": h(source), "synthetic_support_address": h(SUPPORT_SYNTHETIC_BASE + source),
            "raw_instruction_pair_bytes": checked_slice(data, source, 8, "entry pair").hex()}


def self_test() -> list[str]:
    def packet(payload: bytes) -> bytes:
        require(len(payload) % 16 == 0, "test payload alignment")
        return struct.pack("<QQ", 0x60000000 | (len(payload) // 16), 0) + payload

    # One MPG, one pair, trailing NOP: independent small fixture with known bytes.
    pair = b"abcdefgh"
    valid = packet(struct.pack("<I", 0x4A010000) + pair + bytes(4))
    decoded, reconstructed = parse_upload(valid, 0)
    require(reconstructed == pair and decoded["loaded_vu_instruction_count"] == 1,
            "single-instruction fixture failed")
    zero_num = packet(struct.pack("<II", 0, 0x4A000000) + bytes(2048) + bytes(8))
    require(parse_upload(zero_num, 0)[0]["loaded_vu_instruction_count"] == 256,
            "NUM=0 did not mean 256 instructions")
    cases = {
        "truncated_dma_tag": valid[:15],
        "truncated_dma_payload": valid[:-1],
        "mpg_exceeds_dma_payload": packet(struct.pack("<I", 0x4A020000) + bytes(12)),
        "unsupported_vif_opcode": packet(struct.pack("<I", 0x14000000) + bytes(12)),
        "vif_irq": packet(struct.pack("<I", 0xCA010000) + pair + bytes(4)),
        "nonzero_nop_fields": packet(struct.pack("<I", 1) + bytes(12)),
        "mpg_address_alias": packet(struct.pack("<I", 0x4A010800) + pair + bytes(4)),
        "mpg_destination_wrap": packet(struct.pack("<I", 0x4A0207FF) + bytes(28)),
        "mpg_destination_gap": packet(struct.pack("<I", 0x4A010001) + pair + bytes(4)),
        "mpg_destination_overlap": packet((struct.pack("<I", 0x4A010000) + pair) * 2 + bytes(8)),
        "wrong_dma_tag": struct.pack("<QQ", 0x10000001, 0) + bytes(16),
        "dma_tag_address": struct.pack("<QQ", 0x100000000 | 0x60000001, 0) + bytes(16),
    }
    for name, malformed in cases.items():
        try:
            parse_upload(malformed, 0)
        except DecodeError:
            continue
        raise DecodeError(f"malformed-input check unexpectedly accepted {name}")
    return ["known_single_instruction", "zero_num_means_256"] + list(cases)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="run small in-memory checks without reading game data or writing files")
    args = parser.parse_args()
    checks = self_test()
    if args.self_test:
        print(json.dumps({"passed": len(checks), "checks": checks}, indent=2))
        return

    data = read_bounded(SUPPORT, MAX_MODULE_BYTES)
    require(sha256(data) == EXPECTED_SUPPORT_SHA256, "SUPPORT hash differs from verified recovered module")
    symbols_raw = read_bounded(SYMBOLS, 2 * 1024 * 1024)
    symbols = json.loads(symbols_raw)

    def symbol(name: str) -> int:
        found = [item for item in symbols if item["name"] == name and item["kind"] == "definition"]
        require(len(found) == 1, f"expected exactly one defined symbol for {name}")
        value = found[0]["value"]
        checked_slice(data, value, 4, name)
        return value

    tag_offset = symbol("VIDMARasterMicrocode")
    upload, microcode = parse_upload(data, tag_offset)
    relocations_raw = read_bounded(RELOCATIONS, 8 * 1024 * 1024)
    relocations = json.loads(relocations_raw)
    upload_end = int(upload["payload_end_exclusive"], 16)
    overlaps = [r for r in relocations if r["target"] < upload_end and r["target"] + 4 > tag_offset]
    require(not overlaps, "SNR relocation targets overlap the raw upload; extra relocation analysis needed")
    constants = {}
    for name in ("PrimBuffer1", "PrimBuffer2", "ObjectBlendsBuffer"):
        offset = symbol("_8VIRaster$" + name)
        constants[name] = {"source_offset": h(offset), "initial_u32": struct.unpack_from("<I", data, offset)[0]}
    entries = {name: locate_entry(data, upload, index) for name, index in ENTRY_INDICES.items()}
    base = constants["PrimBuffer1"]["initial_u32"]
    delta = constants["PrimBuffer2"]["initial_u32"] - base
    require(0 <= base <= 0x3FF and 0 <= delta <= 0x3FF, "BASE/OFFSET exceed VIF1 data memory address field")
    report = {
        "schema": "eqoa_observed_raster_vu_upload_v1",
        "scope": "DMA/VIF upload structure and raw VU instruction bytes; no micro-ISA decoding or execution",
        "source_module": str(SUPPORT), "source_module_bytes": len(data), "source_module_sha256": sha256(data),
        "source_symbols_sha256": sha256(symbols_raw), "source_relocations_sha256": sha256(relocations_raw),
        "synthetic_support_base": h(SUPPORT_SYNTHETIC_BASE),
        "source_symbol": "VIDMARasterMicrocode", "source_symbol_value": h(tag_offset),
        "relocations_overlapping_tag_or_payload": len(overlaps),
        "upload": upload,
        "recovered_initial_data_constants": constants,
        "cpu_wrapper_evidence": {
            "source": "decompiled/client_engine/decompiled.c, VIRaster::UploadRasterMicro at synthetic 0x00824D90",
            "manually_reviewed_sequence": [
                {"dma": "CNT", "qwc": 1, "payload_vif_words": [h(0), h(0), h(0), h(0x13000000)], "meaning": "NOP, NOP, NOP, FLUSHA"},
                {"dma": "CALL", "qwc": 0, "target": "VIDMARasterMicrocode", "target_module_offset": h(tag_offset)},
                {"dma": "CNT", "qwc": 1, "payload_vif_words": [h(0), h(0), h(0x03000000 | base), h(0x02000000 | delta)], "meaning": "NOP, NOP, BASE, OFFSET using recovered initial globals"},
            ],
            "note": "Wrapper sequence transcribed from recovered CPU code, not stored as this complete sequence at the upload symbol. Runtime globals may change."
        },
        "entry_evidence": "Manually reviewed assignments in FUN_00828758 at synthetic SUPPORT base; labels do not establish microprogram boundaries",
        "entries": entries,
        "format5_evidence": {"selector_function": "VIPrimBuffer::End, synthetic 0x0081AB18",
                             "selector": "primitive format 5 selects RStrip4Offset",
                             "vif_mscal_word": h(0x14000000 | ENTRY_INDICES["RStrip4Offset"]),
                             "entry_name": "RStrip4Offset"},
        "generated_binary": "raster_vu_microcode.bin",
        "generated_binary_layout": "Exact MPG instruction bytes arranged by VU byte PC from zero; DMA/VIF headers excluded; unloaded tail omitted",
        "micro_isa_disassembly": "not produced: local Ghidra language inventory supports R5900, not a verified paired VU micro language",
        "checks_passed": checks,
    }
    # Compare all reconstructed blocks independently against source bytes.
    for block in upload["blocks"]:
        start, count = block["vu_instruction_start"] * 8, block["byte_count"]
        original = checked_slice(data, int(block["source_start"], 16), count, "source compare")
        require(microcode[start:start + count] == original, "source-to-VU reconstruction mismatch")
    (HERE / "raster_vu_microcode.bin").write_bytes(microcode)
    (HERE / "upload_map.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"mpg_blocks": upload["mpg_count"], "instruction_pairs": upload["loaded_vu_instruction_count"],
                      "microcode_bytes": len(microcode), "microcode_sha256": sha256(microcode),
                      "format5_entry": entries["RStrip4Offset"], "checks_passed": len(checks),
                      "relocations_overlapping_upload": len(overlaps)}, indent=2))


if __name__ == "__main__":
    main()
