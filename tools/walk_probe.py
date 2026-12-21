"""Build an independent C11 controller and mesh diagnostic from libfrontiers.a."""
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.collision_geometry import room206
from tools.map_systems import OUT, ROOT, check
from tools.movement import f

BIN = OUT/'bin'
EXE = BIN/('frontiers_walk.exe' if os.name=='nt' else 'frontiers_walk')
DATA = BIN/'room206.faces'
TRACE = OUT/'walk_probe.tsv'


def validate(data):
    walk = json.loads((OUT/'contact.json').read_bytes())['walk']
    rows = list(csv.DictReader(data.decode('ascii').splitlines(),delimiter='\t'))
    check(len(rows)==56,'frame count')
    for n,row in enumerate(rows):
        i,j = divmod(n,7)
        frame = walk['frames'][i]
        step = frame['substeps'][j]
        check([int(row[k]) for k in ('frame','step','ms','flags','locomotion','landing')]==
              [i+1,j+1,i*200+min((j+1)*32,200),step['flags'],step['locomotion'],frame['landing']],
              f'frame {i} step {j} discrete state')
        for prefix,key in (('','position'),('v','velocity'),('n','normal')):
            check([f(float(row[prefix+k])) for k in 'xyz']==step[key],f'step {n} {key}')
        for key in ('floor','offset'):
            check(f(float(row[key]))==step[key],f'step {n} {key}')
    return len(rows)


def preserve(path,raw):
    if not path.exists() and '--write' in sys.argv:
        with path.open('xb') as out:
            out.write(raw)
    check(path.read_bytes()==raw,path.name+' differs from previous output')


def run():
    check(sys.byteorder=='little','little-endian fixture')
    mesh = room206()
    raw = b'R206LE01'+b''.join(struct.pack('<9fi',*a,*b,*c,kind)
                               for a,b,c,kind,*_ in mesh.triangles)
    preserve(DATA,raw)
    cc = os.environ.get('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
    subprocess.run([cc,'-std=c11','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror',
                    '-pedantic','-Iinclude','tools/walk_probe.c',BIN/'libfrontiers.a',
                    '-o',EXE,'-lm'],cwd=ROOT,check=True)
    # Give the executable only its fixture in a separate working directory.
    with TemporaryDirectory() as work:
        exe = Path(work)/EXE.name
        data = Path(work)/DATA.name
        shutil.copy2(EXE,exe)
        shutil.copyfile(DATA,data)
        output = subprocess.check_output([exe,data.name],cwd=work)
        for invalid in (b'badmagic'+raw[8:],raw[:-1],raw+b'\0'):
            data.write_bytes(invalid)
            failed = subprocess.run([exe,data.name],cwd=work,capture_output=True)
            check(failed.returncode==1 and not failed.stdout and b'Expected' in failed.stderr,
                  'invalid fixture accepted')
    count = validate(output)
    preserve(TRACE,output.replace(b'\r\n',b'\n'))
    print(count,'substeps',len(mesh.triangles),'triangles',sha256(TRACE.read_bytes()).hexdigest())


if __name__=='__main__':
    run()
