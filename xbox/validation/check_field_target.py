"""Host tests of trigger handling, camera transitions and race-menu collision."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
XBOX=HERE.parent
SOURCE=XBOX/'src'


def run(compiler):
    # Compile the actual target handlers with an inert command recorder.
    field=(SOURCE/'field.cpp').read_text()
    begin=field.index('bool project(const float *p,float &x,float &y){')
    end=field.index('const Skill *slot(',begin)
    includes=[SOURCE,XBOX/'content',XBOX/'input',XBOX.parent/'include',
              XBOX.parent/'reverse_engineering/native_prototype/zone_walk_link']
    env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
    with tempfile.TemporaryDirectory(prefix='field-target-') as folder:
        temp=Path(folder)
        (temp/'field_target_flow.inc').write_text(field[begin:end])
        exe=temp/'check.exe'
        opts=['-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall',
              '-Wno-misleading-indentation',*['-I'+str(i) for i in [*includes,temp]]]
        subprocess.run([compiler,*opts,HERE/'check_field_target.cpp','-o',exe],env=env,check=True)
        subprocess.run([exe],env=env,check=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,default=Path('C:/msys64/mingw64/bin/g++.exe'))
    run(parser.parse_args().compiler)
