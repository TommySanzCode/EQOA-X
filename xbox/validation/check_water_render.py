"""Replay the room / actor / water order without a server or a console."""
from check_liquid import HERE, XBOX, SRC, TOOLS, ENV
import subprocess
import tempfile
from pathlib import Path

if __name__=='__main__':
    native=XBOX.parent/'reverse_engineering/native_prototype'
    with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
        out=Path(tmp)/'water.exe'
        cmd=[TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
             '-DNOMINMAX','-DWIN32_LEAN_AND_MEAN','-I',HERE,'-I',SRC,'-I',XBOX/'input',
             '-I',native/'zone_walk_link','-I',XBOX.parent/'include',HERE/'check_water_render.cpp',
             SRC/'media.cpp',SRC/'walk_bridge.cpp',SRC/'sky.cpp','-o',out]
        subprocess.run(cmd,check=True,env=ENV,timeout=120)
        subprocess.run([out],cwd=XBOX/'dist/EQOA',env=ENV,check=True,timeout=120)
