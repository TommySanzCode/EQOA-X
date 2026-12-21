"""Generate a client-only index of world state consumers from checked link words.

The original switch tables and call targets come from the disc. Only synthetic
selector values and field reads are used to exercise the cases. No transport,
server, user data, or prototype inputs are needed.
"""
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.frame_ee import FrameEE
from tools.map_systems import Evidence, OUT, hx, check

ROUTINES = (
    0x420290, 0x41f298, 0x41c448, 0x4428c0, 0x442a68, 0x41a628, 0x41a640,
    0x4271b0, 0x427218, 0x809470, 0x414ef0, 0x41edb8, 0x483778, 0x8c7cb8, 0x4244f8,
    0x41f838, 0x510718, 0x50d778, 0x50fda8, 0x50eed0, 0x510800,
    0x4429d8, 0x442a30, 0x442b60, 0x442b90, 0x442c80, 0x442d48, 0x442dc8,
    0x442e90, 0x4426e0, 0x442670, 0x442750, 0x442f28, 0x4449c8, 0x4449b8,
    0x4449f8, 0x443720, 0x4437d0, 0x443870, 0x444de8,
    0x503ba0, 0x503c90, 0x503d38, 0x503e68, 0x503c28,
    0x50e430, 0x510348, 0x5100f8, 0x510560, 0x510ab8, 0x510c00, 0x50df10,
    0x50d9c0, 0x50dc10, 0x50dd10, 0x882b20, 0x882860, 0x8a20a8, 0x8a49a0,
    0x87e140, 0x50fe78, 0x882808,
)
# Selectors inferred from the pseudocode. Verify each branch against the EE
# instructions below, including the hidden length argument lost at 00420444.
CASES = {
    0x0d: (0x41cc00, 0x41bcb0, "world and local state initialization"),
    0x3c: (0x41d314, 0x4167b8, "inventory decrement"),
    0x7c: (0x41e214, 0x4271b0, "quest display append"),
    0x7d: (0x41e250, 0x427218, "quest display removal"),
    0xb1: (0x41d650, 0x41edb8, "effect actor resolution and timing"),
    0x1402: (0x41dc44, 0x4428c0, "mastery updates"),
}
CLIENT = 0x10000
MASTERY = CLIENT + 0x4ec58


def machine(e):
    m = FrameEE(e)
    m.words = {pc: e.read(pc) for a in ROUTINES for pc in e.body(a)}
    # The contiguous Ghidra body size ends one word before the return delay
    # slot. Recover the stack restore directly from the checked image.
    check(e.read(0x4204d4) == 0x03e00008 and e.read(0x4204d8) == 0x27bd0080,
          "receive epilogue")
    m.words[0x4204d8] = e.read(0x4204d8)
    check(e.read(0x442fb0) == 0x03e00008 and e.read(0x442fb4) == 0x27bd0050,
          "mastery lookup epilogue")
    m.words[0x442fb4] = e.read(0x442fb4)
    return m


def dispatch(m, e, selector):
    """Exercise one synthetic, already-decoded selector through the two levels."""
    expected, target, _ = CASES[selector]
    check(e.target(expected) == target, "case target")
    receive = iter([0x80200, 0])
    seen = []

    def result(value):
        return lambda r: r.__setitem__(2, value)

    def read(r):
        if r[31]-8 == 0x41c4a0:
            check(tuple(m.read(r[4]+i) for i in (4, 8, 12)) == (0x80400, 0x160, 0x160),
                  "data and length arguments")
            check(r[6:8] == [2, 1], "selector width")
            value = selector
        else:
            value = 0
        m.store(r[5], value, r[6]*r[7])

    def observe(r):
        seen.append(r[31]-8)
        check(r[4] == (MASTERY if target == 0x4428c0 else CLIENT), "case receiver")

    m.hooks = {
        0x8d45d8: lambda r: r.__setitem__(2, next(receive)),
        0x8d74d8: result(0), 0x8d7430: result(0xfb),
        0x8d7438: result(0x80400), 0x8d7440: result(0x160),
        0x8d7410: lambda r: seen.append(r[31]-8),
        0x503ba0: read, 0x503c90: result(0), 0x503e68: result(0), target: observe,
    }
    m.store(CLIENT+0x7560, 0x80000)
    m.run(0x420290, CLIENT)
    check(seen == [expected, 0x42047c], "handler, then message destruction")


def index(e):
    m = machine(e)
    cases = []
    for selector, (site, target, role) in CASES.items():
        dispatch(m, e, selector)
        cases.append(dict(selector=hex(selector), site=hx(site), target=hx(target), inferred=role))

    def trace(sites):
        return [dict(function=hx(e.owner(pc)), site=hx(pc), target=hx(e.target(pc)),
                     label=e.name(e.target(pc))) for pc in sites]

    def table(base, start, size):
        return {hex(start+i): hx(e.pointer(base+i*4)) for i in range(size)}

    actor = {}
    for head in (0x53ec80, 0x53f458):
        actor[hx(head)] = {hex(s): hx(e.pointer(head+s)) for s in (12, 20, 28, 36, 44)}
    check(e.read(0x41fa78) & 65535 == 44 and e.read(0x41fa7c) & 0xfc00003f == 9,
          "stream slot")
    check(e.pointer(0x526b40+0x74) == 0x419870 and
          [e.read(p) for p in range(0x419870, 0x419880, 4)] ==
          [0x3c020004, 0x3442ec58, 0x03e00008, 0x00821021], "mastery accessor")
    return dict(inputs=e.hashes, scope="linked CLIENT and SUPPORT only, synthetic state",
                outer_switch=table(0x526210, 0xf8, 8),
                mastery_switch=table(0x5286c0, 1, 9), actor_tables=actor,
                verified_selector_cases=cases,
                selector_trace={"steps": m.steps, "distinct_pcs": len(m.visited)},
                direct_calls={
                    "frame": trace([0x4134a0, 0x4204ac, 0x420444, 0x420474, 0x42047c]),
                    "actors": trace([0x41f31c, 0x41fa14, 0x51076c, 0x510790, 0x5107a8,
                                     0x50e7b0, 0x50db2c, 0x50db9c, 0x50dbdc]),
                    "effects": trace([0x41ee18, 0x41ee44, 0x41ee6c, 0x41eeec, 0x41ef10]),
                    "quest": trace([0x41be9c, 0x41bed4, 0x427294, 0x4d2210, 0x4d224c, 0x4d1f10]),
                    "world": trace([0x41bef4, 0x41bf4c, 0x41bfd0, 0x41c048, 0x41c0a0, 0x41c160]),
                    "inventory": trace([0x416814]),
                    "mastery": trace([0x442850, 0x442944, 0x442aa0, 0x442ab4, 0x442ae0,
                                      0x442b1c, 0x442b3c, 0x483490, 0x4834ac, 0x424500]),
                })


if __name__ == "__main__":
    report = index(Evidence())
    (OUT / "world.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
    print(len(report["verified_selector_cases"]), "client selector cases", report["selector_trace"])
