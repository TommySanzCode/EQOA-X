"""Test the same staged playback loop on a fake clock and display."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os,subprocess,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from boot.timing import movie_unit
from boot.stage import substitute
from build import NATIVE
if __name__=='__main__':
    app=NATIVE/'frontend_iteration9b/xbox'
    gxx=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(gxx.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE,prefix='timing-') as temp:
        work=Path(temp)
        movie_unit(work,app,substitute)
        exe=work/'player.exe'
        subprocess.run([gxx,'-std=c++17','-O2','-I',app,'-I',HERE.parent/'boot',
                        HERE/'check_player.cpp',work/'movie_player.cpp','-o',exe],env=env,check=True,timeout=45)
        subprocess.run([exe],env=env,check=True,timeout=30)
