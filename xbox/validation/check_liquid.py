"""Check the local Halas crossing on packed media using the desktop movement code."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
XBOX=HERE.parent
SRC=XBOX/'src'
TOOLS=Path('C:/msys64/mingw64/bin')
ENV=dict(os.environ,PATH=str(TOOLS)+';'+os.environ['PATH'])

def run(test,out):
    native=XBOX.parent/'reverse_engineering/native_prototype'
    cmd=[TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX',
         '-DWIN32_LEAN_AND_MEAN','-I',HERE,'-I',test,'-I',SRC,'-I',XBOX/'input',
         '-I',native/'zone_walk_link','-I',XBOX.parent/'include',HERE/'check_liquid.cpp',
         SRC/'media.cpp',SRC/'walk_bridge.cpp',SRC/'sky.cpp','-o',out]
    if test!=SRC:cmd.insert(1,'-DBEFORE_WATER')
    subprocess.run(cmd,check=True,env=ENV,timeout=120)
    subprocess.run([out],cwd=XBOX/'dist/EQOA',env=ENV,check=True,timeout=120)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before',type=Path,help='Optional archived pre-water region.cpp')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
        temp=Path(tmp)
        if args.before:
            source=args.before.read_bytes()
            if hashlib.sha256(source).hexdigest()!='27fbf7c16658f739c417d80c3ddec92e0605ba1e1df824ea22b44973e0caeed7':
                parser.error('Expected the archived unmodified region.cpp')
            (temp/'region.cpp').write_bytes(source)
            print('Before water fix',flush=True)
            run(temp,temp/'before.exe')
        print('Current movement',flush=True)
        run(SRC,temp/'current.exe')
