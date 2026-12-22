"""Small regression checks. No ISO, network, installed server or Xbox needed."""
import hashlib
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

XBOX = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(XBOX))
import extra_worlds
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

    def test_community_reference_set(self):
        composed = extra_worlds.reference()
        expected = {"data/worlds.bin"}
        for world in range(10, 22):
            expected.update(f"data/g{world}.{ext}" for ext in ("flr", "geo", "tex"))
            expected.update(f"data/w{world}.{ext}" for ext in ("evt", "geo", "grid", "idx", "map", "pfx", "tex"))
        self.assertEqual(set(composed), expected)
        for digest in composed.values():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")

    def test_transfer_is_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            player = root / "xbox/dist/EQOA"
            player.mkdir(parents=True)
            manifest = {}
            # The six original worlds and shared client files contribute 196
            # files. Include every community stream and the world index.
            names = [f"asset{i}.test" for i in range(196)] + sorted(extra_worlds.reference())
            self.assertEqual(len(names), 317)
            for i, name in enumerate(names):
                (player / name).parent.mkdir(exist_ok=True)
                data = str(i).encode()
                (player / name).write_bytes(data)
                manifest[name] = hashlib.sha256(data).hexdigest()
            (player.parent / "transfer.json").write_text(json.dumps(manifest))
            dest = root / "ready"
            asset = player / "data/worlds.bin"
            original = asset.read_bytes()
            asset.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                from_iso.publish(root, dest)
            self.assertFalse(dest.exists())
            asset.write_bytes(original)
            # Reproduce the transient sharing problem seen at the final
            # rename on Windows without holding any real user files open.
            rename = Path.rename
            attempts = []
            def busy(source, target):
                attempts.append(target)
                if len(attempts) <= 2:
                    err = PermissionError("scanning")
                    err.winerror = (5, 32)[len(attempts)-1]
                    raise err
                return rename(source, target)
            with patch.object(Path, "rename", busy), patch.object(from_iso.time, "sleep"):
                from_iso.publish(root, dest)
            self.assertEqual(attempts, [dest] * 3)
            self.assertEqual(len((dest / "SHA256SUMS.txt").read_text().splitlines()), len(names))
            self.assertEqual((dest / "EQOA/data/worlds.bin").read_bytes(), original)
            with self.assertRaises(FileExistsError):
                from_iso.publish(root, dest)


if __name__ == "__main__":
    unittest.main()
