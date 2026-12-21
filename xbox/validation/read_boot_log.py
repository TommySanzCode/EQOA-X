"""Copy only the boot program's report out of a stopped private xemu disk."""
import argparse
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'reverse_engineering/native_prototype/xemu_media'))
from read_hdd import Disk,Fatx


def collect(test):
    test=test.resolve(strict=True)
    if not test.is_relative_to((HERE/'runs').resolve()):raise ValueError('Use a private test disk')
    state=json.loads((test/'status.json').read_text())
    if state.get('status')!='closed' or (test/'active.pid').exists():
        raise ValueError('Close the private test before reading the disk')
    run=(test/state['capture']).resolve(strict=True)
    if run.parent!=test:raise ValueError('Unexpected capture location')
    disk=Disk(test/'hdd.qcow2')
    try:
        volume=Fatx(disk)
        for leaf in ('EQOA_RUN.TXT','EQOA_RUN.TXT.status'):
            data=volume.read('/UDATA/EQOAFX/'+leaf,65536)
            target=run/leaf
            if target.exists():
                if target.read_bytes()!=data:raise FileExistsError('A different log is already present')
            else:
                with target.open('xb') as f:f.write(data)
            print(run.name,leaf,len(data))
    finally:disk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('disk_folder',type=Path)
    collect(parser.parse_args().disk_folder)
