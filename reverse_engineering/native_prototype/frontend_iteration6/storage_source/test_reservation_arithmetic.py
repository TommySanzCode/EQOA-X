"""Interpret only PadAsync's integer budget slice; no file allocation or I/O."""
import hashlib
import json
import random
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
START, STOP = 0x803e8c, 0x803ed8
MASK = 0xffffffff


def s32(value):
    value &= MASK
    return value if value < 0x80000000 else value - 0x100000000


def original_slice(words, requested, sizes):
    # Input registers at 0x803e8c, after nonnegative GetDir completion.
    r = [0] * 32
    r[2], r[18], r[19] = len(sizes), s32(requested), 0x20000
    memory = {r[19] + 0x10 + 0x40*i: size & MASK for i, size in enumerate(sizes)}
    pc, steps = START, 0

    def plain(word):
        nonlocal steps
        steps += 1
        op, rs, rt, rd, shift, fn = word >> 26, (word >> 21) & 31, (word >> 16) & 31, (word >> 11) & 31, (word >> 6) & 31, word & 63
        imm = word & 0xffff
        imm = imm if imm < 0x8000 else imm - 0x10000
        if op == 0:
            if fn == 0: r[rd] = s32((r[rt] & MASK) << shift)
            elif fn == 2: r[rd] = s32((r[rt] & MASK) >> shift)
            elif fn == 3: r[rd] = s32(r[rt]) >> shift
            elif fn == 0x21: r[rd] = s32(r[rs] + r[rt])
            elif fn == 0x23: r[rd] = s32(r[rs] - r[rt])
            elif fn == 0x2d: r[rd] = r[rs] + r[rt]  # only daddu register-copy here
            else: raise AssertionError(("function", hex(fn)))
        elif op == 9: r[rt] = s32(r[rs] + imm)
        elif op == 0x23: r[rt] = s32(memory[r[rs] + imm])
        else: raise AssertionError(("opcode", hex(op)))
        r[0] = 0

    while pc != STOP:
        assert START <= pc < STOP and steps < 300
        word = words[(pc-START)//4]
        op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
        if op in (5, 6):
            steps += 1
            taken = r[rs] != r[rt] if op == 5 else r[rs] <= 0
            imm = word & 0xffff
            imm = imm if imm < 0x8000 else imm - 0x10000
            plain(words[(pc+4-START)//4])  # both outcomes execute delay slot
            pc = pc+4+imm*4 if taken else pc+8
        else:
            plain(word)
            pc += 4
    return r[17] & MASK, r[16] & MASK, steps


def formula(requested, sizes):
    used = sum(((size + 1023) & MASK) >> 10 for size in sizes) & MASK
    pad_kib = (requested - used - len(sizes)//2 - 2) & MASK
    return pad_kib, (pad_kib << 10) & MASK


def main():
    raw = (HERE / "00803dd8.original_mips.bin").read_bytes()
    evidence = json.loads((HERE / "source_evidence.json").read_text())
    rec = next(r for r in evidence["functions"] if r["address"] == "0x803dd8")
    assert hashlib.sha256(raw).hexdigest() == rec["sha256"]
    selected = raw[START-0x803dd8:STOP-0x803dd8]
    assert len(selected) == 76
    words = struct.unpack("<19I", selected)
    rng = random.Random(0x803dd8)
    cases = [(3000, []), (3000, [964, 96408]), (3000, [964, 96408, 8, 672, 8]),
             (3000, [3072000]), (0, []), (-1, [0xffffffff])]
    edge = [0, 1, 1023, 1024, 1025, 0x7fffffff, 0x80000000, 0xfffffc00, 0xffffffff]
    for count in range(19):
        for value in edge:
            for requested in (0, 1, 3000, 8192, 0x7fffffff, 0x80000000, 0xffffffff):
                cases.append((requested, [value] * count))
    for _ in range(20000):
        count = rng.randrange(19)
        cases.append((rng.choice([3000, rng.getrandbits(32)]), [rng.getrandbits(32) for _ in range(count)]))
    steps = 0
    for requested, sizes in cases:
        kib, byte_count, n = original_slice(words, requested, sizes)
        assert (kib, byte_count) == formula(requested, sizes)
        steps += n
    examples = []
    for requested, sizes in cases[:6]:
        kib, byte_count = formula(requested, sizes)
        examples.append({"requested_kib": requested, "entry_bytes": sizes, "pad_kib_signed32": s32(kib),
                         "pad_bytes_signed32": s32(byte_count)})
    report = {"cases": len(cases), "selected_original_words": len(words), "interpreted_instructions": steps,
              "mismatches": 0, "slice_address": hex(START), "slice_sha256": hashlib.sha256(selected).hexdigest(),
              "examples": examples, "full_original_function_executed": False,
              "storage_or_allocation_executed": False,
              "scope": "Integer size/count budget arithmetic only; nonnegative GetDir counts 0..18. Wrapped/negative outputs are evidence, not permission to allocate them."}
    (HERE / "reservation_arithmetic_verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ["cases", "selected_original_words", "interpreted_instructions", "mismatches"]}))


if __name__ == "__main__":
    main()
