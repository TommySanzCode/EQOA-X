"""Compile the Xbox water clipper against a bounded desktop vertex recorder."""
import os
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'src'

if __name__=='__main__':
    compiler=Path('C:/msys64/mingw64/bin/gcc.exe')
    env=dict(os.environ,PATH=str(compiler.parent)+';'+os.environ['PATH'])
    src=(SRC/'video.c').read_text()
    shader=(SRC/'field.vp').read_text()
    for step in ('MAD R1, R0.zzzz, c[15].xxxx, c[15].yyyy;',
                 'MAX R1, R1, c[15].zzzz;', 'MIN R1, R1, c[15].wwww;'):
        assert step in shader, 'Recheck fog oracle for changed field.vp'
    with tempfile.TemporaryDirectory(dir=HERE,prefix='water-clip-') as tmp:
        root=Path(tmp)
        vertex=src.index('typedef struct Vertex ')
        (root/'water_vertex.inc').write_text(src[vertex:src.index('#define MASK',vertex)])
        exe=root/'verify.exe'
        subprocess.run([compiler,'-std=gnu11','-O2','-ffp-contract=off','-fno-fast-math',
                        '-I',SRC,'-I',HERE.parents[1]/'include','-I',root,
                        HERE/'check_water_clip.c','-o',exe],env=env,check=True,timeout=45)
        subprocess.run([exe],env=env,check=True,timeout=45)
