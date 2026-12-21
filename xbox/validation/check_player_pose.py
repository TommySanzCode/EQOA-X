"""Replay body pose, pure turns and strafes on the client's local Halas media."""
from pathlib import Path
import os
import subprocess
import tempfile
from check_actor_restart import extract

HERE=Path(__file__).resolve().parent
XBOX=HERE.parent
SRC=XBOX/'src'
TOOLS=Path('C:/msys64/mingw64/bin')
ENV=dict(os.environ,PATH=str(TOOLS)+';'+os.environ['PATH'])

def run():
    native=XBOX.parent/'reverse_engineering/native_prototype'
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        work=Path(tmp)
        (work/'actor_reader.inc').write_text(extract((SRC/'actors.cpp').read_text()))
        def build(*cmd):
            subprocess.run(cmd,cwd=work,check=True,env=ENV,timeout=120)
        flags=['-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX',
               '-DWIN32_LEAN_AND_MEAN','-I',HERE,'-I',work,'-I',SRC,'-I',XBOX/'input',
               '-I',native/'zone_walk_link','-I',XBOX.parent/'include']
        units=['actions','set_animation','playback','player','skin']
        build(TOOLS/'gcc.exe','-std=c11',*flags,'-c',*[XBOX.parent/f'src/eqoa_{unit}.c' for unit in units])
        out=work/'verify.exe'
        build(TOOLS/'g++.exe','-std=gnu++17',*flags,HERE/'check_player_pose.cpp',
              SRC/'media.cpp',SRC/'walk_bridge.cpp',SRC/'region.cpp',SRC/'sky.cpp',
              *[work/f'eqoa_{unit}.o' for unit in units],'-o',out)
        subprocess.run([out],cwd=XBOX/'dist/EQOA',env=ENV,check=True,timeout=120)

if __name__=='__main__':
    run()
