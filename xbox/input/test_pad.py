"""Run independent input checks and compile the header with the local nxdk."""
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROTO = ROOT/'reverse_engineering/native_prototype'
sys.path[:0] = [str(PROTO/'player_input'),str(PROTO/'nxdk_build'),str(ROOT)]
from build_sample import SDK, short_posix
from source_oracle import source, stick
from tools.map_systems import Evidence, check


def main():
    e = Evidence()
    # Actual CLIENT loads of RX, LX, LY, RY, and negations for orbit / forward.
    for pc,word in [(0x40f204,0xc6207194),(0x40f20c,0x460005c7),(0x40f218,0xc639719c),
                    (0x40f2c0,0xc62071a0),(0x40f2c4,0xc6387198),(0x40f2cc,0x46000587)]:
        check(e.read(pc)==word,f'axis instructions changed at {pc:08x}')
    words,_ = source()
    linked = [stick(byte,words)[0] for byte in range(256)]
    with TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        binary = folder/'pad.exe'
        cc = 'C:/msys64/mingw64/bin/g++.exe'
        env = dict(os.environ)
        env['PATH'] = str(Path(cc).parent)+os.pathsep+env['PATH']
        subprocess.run([cc,'-std=c++17','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        '-Wno-misleading-indentation','test_pad.cpp','-o',binary],
                       cwd=HERE,env=env,check=True)
        output = subprocess.check_output([binary],env=env,text=True)
        check([int(w,16) for w in output.splitlines()]==linked,'ScaleStick mismatch')
        print('262144 stick reports, 10 direction and gait checks, 256 linked ScaleStick outputs')

        env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',NXDK_DIR=short_posix(SDK))
        program = '''#include "eqoa_pad.h"
EqoaPadBytes map(int16_t x, int16_t y, int16_t u, int16_t v, int b) {
    return eqoa_pad_map_sdl(x,y,u,v,b);
}
'''
        (folder/'pad.c').write_text(program,encoding='ascii')
        (folder/'eqoa_pad.h').write_bytes((HERE/'eqoa_pad.h').read_bytes())
        command = ('export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"; '
                   'nxdk-cc -std=c11 -O2 -Wall -Wextra -Werror -c pad.c -o pad.obj')
        subprocess.run(['C:/msys64/usr/bin/bash.exe','--login','-c',command],
                       env=env,cwd=folder,check=True)
        obj = (folder/'pad.obj').read_bytes()
        check(struct.unpack_from('<H',obj)[0]==0x14c,'expected x86 COFF object')
        print(f'nxdk C11 object {len(obj)} bytes')


if __name__=='__main__':
    main()
