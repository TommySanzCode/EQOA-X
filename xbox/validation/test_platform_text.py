"""Stage the real local Xbox launcher sources, then check them on the host."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
XBOX = HERE.parent
NATIVE = XBOX.parent / "reverse_engineering/native_prototype"
SOURCE = NATIVE / "frontend_iteration9b"
DICTIONARY = XBOX / "content/ui_data.hpp"
sys.path.insert(0, str(XBOX))
from boot.platform_text import stage_client_words
from boot.stage import stage

LEGACY = re.compile(r'PS2|PlayStation|DUALSHOCK|memory card|Network Access Disc|controller port', re.I)


def words(path):
    head, block = path.read_bytes().split(b"constexpr const char *words[]={")
    rows, rest = block.split(b"};", 1)
    return head, [json.loads(s[:-1]) for s in rows.splitlines()], rest


def boot_words(source):
    records = {}
    for name in ("memory_words.hpp", "generated/startup_memory_words.hpp",
                 "options_words.hpp", "play_words.hpp"):
        content = (source / "native" / name).read_text()
        for number, text in re.findall(r'case ([^:]+):\s*return (".*");', content):
            records[name, int(number, 0)] = json.loads(text)
    ctrl = (source / "native/controller_startup.cpp").read_text()
    records["controller", 0x716] = json.loads(ctrl.split("return ", 1)[1].split(";", 1)[0])
    return records


class PlatformText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        stage(cls.work, NATIVE, lambda p: p.as_posix())
        cls.staged = cls.work / "tree/frontend_iteration9b"
        cls.client = cls.work / "ui_data.hpp"
        shutil.copyfile(DICTIONARY, cls.client)
        cls.count = stage_client_words(cls.client)

    def test_world_dictionary(self):
        h, old, t = words(DICTIONARY)
        head, new, tail = words(self.client)
        self.assertEqual((head, tail), (h, t))
        self.assertEqual(len(old), 1816)
        changed = [i for i, (a, b) in enumerate(zip(old, new, strict=True)) if a != b]
        self.assertEqual(len(changed), self.count)
        self.assertEqual(len(changed), 42)
        for i in changed:
            self.assertRegex(old[i], r'(?i)PS2|PlayStation|DUALSHOCK|network configuration|3,000|Format failed|\|[xt]')
            self.assertEqual(old[i].count("%S"), new[i].count("%S"))
        for text in new:
            self.assertNotRegex(text, LEGACY)
            self.assertNotRegex(text, r"\|[xt]")
        self.assertIn("Press A to disconnect or B to stay connected", new[0x4bc])
        self.assertIn("Press A", new[0x573])
        self.assertIn("press A", new[0x716])
        self.assertEqual(new[0x715], old[0x715])  # trademark

    def test_launcher(self):
        old, new = boot_words(SOURCE), boot_words(self.staged)
        self.assertEqual(old.keys(), new.keys())
        src, dst = words(DICTIONARY)[1], words(self.client)[1]
        changed = set()
        for key, text in new.items():
            n = key[1]
            self.assertNotRegex(text, LEGACY)
            if old[key] != text:
                self.assertEqual(old[key], src[n])
                self.assertEqual(text.replace("|x", "A"), dst[n])
                changed.add(n)
        self.assertEqual(len(changed), 28)
        self.assertIn("press |x", new["controller", 0x716])
        for name in ("native/startup_assets.cpp", "native/eula.cpp", "native/startup_textures.cpp",
                     "xbox/platform_input.hpp", "assets/assets.cpp"):
            self.assertEqual((self.staged / name).read_bytes(), (SOURCE / name).read_bytes(), name)

    def test_only_button_art_changes_in_renderer(self):
        self.assertEqual((self.staged / "native/pad_icons.h").read_bytes(),
                         (XBOX / "src/pad_icons.h").read_bytes())
        source = (SOURCE / "native/renderer.cpp").read_text()
        staged = (self.staged / "native/renderer.cpp").read_text()
        # Reassemble every section around the two retired circle-drawing helpers
        # and the old key routine. This also protects the fade and font paths.
        prelude, helpers = source.split("namespace {\nvoid shade(")
        _, renderer = helpers.split("void Renderer::clear(")
        draws, old_button = renderer.split("void Renderer::xbox_button(")
        _, postlude = old_button.split("void Renderer::fade(")
        expected = (prelude.replace('#include "renderer.hpp"\n',
                                    '#include "renderer.hpp"\n#include "pad_icons.h"\n')
                    + "void Renderer::clear(" + draws
                    + (XBOX / "boot/pad_button.inc").read_text()
                    + "\nvoid Renderer::fade(" + postlude)
        self.assertEqual(staged, expected)

    def test_dictionary_drift_fails_before_writing(self):
        copy = self.work / "changed/ui_data.hpp"
        copy.parent.mkdir()
        copy.write_bytes(DICTIONARY.read_bytes().replace(b"DUALSHOCK", b"unknown"))
        before = copy.read_bytes()
        with self.assertRaisesRegex(ValueError, "Unexpected original"):
            stage_client_words(copy)
        self.assertEqual(copy.read_bytes(), before)

    def test_launcher_draw_and_input(self):
        compiler = shutil.which("g++") or "C:/msys64/mingw64/bin/g++.exe"
        if not Path(compiler).is_file():
            self.skipTest("Host g++ unavailable")
        # Reuse the staged renderer and its actual wrap, glyph dispatch and
        # button advance code without running the console process.
        runtime = (self.work / "runtime.cpp").read_text()
        functions = runtime[runtime.index("void rich_text("):runtime.index("std::int64_t startup_now(")]
        (self.work / "staged_text.inc").write_text(functions)
        local = self.staged / "native"
        binary = self.work / "host_text.exe"
        env = dict(os.environ)
        env["PATH"] = str(Path(compiler).parent) + os.pathsep + env["PATH"]
        sources = [local / name for name in ("startup_memory_view.cpp", "controller_startup.cpp",
                                                "renderer.cpp", "gs_math.cpp", "startup_textures.cpp")]
        subprocess.run([compiler, "-std=c++17", "-I", str(local), "-I", str(self.work),
                        HERE / "platform_text_check.cpp", *sources, self.staged / "assets/assets.cpp",
                        "-o", binary], env=env, cwd=self.work, check=True)
        subprocess.run([binary], env=env, cwd=self.work, check=True)


if __name__ == "__main__":
    unittest.main()
