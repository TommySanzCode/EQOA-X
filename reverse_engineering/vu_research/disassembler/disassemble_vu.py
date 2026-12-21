# SPDX-License-Identifier: GPL-3.0-or-later
# Decoder tables and operand templates adapted from PCSX2 (2002-2026 PCSX2 Dev Team).
# Pinned unmodified upstream files and full license are under vendor/pcsx2.
"""Static VU1 paired microinstruction decoder. Python standard library only.

Reads pinned PCSX2 disassembler tables as data, never evaluates their C++ text.
The input is at most one VU1 micro memory image (16 KiB). No PS2 code executes.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VENDOR = HERE / "vendor/pcsx2"
REVISION = "4cdda8d99ba12090bde7cfc58bb2bc410af75499"
EXPECTED_BINARY_SHA256 = "12dbe7e6511a998a93824afdf12a0baec40eb4cb0fa1f08de110d5559e1b270e"
EXPECTED_TABLE_LENGTHS = {
    "LowerOP_T3_00_OPCODE": 32, "LowerOP_T3_01_OPCODE": 32,
    "LowerOP_T3_10_OPCODE": 32, "LowerOP_T3_11_OPCODE": 32,
    "LowerOP_OPCODE": 64, "MicroL": 128,
    "_UPPER_FD_00_TABLE": 32, "_UPPER_FD_01_TABLE": 32,
    "_UPPER_FD_10_TABLE": 32, "_UPPER_FD_11_TABLE": 32, "MicroU": 64,
}
BRANCHES = {"B", "BAL", "IBEQ", "IBNE", "IBLTZ", "IBGTZ", "IBLEZ", "IBGEZ"}
SINGLE_REG_BRANCHES = {"IBLTZ", "IBGTZ", "IBLEZ", "IBGEZ"}
INTEGER_SPECIAL = {"REG_I": "I", "REG_Q": "Q", "REG_P": "P", "REG_R": "R",
                   "REG_STATUS_FLAG": "STATUS", "REG_MAC_FLAG": "MAC", "REG_CLIP_FLAG": "CLIP"}
OPERAND_MACROS = {"dCP2128f", "dCP232f", "dCP232i", "dCP232iF", "dCP232w", "dCP232x",
                  "dCP232y", "dCP232z", "dCP2ACCf", "dImm11", "dImm15", "dImm5"}


def require(value, message):
    if not value:
        raise ValueError(message)


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def signed(value, bits):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def hex32(value):
    return f"0x{value:08X}"


def raw_fields(code):
    return {"ft": (code >> 16) & 31, "fs": (code >> 11) & 31, "fd": (code >> 6) & 31,
            "it": (code >> 16) & 15, "is": (code >> 11) & 15, "id": (code >> 6) & 15,
            "fs_component": (code >> 21) & 3, "ft_component": (code >> 23) & 3,
            "component_mask_bits": (code >> 21) & 15,
            "imm5_signed": signed(code >> 6, 5), "imm11_signed": signed(code, 11),
            "imm12_unsigned": (((code >> 21) & 1) << 11) | (code & 0x7FF),
            "imm15_unsigned": ((code >> 10) & 0x7800) | (code & 0x7FF)}


def component_mask(code):
    return "".join(c for c, bit in zip("xyzw", (24, 23, 22, 21)) if code & (1 << bit))


class Decoder:
    def __init__(self):
        manifest = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
        require(manifest["revision"] == REVISION, "source revision changed")
        for entry in manifest["files"]:
            data = (VENDOR / entry["path"]).read_bytes()
            require(len(data) == entry["bytes"] and hash_bytes(data) == entry["sha256"],
                    f"pinned source changed: {entry['path']}")
        self.provenance = manifest
        source = (VENDOR / "pcsx2/DebugTools/DisVUmicro.h").read_text(encoding="utf-8")
        source = re.sub(r"/\*.*?\*/", "", source, flags=re.S).replace("\\\n", "\n")
        self.tables = {}
        for match in re.finditer(r"TdisR5900F\s+dis##VU##(\w+)\[(\d*)\]\s*=\s*\{(.*?)\};", source, re.S):
            values = [s.strip() for s in match[3].split(",") if s.strip()]
            self.tables[match[1]] = values
        require({k: len(v) for k, v in self.tables.items()} == EXPECTED_TABLE_LENGTHS,
                "pinned table structure differs from reviewed source")
        self.handlers = {}
        source = (VENDOR / "pcsx2/DebugTools/DisVUops.h").read_text(encoding="utf-8")
        for line_number, line in enumerate(source.splitlines(), 1):
            match = re.match(r"MakeDisF\(dis##VU##MI_(\w+),\s*(.*?)\)\s*\\?\s*$", line)
            if match:
                self.handlers[match[1]] = {"line": line_number, "body": match[2]}
        require(len(self.handlers) == 165, "unexpected opcode-template count")
        for table in self.tables.values():
            for target in table:
                if target.startswith("dis##VU##MI_"):
                    require(target.removeprefix("dis##VU##MI_") in self.handlers,
                            f"table references missing handler {target}")

    def select(self, code, lane):
        table, index = ("MicroU", code & 63) if lane == "upper" else ("MicroL", code >> 25)
        path = []
        for _ in range(4):
            require(table in self.tables and 0 <= index < len(self.tables[table]), "table dispatch out of bounds")
            token = self.tables[table][index]
            path.append({"table": table, "index": index})
            if token == "disNULL":
                return None, path
            require(token.startswith("dis##VU##"), "unknown dispatch token")
            target = token.removeprefix("dis##VU##")
            if target.startswith("MI_"):
                return target[3:], path
            if target == "LowerOP":
                table, index = "LowerOP_OPCODE", code & 63
            elif target.startswith("LowerOP_T3_"):
                table, index = target + "_OPCODE", (code >> 6) & 31
            elif target.startswith("_UPPER_FD_"):
                table, index = target + "_TABLE", (code >> 6) & 31
            else:
                raise ValueError(f"unsupported dispatch target {target}")
        raise ValueError("dispatch exceeded bounded depth")

    def operand(self, macro, argument, fields):
        args = [s.strip() for s in argument.split(",") if s.strip()]
        values = {"_Ft_": fields["ft"], "_Fs_": fields["fs"], "_Fd_": fields["fd"],
                  "_It_": fields["it"], "_Is_": fields["is"], "_Id_": fields["id"],
                  "_Fsf_": fields["fs_component"], "_Ftf_": fields["ft_component"]}

        def register(token, kind):
            if token in INTEGER_SPECIAL:
                return {"kind": "special_register", "name": INTEGER_SPECIAL[token]}
            number = values[token] if token in values else int(token)
            require(0 <= number < (32 if kind == "vf" else 16), "register outside encoded range")
            return {"kind": "register", "file": kind, "index": number, "name": f"{kind}{number:02d}"}

        if macro == "dCP2ACCf":
            return {"kind": "special_register", "name": "ACC"}
        if macro.startswith("dImm"):
            width = int(macro[4:])
            return {"kind": "immediate", "bits": width, "signed": width != 15,
                    "value": fields[f"imm{width}_{'unsigned' if width == 15 else 'signed'}"]}
        if macro in {"dCP232i", "dCP232iF"}:
            return register(args[0], "vi")
        result = register(args[0], "vf")
        if macro == "dCP232f":
            result["component"] = "xyzw"[values[args[1]]]
        elif macro in {"dCP232x", "dCP232y", "dCP232z", "dCP232w"}:
            result["component"] = macro[-1]
        else:
            require(macro == "dCP2128f", f"unknown operand macro {macro}")
        return result

    def decode_word(self, code, lane):
        require(0 <= code <= 0xFFFFFFFF and lane in {"upper", "lower"}, "invalid word or lane")
        handler, path = self.select(code, lane)
        fields = raw_fields(code)
        result = {"raw_u32": hex32(code), "status": "decoded" if handler else "unknown_opcode",
                  "handler": handler, "dispatch": path, "encoded_fields": fields,
                  "notes": [], "operands": []}
        if handler is None:
            result.update(mnemonic="UNKNOWN", text=f"UNKNOWN {hex32(code)}", mask=None)
            return result
        if lane == "upper" and path[0]["index"] in {0x3C, 0x3D, 0x3E, 0x3F} and path[-1]["index"] == 1:
            result["upstream_handler"] = handler
            handler = "SUBA" + "xyzw"[path[0]["index"] - 0x3C]
            result["handler"] = handler
            result["notes"].append("PCSX2 disassembly-table bug corrected: special upper FD index1 writes ACC; independently verified against VUops.cpp and PS2dev dvp-opc.c")
        body = self.handlers[handler]["body"]
        result["upstream_template_line"] = self.handlers[handler]["line"]
        masked = "dNameU(" in body
        if handler in {"MTIR", "RINIT", "RXOR"}:
            result["upstream_display_mask"] = component_mask(code)
            result["notes"].append("scalar source-component selector: upstream destination-style suffix suppressed; raw bits retained")
            masked = False
        mask = component_mask(code) if masked else None
        result["mask"] = mask
        result["mnemonic"] = handler
        if handler == "MOVE" and fields["fs"] == fields["ft"] == 0:
            result["mnemonic"] = "NOP"
            result["notes"].append("PCSX2 MOVE vf00,vf00 display alias; raw handler retained")
        else:
            for match in re.finditer(r"\b(d\w+)\(([^()]*)\)", body):
                if match[1] in {"dName", "dNameU"}:
                    continue
                require(match[1] in OPERAND_MACROS, f"unreviewed operand macro {match[1]}")
                result["operands"].append(self.operand(match[1], match[2], fields))
        # Raw immediates omitted by some upstream display templates remain explicit.
        if handler in {"FSAND", "FSEQ", "FSOR", "FSSET"}:
            result["operands"].append({"kind": "immediate", "bits": 12, "signed": False, "value": fields["imm12_unsigned"]})
            result["notes"].append("split immediate12 uses word bit21 plus bits10:0; corrected against PCSX2 interpreter and GNU assembler")
            if handler == "FSSET":
                result["notes"].append("encoded immediate included; FSSET applies sticky mask 0xFC0, and GNU assembler requires low six bits zero")
        elif handler in {"FCAND", "FCSET", "FCEQ", "FCOR"}:
            result["operands"].append({"kind": "immediate", "bits": 24, "signed": False, "value": code & 0xFFFFFF})
            if handler in {"FCEQ", "FCOR"}:
                result["notes"].append("raw 24-bit immediate included; absent from upstream display template")
        if handler in SINGLE_REG_BRANCHES:
            result["upstream_display_operands"] = result["operands"]
            result["operands"] = [self.operand("dCP232i", "_Is_", fields), self.operand("dImm11", "", fields)]
            result["notes"].append("one-register conditional branch uses Is; upstream prints both It and Is")
        if handler == "IBGEZ":
            result["notes"].append("upstream display typo IBEZ normalized to selected handler IBGEZ")
        result["text"] = format_instruction(result)
        return result

    def decode_pair(self, lower, upper, instruction_index):
        require(0 <= instruction_index < 2048, "VU1 instruction index outside micro memory")
        flags = {name: bool(upper & (1 << bit)) for name, bit in zip("IEMDT", (31, 30, 29, 28, 27))}
        # Flag names intentionally map by explicit order I,E,M,D,T.
        top = self.decode_word(upper, "upper")
        if flags["I"]:
            value = struct.unpack("<f", struct.pack("<I", lower))[0]
            literal = {"raw_u32": hex32(lower), "float32": value if math.isfinite(value) else None,
                       "float32_class": "finite" if math.isfinite(value) else ("nan" if math.isnan(value) else "infinity"),
                       "float32_hex": value.hex() if math.isfinite(value) else None}
            bottom = {"raw_u32": hex32(lower), "status": "literal", "handler": "LOI", "mnemonic": "LOI",
                      "literal": literal, "operands": [], "mask": None,
                      "text": f"LOI I, {repr(value)} [{hex32(lower)}]", "notes": ["upper I bit: lower word is a literal, not an instruction; upper executes using the prior I value before this update"]}
        else:
            bottom = self.decode_word(lower, "lower")
        flow = None
        handler = bottom["handler"]
        if not flags["I"] and handler in BRANCHES:
            offset = signed(lower, 11)
            target_unwrapped = instruction_index + 1 + offset
            target = target_unwrapped & 0x7FF
            flow = {"kind": "direct_branch", "conditional": handler not in {"B", "BAL"},
                    "relative_instruction_offset": offset, "target_instruction_index": target,
                    "target_byte_pc": hex32(target * 8), "target_unwrapped_index": target_unwrapped,
                    "delay_slots": 1, "delay_instruction_index": (instruction_index + 1) & 0x7FF,
                    "sequential_instruction_after_delay": (instruction_index + 2) & 0x7FF,
                    "branch_in_delay_slot_semantics": "not inferred; requires prior control-flow state"}
            if handler not in {"B", "BAL"}:
                flow["conditional_fallthrough_instruction_index"] = (instruction_index + 2) & 0x7FF
            if handler == "BAL":
                flow["link_register"] = f"vi{(lower >> 16) & 15:02d}"
                flow["normal_link_register_value"] = instruction_index + 2
                flow["effective_return_instruction_index"] = (instruction_index + 2) & 0x7FF
        elif not flags["I"] and handler in {"JR", "JALR"}:
            flow = {"kind": "indirect_branch", "target_register": f"vi{(lower >> 11) & 15:02d}",
                    "target_instruction_index": None, "unknown_reason": "requires runtime integer-register value",
                    "delay_slots": 1, "delay_instruction_index": (instruction_index + 1) & 0x7FF,
                    "branch_in_delay_slot_semantics": "not inferred; requires prior control-flow state"}
            if handler == "JALR":
                flow["link_register"] = f"vi{(lower >> 16) & 15:02d}"
                flow["normal_link_register_value"] = instruction_index + 2
                flow["effective_return_instruction_index"] = (instruction_index + 2) & 0x7FF
        return {"instruction_index": instruction_index, "instruction_index_hex": f"0x{instruction_index:03X}",
                "byte_pc": hex32(instruction_index * 8), "raw_pair_bytes": struct.pack("<II", lower, upper).hex(),
                "upper_flags": flags, "upper_bits26_25": (upper >> 25) & 3,
                "end_flag_delay_slots": 1 if flags["E"] else None,
                "lower": bottom, "upper": top, "control_flow": flow}


def format_operand(value):
    if value["kind"] == "immediate":
        return str(value["value"])
    return value["name"] + ("." + value["component"] if "component" in value else "")


def format_instruction(record):
    name = record["mnemonic"]
    if record["mask"] is not None:
        name += "." + (record["mask"] or "none")
    operands = ", ".join(format_operand(x) for x in record["operands"])
    return name + (" " + operands if operands else "")


def run_checks(decoder):
    checks = []

    def check(name, value):
        require(value, f"self-test failed: {name}")
        checks.append(name)

    check("11 dispatch tables / 512 table slots", sum(len(v) for v in decoder.tables.values()) == 512)
    check("upper NOP", decoder.decode_word(0x000002FF, "upper")["handler"] == "NOP")
    check("audited SUBAx accumulator correction", decoder.decode_word(0x0000007C, "upper")["handler"] == "SUBAx")
    check("lower entry XTOP vi11", decoder.decode_word(0x800B06BC, "lower")["text"] == "XTOP vi11")
    check("component order XYZW", [component_mask(1 << b) for b in (24, 23, 22, 21)] == list("xyzw"))
    check("signed immediate extremes", [signed(n, 11) for n in (0, 0x3FF, 0x400, 0x7FF)] == [0, 1023, -1024, -1])
    check("split status immediate bit21", raw_fields(0x00200000)["imm12_unsigned"] == 0x800)
    check("unsigned split immediate15", raw_fields(0x01E007FF)["imm15_unsigned"] == 0x7FFF)
    check("MTIR scalar component without destination suffix", decoder.decode_word(0x80621BFC, "lower")["text"] == "MTIR vi02, vf03.w")
    literal = decoder.decode_pair(0x3F800000, 0x800002FF, 0)
    check("upper I literal not lower decode", literal["lower"]["status"] == "literal" and literal["lower"]["literal"]["float32"] == 1.0)
    check("nonfinite literal remains valid JSON", decoder.decode_pair(0x7FC00000, 0x800002FF, 0)["lower"]["literal"]["float32"] is None)
    branch = decoder.decode_pair(0x400007FE, 0x2FF, 0x100)
    check("negative branch / next-instruction base", branch["control_flow"]["target_instruction_index"] == 0xFF)
    check("branch wrap", decoder.decode_pair(0x400007FE, 0x2FF, 0)["control_flow"]["target_instruction_index"] == 0x7FF)
    link = decoder.decode_pair(0x42010000, 0x2FF, 0x7FF)["control_flow"]
    check("link register unmasked / effective return masked", link["normal_link_register_value"] == 0x801 and link["effective_return_instruction_index"] == 1)
    check("unknown lower preserved", decoder.decode_word(0xFE000000, "lower")["status"] == "unknown_opcode")
    check("unknown upper preserved", decoder.decode_word(0x00000030, "upper")["status"] == "unknown_opcode")
    check("E flag separate from opcode", decoder.decode_pair(0x8000033C, 0x400002FF, 0)["end_flag_delay_slots"] == 1)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--input", type=Path, default=ROOT / "raster_vu_microcode.bin")
    args = parser.parse_args()
    decoder = Decoder()
    checks = run_checks(decoder)
    if args.self_test:
        print(json.dumps({"passed": len(checks), "checks": checks}, indent=2))
        return
    require(args.input.stat().st_size <= 16384, "input exceeds VU1 micro memory")
    data = args.input.read_bytes()
    require(len(data) % 8 == 0 and data, "input must contain complete 64-bit pairs")
    require(hash_bytes(data) == EXPECTED_BINARY_SHA256, "input differs from verified raster upload")
    upload_map = json.loads((ROOT / "upload_map.json").read_text(encoding="utf-8"))
    require(upload_map["upload"]["microcode_sha256"] == hash_bytes(data), "upload map hash mismatch")
    records = []
    labels = {}
    for name, entry in upload_map["entries"].items():
        labels.setdefault(entry["vu_instruction_index"], []).append(name)
    for index, (lower, upper) in enumerate(struct.iter_unpack("<II", data)):
        record = decoder.decode_pair(lower, upper, index)
        mappings = [b for b in upload_map["upload"]["blocks"]
                    if b["vu_instruction_start"] <= index < b["vu_instruction_end_exclusive"]]
        require(len(mappings) == 1, "instruction source mapping missing or overlapping")
        block = mappings[0]
        source_offset = int(block["source_start"], 16) + (index - block["vu_instruction_start"]) * 8
        record["source_support_offset"] = hex32(source_offset)
        record["source_synthetic_address"] = hex32(0x800000 + source_offset)
        record["entry_labels"] = labels.get(index, [])
        if record["control_flow"] and record["control_flow"]["kind"] == "direct_branch":
            target = record["control_flow"]["target_instruction_index"]
            record["control_flow"]["target_in_loaded_image"] = target < len(data) // 8
        records.append(record)
    counts = Counter(r[lane]["status"] for r in records for lane in ("lower", "upper"))
    summary = {"instruction_pairs": len(records), "lane_status_counts": dict(counts),
               "literal_pairs": sum(r["upper_flags"]["I"] for r in records),
               "direct_branches": sum(r["control_flow"] is not None and r["control_flow"]["kind"] == "direct_branch" for r in records),
               "indirect_branches": sum(r["control_flow"] is not None and r["control_flow"]["kind"] == "indirect_branch" for r in records),
               "end_flag_pairs": sum(r["upper_flags"]["E"] for r in records),
               "checks_passed": checks}
    output = {"schema": "eqoa_static_vu1_disassembly_v1", "source_revision": REVISION,
              "input_bytes": len(data), "input_sha256": hash_bytes(data),
              "source_module_sha256": upload_map["source_module_sha256"],
              "byte_order": "little-endian lower-u32 then upper-u32",
              "scope": "static instruction decode; branch targets are local annotations, not an execution trace or completed control-flow analysis",
              "license": "decoder adaptation GPL-3.0-or-later; this does not license the input game bytes",
              "provenance_file": "disassembler/sources.json", "summary": summary, "instructions": records}
    with (ROOT / "raster_disassembly.json").open("w", encoding="utf-8", newline="\n") as destination:
        json.dump(output, destination, separators=(",", ":"), allow_nan=False)
        destination.write("\n")
    lines = ["EQOA raster VU1 static disassembly", f"PCSX2 reference revision {REVISION}",
             f"Input SHA-256 {hash_bytes(data)}; {len(records)} pairs",
             "Columns: VU index | VU byte PC | SUPPORT source byte | lower word | upper word | flags | upper instruction || lower instruction",
             "I flag: lower is literal. Branch annotations use index+1+signed11 and one delay slot; no runtime execution is implied.", ""]
    for record in records:
        if record["entry_labels"]:
            lines.append("\n" + ", ".join(record["entry_labels"]) + ":")
        flags = "".join(name if present else "-" for name, present in record["upper_flags"].items())
        text = (f"{record['instruction_index']:03X} | {record['byte_pc'][2:]} | {record['source_support_offset'][2:]} | "
                f"{record['lower']['raw_u32'][2:]} | {record['upper']['raw_u32'][2:]} | {flags} | "
                f"{record['upper']['text']} || {record['lower']['text']}")
        flow = record["control_flow"]
        if flow:
            if flow["kind"] == "direct_branch":
                text += f" ; target={flow['target_instruction_index']:03X} byte={flow['target_byte_pc']} delay=1"
            else:
                text += f" ; indirect target={flow['target_register']} UNKNOWN delay=1"
        statuses = [record[lane]["status"] for lane in ("upper", "lower") if record[lane]["status"] not in {"decoded", "literal"}]
        if statuses:
            text += " ; " + ",".join(statuses)
        lines.append(text)
    (ROOT / "raster_disassembly.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (HERE / "validation.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
