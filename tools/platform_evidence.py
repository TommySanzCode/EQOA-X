"""Audit the retail EE memory-card calls against the two MCSERV IRX builds."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from containers import DISC, irx
from map_systems import Evidence, OUT, check, hx, word

BOOT, CARD_RPC = 0x100000, 0x13f088
FRONTIERS = "6a5f1ea44c6a9e2d319278fc536397b1e94ce8afea6c0d9f44c5d3a61c818b9b"


def segments(data):
    ph = word(data, 28)
    size, n = struct.unpack_from("<HH", data, 42)
    for i in range(n):
        kind, pos, va, _, length = struct.unpack_from("<5I", data, ph+i*size)
        if kind == 1:
            yield va, pos, data[pos:pos+length]


class PlatformEvidence(Evidence):
    def __init__(self):
        super().__init__()
        check(self.hashes["Frontiers.elf"] == FRONTIERS, "different Frontiers link")
        self.loads = {va: data for va, _, data in segments((OUT / "Frontiers.elf").read_bytes())}

    def read(self, pc):
        if BOOT <= pc < BOOT + len(self.loads[BOOT]):
            return word(self.loads[BOOT], pc-BOOT)
        return super().read(pc)

    def literal(self, address):
        base = max(a for a in self.loads if a <= address)
        raw = self.loads[base]
        return raw[address-base:raw.index(0, address-base)].decode("ascii")


def dispatch(code, command):
    """Execute comparison tree from MCSERV +358 through the first JAL.

    The prologue has copied a0 to s0. Its side effects and the common
    completion path after +618 are excluded. There are no data loads here.
    """
    r = [0]*32
    r[16] = command
    pc, next_pc = 0x358, 0x35c
    for _ in range(64):
        if pc == 0x618:
            return None
        w = word(code, pc)
        op, s, t = w >> 26, (w >> 21) & 31, (w >> 16) & 31
        imm = ((w & 65535) ^ 32768) - 32768
        here, pc, next_pc = pc, next_pc, next_pc+4
        if w in (0, 0xac23375c):  # nop or store of the busy flag
            continue
        if op == 3:
            check(word(code, pc) == 0 and r[4] == 0x32d0, "unexpected RPC case")
            return (w & 0x3ffffff) << 2
        if op == 2:
            next_pc = (w & 0x3ffffff) << 2
        elif op in (4, 5):
            if (r[s] == r[t]) == (op == 4):
                next_pc = here + 4 + imm*4
        elif op == 15:
            r[t] = (w & 65535) << 16
        elif op == 9:
            r[t] = (r[s] + imm) & 0xffffffff
        elif op == 11:
            r[t] = int(r[s] < (imm & 0xffffffff))
        elif op == 0 and w & 63 == 43:
            r[w >> 11 & 31] = int(r[s] < r[t])
        else:
            raise ValueError(f"unexpected {w:08x} at +{here:04x}")
    raise ValueError("IOP dispatch budget exceeded")


def iop_routes():
    index = {m["path"]: m for m in json.loads((OUT/"iop.json").read_bytes())["modules"]}
    builds, codes = [], []
    for directory in ("MODULES", "NETGUI/MODULES"):
        files = []
        for name in ("MCSERV.IRX", "MCMAN.IRX"):
            path = directory + "/" + name
            raw = (DISC/path).read_bytes()
            meta = irx(path, raw)
            check(meta == index[path], path)
            files.append((raw, meta))
        (raw, service), (_, manager) = files
        (base, pos, code), = segments(raw)
        check(base == 0 and pos == 0xa0, "MCSERV load")
        codes.append(code)
        imports = {t["offset"]-pos+20+i*8: (t["library"], ordinal)
                   for t in service["tables"] if t["kind"] == "import"
                   for i, ordinal in enumerate(t["values"])}
        exports, = [t["values"] for t in manager["tables"]
                    if t["kind"] == "export" and t["library"] == "mcman"]
        check([word(code, a) for a in (0x2fc, 0x300, 0x308, 0x310, 0x31c)] ==
              [0x3c058000, 0x34a50400, 0x24c6033c, 0x24e732d0, 0x0c000430] and
              imports[0x10c0] == ("sifcmd", 17), "registration")
        check(imports[0x10d8] == ("sifcmd", 23) and imports[0x11ac] == ("mcman", 9),
              "write imports")
        routes = {i: a for i in range(256) if (a := dispatch(code, i)) is not None}
        edges = []
        starts = sorted(set(routes.values())) + [0xfb0]
        for cmd, start in sorted(routes.items()):
            end = starts[starts.index(start)+1]
            manager_calls = []
            for pc in range(start, end, 4):
                w = word(code, pc)
                target = (w & 0x3ffffff) << 2
                if w >> 26 in (2, 3) and target in imports:
                    lib, ordinal = imports[target]
                    if lib == "mcman":
                        manager_calls.append({"site": hex(pc), "ordinal": ordinal,
                                              "manager_export": "0x" + exports[ordinal]})
            edges.append({"command": cmd, "handler": hex(start),
                          "direct_manager_calls_in_interval": manager_calls})
        builds.append({"directory": directory, "service": service["sha256"],
                       "manager": manager["sha256"], "manager_exports": len(exports),
                       "stamp": raw[0x1340:0x1350].decode("ascii"), "routes": edges})
    check(codes[0][:0x1270] == codes[1][:0x1270], "service code divergence")
    return builds


def report(e):
    check([e.read(pc) for pc in (0x113674, 0x11367c, 0x113680)] ==
          [0x3c058000, 0x34a50400, 0x0c04fbae], "EE binding")
    services = iop_routes()
    lookup = {x["command"]: x["handler"] for x in services[0]["routes"]}
    requests = []
    for f in e.starts:
        if not 0x1135d0 <= f <= 0x114cc0:
            continue
        calls = [pc for pc in e.body(f) if e.read(pc) == 0x0c000000 | (CARD_RPC >> 2)]
        if not calls:
            continue
        pc, = calls
        # Ghidra supplies the candidate argument list. Confirm the command
        # at each call site with the original immediate loaded into a1.
        expr, = re.findall(r"sceSifCallRpc\(([^)]+)\)", e.blocks[f])
        client, cmd, mode, send, size, reply, length, callback = (int(s, 0) for s in expr.split(","))
        check(any(e.read(a) == (0x24050000 | cmd) for a in range(pc-64, pc+8, 4)), hx(pc))
        requests.append({"wrapper": e.name(f), "site": hx(pc), "command": cmd,
                         "mode": mode, "client": hx(client), "send": hx(send),
                         "send_bytes": size, "reply": hx(reply), "reply_bytes": length,
                         "callback": hx(callback), "iop_handler": lookup.get(cmd)})
    transfers = []
    names = {0x8034f0, 0x804130, 0x8042d0, 0x804398, 0x804450, 0x804528, 0x8045e0}
    literals = {0x100350: 0x15a4c0, 0x40c904: 0x525b88, 0x4aedd4: 0x535c28, 0x4aedf4: 0x535c38,
                0x803d90: 0x905e88, 0x80411c: 0x905e88, 0x8bedec: 0x909448, 0x8beebc: 0x909448,
                0x8c444c: 0x909cc0, 0xa02a80: 0xa088f8, 0xa033a4: 0xa088f8, 0xb01234: 0xb81988,
                0xb0bd9c: 0xb82f48, 0xb0bed0: 0xb82fa8, 0xc1353c: 0xc9fdd8, 0xc29258: 0xcaba40}
    for p in json.loads((OUT/"linked.patches.json").read_bytes()):
        dest = (p["new_word"] & 0x3ffffff) << 2
        if p["type"] == 4 and dest in names:
            a = p["address"]
            transfers.append({"module": p["module"], "site": hx(a), "caller": e.name(e.owner(a)),
                              "service": e.name(dest), "literal_at": hx(literals[a]) if a in literals else None,
                              "literal": e.literal(literals[a]) if a in literals else None})
    return {"image_sha256": FRONTIERS, "service_id": "0x80000400",
            "ee_bind": hx(0x113680), "iop_register": "0x31c", "iop_dispatch": "0x33c",
            "requests": requests, "service_builds": services, "file_calls": transfers,
            "limits": "Synthetic EE addresses. IRX addresses are load-relative. Dispatch follows the first case call only. Import calls are interval candidates. Null literal means unassigned."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = report(PlatformEvidence())
    if args.write:
        path = OUT / "platform_card.json"
        raw = (json.dumps(data, indent=2) + "\n").encode()
        if path.exists():
            check(path.read_bytes() == raw, "refusing to replace a different report")
        else:
            with path.open("xb") as out:
                out.write(raw)
    print(len(data["requests"]), "EE requests,", len(data["file_calls"]), "file call sites")
    for b in data["service_builds"]:
        print(b["stamp"], len(b["routes"]), "cases,", b["manager_exports"], "manager exports")
    print("Unmatched", [r["wrapper"] for r in data["requests"] if r["iop_handler"] is None])


if __name__ == "__main__":
    main()
