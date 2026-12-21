"""Desktop capture of the Xbox counter windows, using synthetic data and the staged disc UI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
XBOX = HERE.parent
SRC = XBOX / 'src'
OUT = HERE / 'runs/bank0.14.10'
sys.path.insert(0, str(XBOX))
from boot import menu_art, platform_text


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    compiler = Path('C:/msys64/mingw64/bin/g++.exe')
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ['PATH'])
    assets = XBOX.parent / 'reverse_engineering/native_prototype/main_menu/assets'
    with TemporaryDirectory(dir=OUT) as folder:
        work = Path(folder)
        shutil.copyfile(XBOX / 'content/ui_data.hpp', work / 'ui_data.hpp')
        platform_text.stage_client_words(work / 'ui_data.hpp')
        menu_art.stage(work)
        # Use the same glyph blitter and layer definitions as the field renderer.
        hud = (SRC / 'field_hud.inc').read_text()
        (work / 'font.inc').write_text(hud[:hud.index('// The texture covers')] + '}\n')
        field = (SRC / 'field.cpp').read_text()
        (work / 'layers.inc').write_text(field[field.index('enum class Page'):field.index('struct Game {')])
        dialog = (SRC / 'dialog_display.inc').read_text()
        (work / 'dialog.inc').write_text(
            'namespace dialog_display { using field_display::top;\n'
            + dialog[dialog.index('struct Paragraph {'):dialog.index('void draw(Canvas &c)')]
            + '}\n' + field[field.index('extern "C" void format_notice('):field.index('extern "C" void game_init(')])
        subprocess.run([compiler, '-std=c++17', '-O2', '-Wall', '-Wno-misleading-indentation',
                        '-I', work, '-I', assets, '-I', SRC, HERE / 'check_bank_ui_0_14_10.cpp',
                        '-o', work / 'check.exe'], cwd=work, env=env, check=True)
        subprocess.run([work / 'check.exe', XBOX / 'dist/playtests/Build-05/EQOA/data/ui.pix'],
                       cwd=work, env=env, check=True)
        seen = set()
        for path in sorted(work.glob('*.bgra')):
            pixels = path.read_bytes()
            assert len(pixels) == 640 * 480 * 4 and pixels not in seen, path.name
            seen.add(pixels)
            page = Image.frombytes('RGBA', (640, 480), pixels, 'raw', 'BGRA')
            page.convert('RGB').save(OUT / (path.stem + '.png'))
        assert len(seen) >= 12
        print(f'PASS {len(seen)} distinct 640x480 desktop captures in {OUT}')


if __name__ == '__main__':
    run()
