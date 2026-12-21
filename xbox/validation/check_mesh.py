"""Check Xbox vertex sharing against every installed mesh in the player folder."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,os,subprocess
HERE=Path(__file__).resolve().parent
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',nargs='?',type=Path,default=HERE.parent/'dist/EQOA/data')
    a=p.parse_args()
    gxx=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(gxx.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE,prefix='mesh-') as tmp:
        exe=Path(tmp)/'verify.exe'
        subprocess.run([gxx,'-std=c++17','-O2','-I',HERE.parent/'src',HERE/'check_mesh.cpp','-o',exe],
                       env=env,check=True,timeout=45)
        subprocess.run([exe],cwd=a.data,env=env,check=True,timeout=180)
