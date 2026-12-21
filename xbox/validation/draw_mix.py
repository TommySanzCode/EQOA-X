"""Find repeated work in the world draws for a frozen camera set."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from check_walking import build,HERE,XBOX,ENV,sha

FIELDS='view models passes verts triangles alpha blend adjacent outside out_tri back back_tri loose terrain small identical shared opaque model_join pass_join'.split()
def measure(binary,points,data):
    p=subprocess.run([binary,'--draws',points],env=ENV,cwd=data.parent,check=True,stdout=subprocess.PIPE,timeout=180)
    rows=[dict(zip(FIELDS,map(int,line.split()),strict=True)) for line in p.stdout.decode().splitlines()]
    print(' '.join(FIELDS))
    for r in rows:print(*r.values())
    return rows

def main():
    opt=argparse.ArgumentParser(description=__doc__)
    opt.add_argument('fixture',type=Path)
    opt.add_argument('data',type=Path)
    opt.add_argument('--output',type=Path)
    a=opt.parse_args()
    data=a.data.resolve(strict=True)
    scenes=json.loads(a.fixture.read_text())['samples']
    with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
        root=Path(tmp)
        binary=root/'draws.exe'
        points=root/'views.bin'
        with points.open('wb') as out:
            for shot in scenes:
                original=Path(shot['file'])
                if sha(original)!=shot['sha256'] or original.stat().st_size!=22808:raise ValueError('Scene mismatch')
                out.write(original.read_bytes())
        build(XBOX/'src',binary,'TEST_SUBMISSIONS')
        results=measure(binary,points,data)
        if len(results)!=len(scenes):raise ValueError('Missing views')
        if a.output:
            with a.output.open('x') as f:json.dump(results,f,indent=2)
if __name__=='__main__':main()
