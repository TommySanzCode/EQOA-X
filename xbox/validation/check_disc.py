"""Exercise the Xbox PSS read queue with Windows threads and a local disc file."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
if __name__=='__main__':
    gcc=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(gcc.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(prefix='read-',dir=HERE) as tmp:
        test=Path(tmp)/'reader.exe'
        subprocess.run([gcc,'-std=c++17','-O2','-I',HERE.parent/'boot',HERE/'disc_check.cpp',
                        '-o',test],cwd=tmp,env=env,check=True)
        subprocess.run([test,HERE.parents[1]/'extracted/movies/eqoa.pss'],cwd=tmp,env=env,
                       check=True,timeout=60)
