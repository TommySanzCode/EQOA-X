"""Check the Xbox's reduced placement lists against the full scan in every area."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,os,struct,subprocess,sys
HERE=Path(__file__).resolve().parent

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cameras',type=Path)
    p.add_argument('data',type=Path)
    p.add_argument('--cached',action='store_true')
    a=p.parse_args()
    views=json.loads(a.cameras.read_text())['views']
    if a.data.name!='data' or len(views)!=251:p.error('Use all regions and a complete data directory')
    if not a.cached:subprocess.run([sys.executable,'-B',HERE/'walk_test.py','--storage'],check=True)
    env=dict(os.environ,PATH='C:/msys64/mingw64/bin;'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE/'runs') as tmp:
        path=Path(tmp)/'casts.bin'
        path.write_bytes(b''.join(struct.pack('<I3f',v['world'],*v['eye']) for v in views))
        subprocess.run([HERE/'runs/check_region.exe','--nearby',path],cwd=a.data.resolve(strict=True).parent,
                       env=env,check=True,timeout=180)
