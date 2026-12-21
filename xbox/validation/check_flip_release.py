"""Verify the driver's only two local insertions and test the one-retry rule."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import build
from verify_release import digest,check
from refresh_trial import CONFIRM,PREVIOUS

SRC=HERE.parent/'src'
DRIVER='07323e1b5e7c3f3206868ed0b6b91ed3afe445bfc571d628fbd3bceedbba3e2a'


def run(compiler,client=None):
    source=build.SDK/'lib/pbkit/pbkit.c'
    check(digest(source)==DRIVER,'Unsupported pbkit snapshot')
    before=source.read_text()
    guard=(SRC/'flip_release.inc').read_text()
    proof=CONFIRM[CONFIRM.index('static int allow_display_release'):].replace('refresh_method && ','').strip()
    check(guard[guard.index('static int allow_display_release'):].strip()==proof,
          'Different handler from the display trial')
    program=(SRC/'build.sh').read_text()
    body=program[program.index('# Only the staged game'):program.index('clang --version')]
    video=(SRC/'video.c').read_text()
    check(video.count(PREVIOUS.replace('began<2','began<1'))==1 and
          video.count('    acquire_target();')==1 and
          video.index('    acquire_target();')<video.index('    if(field)began=pb_get_vbl_counter();')<
          video.index('    profile_buffer(0);'),'Expected the queue trial timing and surface check')
    with TemporaryDirectory(dir=HERE.parent,prefix='display-guard-') as path:
        d=Path(path)
        env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',NXDK_DIR=build.short_posix(build.SDK),
                 PATH=str(compiler)+';'+os.environ['PATH'])
        def execute(*args):
            subprocess.run(args,cwd=d,env=env,timeout=40,check=True)
        def stage(makefile):
            shutil.copyfile(makefile,d/'Makefile')
            execute('C:/msys64/usr/bin/bash.exe','--login',build.short_posix(d/'driver.sh'))
        (d/'driver.sh').write_bytes(('set -euo pipefail\n'+body).encode('ascii'))
        from reviewed import checked_06e
        stage(checked_06e()/'Makefile')
        actual=d/'frontiers_display.c'
        check(not actual.exists(),'Changed legacy build')
        stage(SRC/'Makefile')
        marker='static void pb_vbl_handler(void)'
        expected=before.replace(marker,'#include "flip_release.inc"\n'+marker).replace(
            'if (pb_BackBufferbReady[next]==1)',
            'if (pb_BackBufferbReady[next]==1 && allow_display_release(next))')
        check(actual.read_text()==expected and expected!=before,'Other changes to the driver')
        execute(compiler/'gcc.exe','-O2','-std=c11','-Wall','-Wextra','-Werror','-I',SRC,
                HERE/'check_flip_release.c','-o',d/'check.exe')
        execute(d/'check.exe')
        print('Checked DPC source',digest(actual))
    check(digest(source)==DRIVER,'Source changed during build')
    if client:
        rows=[s.strip() for s in client.read_text().splitlines() if '_pb_get_vbl_counter' in s]
        check(len(rows)==1 and 'frontiers_display.obj' in rows[0],'Missing local display driver')
        print('Local display implementation linked',client.name)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,default=Path('C:/msys64/mingw64/bin'))
    p.add_argument('--map',type=Path)
    a=p.parse_args()
    run(a.compiler,a.map)
