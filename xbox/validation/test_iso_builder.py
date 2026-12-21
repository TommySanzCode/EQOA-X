"""Small regression checks. No ISO, network, installed server or Xbox needed."""
import hashlib
from pathlib import Path
import json
import sys
import tempfile
import unittest

XBOX = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(XBOX))
import from_iso
from boot import menu_art


class BuilderTests(unittest.TestCase):
    def test_input_set(self):
        paths = list(from_iso.inputs(XBOX.parent))
        self.assertEqual(len(set(paths)), len(paths))
        names = {str(path) for path in paths}
        self.assertTrue({"tools/disc.py", "xbox/conversion/layout.csv",
                         "reverse_engineering/native_prototype/environment_scene/environment.hpp",
                         "xbox/validation/masks14i.rs", "xbox/host/src/bin/interface.rs"} <= names)
        for path in paths:
            self.assertFalse({"vendor", "local", "references", "extracted", "dist", "analysis"} & set(path.parts))
            self.assertNotIn(path.suffix.lower(), {".iso", ".db", ".exe", ".xbe", ".pem", ".key", ".elf", ".bin"})

    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            file = root / "xbox/conversion/inputs.txt"
            file.parent.mkdir(parents=True)
            for invalid in ("../a", "C:/a", "/x", "a\\b"):
                file.write_text(invalid)
                with self.assertRaises(ValueError):
                    list(from_iso.inputs(root))

    def test_reject_menu_mismatch(self):
        with self.assertRaises(ValueError):
            menu_art.titles("constexpr Item menu0[]={\n{1,2,3},\n};")

    def test_reference_set(self):
        files = json.loads((XBOX / "iso_world.json").read_text())
        self.assertEqual(sum(x.startswith("xbox/dist/EQOA/data/") for x in files), 83)
        for i in range(6):
            self.assertIn(f"xbox/dist/EQOA/data/g{i}.flr", files)
        self.assertIn("xbox/dist/EQOA/data/w6.map", files)
        self.assertEqual(files["xbox/dist/EQOA/data/w4.pfx"], hashlib.sha256(b"").hexdigest())

    def test_transfer_is_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            player = root / "xbox/dist/EQOA"
            player.mkdir(parents=True)
            manifest = {}
            for i in range(196):
                name = f"asset{i}.test"
                data = str(i).encode()
                (player / name).write_bytes(data)
                manifest[name] = hashlib.sha256(data).hexdigest()
            (player.parent / "transfer.json").write_text(json.dumps(manifest))
            dest = root / "ready"
            asset = player / "asset195.test"
            asset.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                from_iso.publish(root, dest)
            self.assertFalse(dest.exists())
            asset.write_bytes(b"195")
            from_iso.publish(root, dest)
            self.assertEqual(len((dest / "SHA256SUMS.txt").read_text().splitlines()), 196)
            with self.assertRaises(FileExistsError):
                from_iso.publish(root, dest)


if __name__ == "__main__":
    unittest.main()
