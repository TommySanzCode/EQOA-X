"""Offline differential checks at the two UI evidence boundaries."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_systems import EE, OBJ
from tools import ui_gap


class UI(EE):
    def read(self, a, n=4):
        if a == 0xc9b828 and n == 4:
            return self.e.read(a)
        return super().read(a, n)


class Gaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = ui_gap.UIEvidence()

    def test_report(self):
        self.assertEqual(ui_gap.report(self.e),
                         json.loads((ui_gap.OUT/"ui_gap.json").read_bytes()))

    def test_texture_lookup(self):
        cpu = UI(self.e)
        def strcmp(r):
            name = self.e.literal(r[5])
            value = bytes(cpu.mem[r[4]:r[4]+32]).split(b"\0", 1)[0].decode("ascii")
            # Distinguish strcmp and strcasecmp by linked call word.
            if self.e.read(r[31]-8) == 0x0c04cb94:
                name, value = name.lower(), value.lower()
            r[2] = int(name != value)
        cpu.hooks[0x1331c0] = cpu.hooks[0x132e50] = strcmp
        for name, expected in (("LoginPlaqueLeft", 0x94), ("LoginPlaqueTile", 0xa7),
                               ("loginplaquetile", 0xa7)):
            cpu.mem[OBJ:OBJ+len(name)+1] = name.encode()+b"\0"
            self.assertEqual(cpu.run(0xc0db90, OBJ), expected)
        for index in (*range(252), 252, -1):
            self.assertEqual(cpu.run(0x8c4b48, index), ui_gap.TABLE+36*(index if 0 <= index < 252 else 0))
        entry = cpu.run(0x8c4b48, 0xa7)
        self.assertEqual(self.e.read(entry+4), 31)
        # Start after UTF-16LE BOM handling. Run the original table fixup and
        # lookup on the complete disc text including empty tab-separated cells.
        raw = (ui_gap.DISC/"DATA/TEXTURES.TXT").read_bytes()
        self.assertEqual(raw[:2], b"\xff\xfe")
        cpu.mem[0x1000:0x1000+len(raw)] = raw[2:]+b"\0\0"
        cpu.store(OBJ+8, 0x1000)
        def length(r):
            self.assertEqual(r[4], 0x1000)
            r[2] = len(raw)//2-1
        def allocate(r):
            self.assertLessEqual(r[4], 0x1000)
            r[2] = 0x3000
        def clear(r):
            self.assertEqual(r[4:6], [0x3000, 0])
            cpu.mem[0x3000:0x3000+r[6]] = bytes(r[6])
            r[2] = 0x3000
        cpu.hooks.update({0x809378: length, 0x8e0ad8: allocate, 0x130b70: clear})
        self.assertEqual(cpu.run(0x8c0660, OBJ), 0)
        for col, name in enumerate(("LoginPlaqueTile", "", "LoginPlaqueTile")):
            ptr = cpu.run(0x8c0408, OBJ, 31, col)
            self.assertEqual(cpu.mem[ptr:ptr+2*len(name)+2], (name+"\0").encode("utf-16le"))
        text = (self.e.literal(0x909460) % "LoginPlaqueTile").encode("ascii")+b"\0"
        cpu.mem[0x5000:0x5000+len(text)] = text
        self.assertEqual(cpu.run(0x808538, 0x5000), 0x77a79c3c)

    def test_end_tag_and_strict_return(self):
        for filename in ("ChangeCC.xml", "ChangeCC2.xml"):
            raw = (ui_gap.OUT.parent/"assets/station/data/ui"/filename).read_bytes()
            error = ui_gap.malformed(raw)
            expected = error["open_elements"][-1][0] if error else "PS2GUIPage"
            closing = raw[raw.rindex(b"</PS2GUIPage>"):]
            cpu = UI(self.e)
            events = []
            ctx, source, table, open_name, close_name, buf = OBJ, 0x600, 0x700, 0x800, 0x900, 0x1000
            for a, v in ((ctx, table), (ctx+8, 0x2000), (ctx+12, 1), (ctx+0x24, source),
                         (ctx+0xac, open_name), (table+0x58, 0x20000), (table+0x3c, 0x20004),
                         (source+0x10, buf), (source+0x14, buf+len(closing))):
                cpu.store(a, v)
            cpu.mem[open_name:open_name+len(expected)] = expected.encode("ascii")
            cpu.mem[buf:buf+len(closing)] = closing
            def read_name(r):
                start = cpu.read(source+0x10)
                self.assertEqual(start, buf+2)
                end = cpu.mem.index(ord(">"), start)
                cpu.mem[close_name:close_name+end-start] = cpu.mem[start:end]
                cpu.store(source+0x10, end)
                r[2] = close_name
            def mismatch(r):
                self.assertEqual(r[5:8], [0xcb6218, open_name, close_name])
                events.append("mismatch")
            def empty(r):
                r[2] = 0
            cpu.hooks.update({0xc67360: empty, 0xc52f50: read_name, 0xc50f00: empty,
                              self.e.read(0xc9b828): empty, 0xc50d90: empty, 0xc50ea0: empty,
                              0x20000: mismatch, 0x20004: lambda r: events.append("end")})
            cpu.run(0xc5e940, ctx)
            self.assertIn(0xc52530, cpu.visited)
            self.assertEqual(events, ["mismatch" if error else "end"])
            self.assertEqual((cpu.read(ctx+0x60), cpu.read(ctx+12), cpu.read(ctx+0xd4)),
                             (0x4c, 0, 1) if error else (0, 1, 0))

            # Reuse the actual flags above in the document wrapper. The full
            # tokenizer, document construction and tree walk are outside this test.
            def create(r):
                r[2] = ctx
            def release(r):
                self.assertEqual(r[4], 0x2000)
                events.append("release")
            def root(r):
                self.assertEqual(r[4], 0x2000)
                r[2] = 0x2400
            cpu.hooks.update({0xc64cc8: create, 0xc61328: empty, 0xc6c0e8: release,
                              0xc69010: empty, 0xc6e918: root,
                              0xc3e5d0: lambda r: events.append("walk")})
            self.assertEqual(cpu.run(0xc3e698, 0x3000, buf, len(closing)), int(bool(error)))
            self.assertEqual(events, ["mismatch", "release"] if error else ["end", "walk", "release"])
            self.assertEqual(cpu.read(ctx+8), 0 if error else 0x2000)


if __name__ == "__main__":
    unittest.main()
