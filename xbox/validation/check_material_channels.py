"""Check the channel lookup against unoptimized scalar divisions."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess

HERE=Path(__file__).resolve().parent


def run(src,compiler):
    env=dict(os.environ,PATH=str(compiler.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE,prefix='channels-') as d:
        exe=Path(d)/'channel-test.exe'
        subprocess.run([compiler,'-std=gnu11','-O2','-Wall','-Werror','-fno-fast-math',
                        '-ffp-contract=off','-I',src,HERE/'check_material_channels.c','-o',exe],
                       env=env,check=True,timeout=30)
        subprocess.run([exe],env=env,check=True,timeout=65)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--src',type=Path,default=HERE)
    p.add_argument('--compiler',type=Path,default=Path('C:/msys64/mingw64/bin/gcc.exe'))
    a=p.parse_args()
    run(a.src,a.compiler)
