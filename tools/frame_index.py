"""Rebuild the frame dispatch evidence from the checked CLIENT/SUPPORT link."""
import json
if __package__:
    from .map_systems import Evidence, OUT, virtual_tables, hx, check
else:
    from map_systems import Evidence, OUT, virtual_tables, hx, check


def frame_index(e):
    tables = virtual_tables(e)
    windows = [r for r in tables if r["name"].startswith("VIWnd")]
    by_ctor = {int(r["table_uses"][0]["function"], 16): r for r in windows}
    check(len(windows) == len(by_ctor) == 74, "window count")
    startup = {}
    for pc, target in e.calls(0x40b718):
        if target not in by_ctor:
            continue
        # sw v0,window_offset(s0) in the allocation check's delay slot.
        w = e.read(pc+12)
        check(w >> 16 == 0xae02, "startup store")
        offset = 0x28000 + (w & 65535)
        row = by_ctor[target]
        table = int(row["table"], 16)
        use, again = row["table_uses"]
        check(int(again["function"], 16) == e.pointer(table+12), "destructor")
        writes = []
        for ref in (use, again):
            site = int(ref["site"], 16)
            reg = e.read(site) >> 16 & 31
            check(e.read(site) >> 26 == 9 and site in e.refs[table], "vtable load")
            store = next(p for p in range(site+4, site+80, 4)
                         if (e.read(p) & 0xfc1fffff) == 0xac000020 | reg << 16)
            writes.append(hx(store))
        startup[offset] = dict(name=row["name"], table=hx(table), field=hex(offset),
                               constructor_call=hx(pc), constructor=hx(target), install_sites=writes,
                               client_store=hx(pc+12), destructor=hx(e.pointer(table+12)),
                               draw_self=hx(e.pointer(table+28)))
    check(len(startup) == 7 and e.read(0x40bc80) == 0x8e023b90 and
          e.read(0x40bc90) == 0xae023d44 and e.target(0x40bc8c) == 0x422c98, "selection")

    roots = [0x40ad18, 0x40b718, 0x40dcb8, 0x413270, 0x41fcb0, 0x413ce0,
             0x413d80, 0x41b040, 0x41b108, 0x422c98, 0x8c7cc0, 0x411b80, 0x40a758]
    sites = {f: [pc for pc in e.body(f) if e.read(pc) & 0xfc00003f == 9] for f in roots}
    teardown = []
    for pc in sites[0x40dcb8]:
        offset = 0x28000 + (e.read(pc+8) & 65535)
        check(e.read(pc+8) >> 16 == 0xae00 and e.read(pc-4) == 0x8c43000c, "delete")
        before = [e.read(p) for p in range(pc-28, pc, 4)]
        check(0x24050003 in before and (0x8e060000 | offset-0x28000) in before, "mode 3")
        startup[offset]["teardown_call"] = hx(pc)
        teardown.append(startup[offset]["name"])
    check(teardown == [r["name"] for r in reversed(list(startup.values()))], "reverse order")
    check(sites[0x413270] == [0x413524, 0x413620, 0x413698] and not sites[0x41fcb0],
          "frame sites")
    check(e.pointer(0x533f98+0x2c) == 0x49f478 and e.pointer(0x533f98+0x24) == 0x49f8d0,
          "Game handlers")
    check(e.pair(0x49f4d8, 0x49f4e0) == 0x533b80 and
          e.read(0x49f4cc) == 0x2623fff7 and e.read(0x49f4d0) == 0x2c62008b, "key switch")
    keys = {}
    for key in range(9, 0x94):
        dest = e.pointer(0x533b80 + (key-9)*4)
        check(dest in e.body(0x49f478), "key target")
        keys.setdefault(hx(dest), []).append(hex(key))
    for pc, table, slot, expected in ((0x413524, 0x526b40, 12, 0x421568),
                                       (0x413698, 0x53ec80, 28, 0x50eed0),
                                       (0x413698, 0x53f458, 28, 0x510800)):
        check(e.pointer(table + slot) == expected and e.read(pc-4) & 65535 == slot,
              "frame callback")
    trace = {}
    for pc in (0x41348c, 0x41fe44, 0x413d00, 0x413db8, 0x8bcec4, 0x8be0cc,
               0x41fecc, 0x41fed8, 0x41ffa8, 0x420034, 0x4200c4, 0x420140, 0x41b1ac,
               0x4201c0, 0x40a798, 0x40a7c0, 0x413c80, 0x413ca8, 0x40abe8,
               0x49c218, 0x411bec, 0x4120dc, 0x412308, 0x412314):
        dest = e.target(pc)
        trace[hx(pc)] = dict(owner=hx(e.owner(pc)), target=hx(dest), label=e.name(dest))
    return dict(inputs=e.hashes, addresses="synthetic linked ELF", startup=list(startup.values()),
                teardown=teardown, indirect_sites={hx(f): list(map(hx, pcs)) for f, pcs in sites.items()},
                direct_calls=trace, windows=len(windows), game_key_down_by_block=keys,
                distinct_targets={slot["role_candidate"]: len({r["slots"][i]["target"]
                                   for r in windows}) for i, slot in enumerate(windows[0]["slots"][:7])})


if __name__ == "__main__":
    report = frame_index(Evidence())
    (OUT / "frame.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
    print(report["windows"], "window tables,", len(report["startup"]), "startup windows")
    print(report["distinct_targets"])
