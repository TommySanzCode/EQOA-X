"""Stress the exact vertex residency code against independent simulated memory."""
from pathlib import Path
import argparse
import os
import subprocess
from tempfile import TemporaryDirectory
HERE=Path(__file__).resolve().parent


def run(root,compiler):
    env=dict(os.environ,PATH=str(compiler.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE,prefix='reuse-') as folder:
        exe=Path(folder)/'pages.exe'
        opts=['-DGAP'] if (root/'page_gap.h').exists() else []
        subprocess.run([compiler,*opts,'-std=gnu11','-O2','-Wall','-Werror','-I',root,
                        HERE/'check_scenery_pages.c','-o',exe],check=True,timeout=45,env=env)
        subprocess.run([exe],env=env,check=True,timeout=60)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--src',type=Path,default=HERE)
    parser.add_argument('--compiler',type=Path,default=Path('C:/msys64/mingw64/bin/gcc.exe'))
    args=parser.parse_args()
    run(args.src,args.compiler)
