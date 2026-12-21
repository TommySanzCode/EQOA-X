"""Replay copied pixels and vertex/index submissions, with no GPU or server."""
from pathlib import Path
import tempfile,subprocess,os
q=Path(__file__).resolve().parent
x=q.parent
src=x/'src'
tools=Path('C:/msys64/mingw64/bin')
native=x.parent/'reverse_engineering/native_prototype'
env=dict(os.environ,PATH=str(tools)+os.pathsep+os.environ['PATH'])
c=(src/'video.c').read_text()
def piece(a,b):
    return c[c.index(a):c.index(b,c.index(a))]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    test=piece('static float camera_depth(', 'typedef struct {unsigned char *base')
    test+=piece('typedef float Axes ', '#include "posed_vertices.h"')
    test+=piece('static void vertex_light(', '// Defer skinning')
    (d/'renderer.inc').write_text(test)
    inc=[d,src,x/'content',x/'input',x.parent/'include',native/'main_menu/assets',native/'zone_walk_link']
    subprocess.run([tools/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
                    *['-I'+str(i) for i in inc],q/'check_draw14k.cpp','-o',d/'test.exe'],env=env,check=True)
    subprocess.run([d/'test.exe',x/'dist/playtests/Build-05/EQOA/data/ui.pix'],
                   env=env,cwd=q/'runs/flora14b',check=True)
