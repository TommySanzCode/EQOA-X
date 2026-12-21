"""Run the client's two texture binding paths on the host with pbkit writes recorded."""
from pathlib import Path
import os
import subprocess
import argparse
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'
PBKIT = HERE.parents[1] / 'reverse_engineering/vendor/nxdk/lib/pbkit'


def section(text, start, stop):
    pos = text.index(start)
    return text[pos:text.index(stop, pos)]


def main():
    gcc = Path('C:/msys64/mingw64/bin/gcc.exe')
    env = dict(os.environ, PATH=str(gcc.parent) + os.pathsep + os.environ['PATH'])
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--renderer',type=Path,default=SRC)
    renderer=parser.parse_args().renderer.resolve(strict=True)
    video = (renderer / 'video.c').read_text()
    options=['-DTEST_NEAR_LAYERS'] if 'texture_filter(kind,s,levels)' in video else []
    if 'actor_texture_pass(' in video:options.append('-DTEST_ACTOR_LAYERS')
    ui = (SRC / 'overlay.inc').read_text()
    with TemporaryDirectory(dir=HERE, prefix='texture-') as tmp:
        folder = Path(tmp)
        lookup='void *v=texture_address(kind,s'
        if lookup+',ink);' in video:options.append('-DTEST_TEXTURE_INK')
        (folder / 'material.inc').write_text(section(video, lookup, 'unsigned tests='))
        (folder / 'coverage.inc').write_text(section(video, 'unsigned tests=', 'float rgba[16]='))
        (folder / 'faces.inc').write_text(section((renderer/'gpu_setup.inc').read_text(),
            'p = pb_push1(p,NV097_SET_FRONT_FACE,', '// field.vp writes the fog'))
        (folder / 'ui.inc').write_text(section(ui, '#define UI_WIDTH', 'static unsigned *ui_texture;').split('#include')[0] +
                                       section(ui, 'p=pb_push2(p,NV097_SET_TEXTURE_OFFSET', 'pb_end(p);'))
        (folder / 'sprite.inc').write_text(section(video, 'static void sprite_material(', '\n}')+'\n}')
        exe = folder / 'check.exe'
        subprocess.run([gcc, '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', *options, '-I', renderer, '-I', SRC,
                        '-I', PBKIT, '-I', folder, HERE / 'check_texture_commands.c', '-o', exe],
                       env=env, check=True, timeout=35)
        subprocess.run([exe], env=env, check=True, timeout=10)


if __name__ == '__main__':
    main()
