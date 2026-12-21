"""Check the Xbox form tables against the owner's recovered CLIENT module.

Offsets of the keyboard, class and race records are derived independently.
Code addresses here are those of the reference, not the synthetic analysis ELF.
"""
import ast
import hashlib
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / "reverse_engineering/module_research/recovered_AUT/CLIENT.REL"
RECORD = ROOT / "xbox/validation/runs/boot-focus/fix08c/records/reviewed"


def array(source, label):
    found = re.search(r"\b" + label + r"\[\d*\]\s*=\s*\{(.*?)\};", source, re.S)
    return ast.literal_eval("[" + found[1].replace("{", "(").replace("}", ")") + "]")


def verify():
    raw = CLIENT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "ad8c8326059d36ae9dfa45c31c2acaed67945ec70c1b19655ad35d5a30d6c1e0"
    form = (RECORD / "creation.inc").read_text()
    rows = array((RECORD / "field.cpp").read_text(), "rows")
    order = array(form, "order")
    help_ids = array(form, "raceHelp")
    grid = bytes(ord(k) if isinstance(k, str) else k for k in array(form, "keymap"))
    assert len(grid) == 66 and sorted(order) == list(range(15))
    assert len(rows) == len(help_ids) == 11
    classes = b"".join(struct.pack("<ii", job, 380+job) for job in order)
    races = b"".join(struct.pack("<4i", race, city, city+458 if city else -1, desc)
                     for (race, city, home), desc in zip(rows, help_ids))
    bases = set()
    for addr, block in ((0xcd7548, grid), (0xce3490, classes), (0xce3e98, races)):
        assert raw.count(block) == 1, hex(addr)
        bases.add(addr - raw.index(block))
    assert bases == {0xbb4980}
    base = bases.pop()

    def at(address, fmt):
        return struct.unpack_from("<" + fmt, raw, address-base)

    homes = [at(0xce4270 + 16*i, "4i") for i in range(11)]
    assert sorted(row[:3] for row in homes) == sorted(rows)
    for i in range(7):
        assert at(0xce3508 + 12*i, "3i") == (i, 248+i, 202+i)
    assert list(at(0xce4260, "7H")) == list(range(248, 255))
    # Validate: sltiu v0,v0,4. Activate: li a1,13 for the edit buffer,
    # including the trailing NUL. These are the unrelocated instructions.
    assert at(0xc2a288 + 11*4, "I") == (0x2c420004,)
    assert at(0xc2a340 + 9*4, "I") == (0x2405000d,)
    print("Matched 66 edit keys, 15 jobs, 11 race/city rows, 11 homes, 7 attributes and both name length constants.")


if __name__ == "__main__":
    verify()
