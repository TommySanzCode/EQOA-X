"""Verify that the shared header matches the supplied PNGs and test Canvas on Windows."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys


HERE = Path(__file__).resolve().parent
XBOX = HERE.parent
MENU = XBOX.parent / 'reverse_engineering/native_prototype/main_menu/assets'
BIN = Path('C:/msys64/mingw64/bin')


def check():
    env = dict(os.environ, PATH=str(BIN) + os.pathsep + os.environ['PATH'])
    subprocess.run([sys.executable, '-B', XBOX/'tools/pack_pad_icons.py', '--check'], check=True)
    subprocess.run([BIN/'gcc.exe', '-std=c11', '-Wall', '-Werror', '-I', XBOX/'src',
                    '-x', 'c', '-fsyntax-only', '-'], check=True, env=env, timeout=30,
                   input=b'#include "pad_icons.h"\nunsigned first(void){return *pad_icon(PAD_ICON_A);}\n')
    with TemporaryDirectory(dir=HERE, prefix='pad-icons-') as temp:
        exe = Path(temp)/'check.exe'
        subprocess.run([BIN/'g++.exe', '-std=c++17', '-O2', '-I', XBOX/'src',
                        '-I', XBOX/'content', '-I', MENU, HERE/'check_pad_icons.cpp',
                        '-o', exe], check=True, env=env, timeout=60)
        subprocess.run([exe], check=True, env=env, timeout=15)


if __name__ == '__main__':
    check()
