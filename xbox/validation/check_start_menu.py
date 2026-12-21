"""Desktop regression of the actual Xbox Start overlay with synthetic host data."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image
HERE = Path(__file__).resolve().parent
XBOX = HERE.parent
ROOT = XBOX.parent
sys.path.insert(0,str(XBOX))
from boot import menu_art,platform_text


def check(out, hud_only=False):
    src = XBOX/'src'
    assets = ROOT/'reverse_engineering/native_prototype/main_menu/assets'
    compiler = Path('C:/msys64/mingw64/bin/g++.exe')
    with TemporaryDirectory(dir=HERE) as temp:
        work=Path(temp)
        shutil.copyfile(XBOX/'content/ui_data.hpp',work/'ui_data.hpp')
        platform_text.stage_client_words(work/'ui_data.hpp')
        menu_art.stage(work)
        # Include the production scrolling and glyph blitter without the
        # unrelated name tags, spell buttons and 3D HUD state.
        hud=(src/'field_hud.inc').read_text()
        (work/'font.inc').write_text(hud[:hud.index('// The texture covers')]+'}\n')
        dialog=(src/'dialog_display.inc').read_text()
        (work/'paragraph.inc').write_text('namespace dialog_display { using field_display::top;\n'
            +dialog[dialog.index('struct Paragraph {'):dialog.index('void draw(Canvas &c)')]+'}\n')
        env=dict(os.environ,PATH=str(compiler.parent)+';'+os.environ['PATH'])
        subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wno-misleading-indentation',
                        '-I',work,'-I',assets,'-I',src,HERE/('check_hud09a.cpp' if hud_only else 'check_start_menu.cpp'),
                        '-o',work/'check.exe'],check=True,env=env)
        subprocess.run([work/'check.exe',XBOX/'dist/playtests/Build-05/EQOA/data/ui.pix'],
                       cwd=work,check=True,env=env)
        if out:
            out.mkdir(exist_ok=True)
            for path in work.glob('*.bgra'):
                img=Image.frombytes('RGBA',(640,480),path.read_bytes(),'raw','BGRA')
                img.save(out/(path.stem+'.png'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--hud-only', action='store_true', help='09a in-game overlays and input only')
    args=parser.parse_args()
    check(args.out,args.hud_only)
