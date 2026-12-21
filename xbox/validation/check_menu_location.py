"""Compare the Xbox Start menu's location rows with linked PS2 instructions.

Run python -B xbox/validation/check_menu_location.py from the workspace root.
Uses the extracted Frontiers data, linked ELF, Build 05 map headers, generated
ARIALUI and MinGW g++. The only outputs are stdout and a temporary host program.
Coordinates are supplied to both routines. This does not compare cameras, the
font rasterizer, the console, or final framebuffer pixels.
"""
import json
import os
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory

from hud_ee import HudEE, APP, GAME, HERE, ROOT
from verify_release import check, digest

XBOX = HERE.parent
ASSETS = ROOT / 'reverse_engineering/native_prototype/main_menu/assets'
COMPILER = Path('C:/msys64/mingw64/bin/g++.exe')
# Offsets of the 0x8220 header objects in the supplied disc archives.
WORLDS = [
    ('DATA/TUNARIA.ESF', 0x3b70625b),
    ('DATA2/RATHE.ESF', 0x5ecda9b),
    ('DATA2/ODUS.ESF', 0xb7888eb),
    ('DATA2/LAVASTM.ESF', 0x1043b03),
    ('DATA2/PLANESKY.ESF', 0x12e9585),
    ('DATA3/SECRETS.ESF', 0x22f8b35),
]


def inputs():
    """Take grid dimensions from the disc and sample each Xbox map cell."""
    grids, cases = [], []
    for world, (archive, pos) in enumerate(WORLDS):
        with (ROOT/'extracted'/archive).open('rb') as f:
            f.seek(pos)
            check(struct.unpack('<HHII', f.read(12)) == (0x8220, 1, 56, 0),
                  'Unexpected grid header in '+archive)
            count, *_, rows, cols, subdivisions, size, x, y, z = struct.unpack('<i6f3i4f', f.read(56))
        check((size, x, y, z) == (2000, 1000, 0, 1000) and subdivisions == 4, archive)
        grids.append((rows, cols, size, x, y, z))
        path = XBOX/'dist/playtests/Build-05/EQOA/data'/f'w{world}.map'
        with path.open('rb') as f:
            check(struct.unpack('<4sI', f.read(8)) == (b'MAP2', count), path)
            cells = list(struct.iter_unpack('<iiI', f.read(count*12)))
        check(len({(a,b) for a,b,_ in cells}) == count, 'Missing or repeated cell')
        for a, b, label in cells:
            for dx in (250, 1000, 1750):
                for dz in (250, 1000, 1750):
                    cases.append((world, a*size+dx, b*size+dz, label))
    check(len(cases) == 251*9, 'Incomplete playable grid')
    # Also include all coordinates of the largest rectangle in all worlds,
    # including out-of-bounds table entries, cell edges and compass thresholds.
    for world in range(6):
        for col in range(14):
            for row in range(17):
                cases.append((world, col*2000+1000, row*2000+1000, None))
        for x in (-.001, 0, 666.659, 666.66, 666.661, 1333.339, 1333.34, 1333.341, 1999.999, 2000, 2000.001):
            for z in (0, 666.66, 1333.34, 1999.999, 2000):
                cases.append((world, x+4000, z+4000, None))
    grids.append((1, 1, 2000, 0, 0, 0))  # Synthetic single-cell scene.
    cases.extend([(6, 0, 0, None), (0, 13082.4, 4312.3, 364)])
    return grids, cases


class LocationEE(HudEE):
    """Run UpdateLocation, Wrap, ZoneName and VIScene's grid routines."""
    def __init__(self, grids):
        super().__init__()
        self.grids = grids
        self.english = (ROOT/'extracted/DATA/WORDS.TXT').read_text(encoding='utf-8-sig').splitlines()
        font = (ASSETS/'menu_assets.hpp').read_text().split('static const Glyph glyphs[] = {')[1].split('};')[0]
        self.width = [int(w)+1 for w in re.findall(r'{\d+,\d+,(\d+),\d+,\d+}', font)]
        check(len(self.width) == 256, 'Unexpected font table')
        for first, end in ((0x4b9ee8,0x4ba418), (0x50fc88,0x50fda8),
                           (0x880700,0x880710), (0x8808d0,0x8809ac)):
            self.words.update((pc,self.read(pc)) for pc in range(first,end,4))

    def read(self, addr, n=4):
        if addr == 0x8ffaf0 and n == 4:
            return 0x1c000  # VIWnd::mUI, English language slot zero.
        return super().read(addr,n)

    def put(self, addr, value):
        data = value.encode('utf-16-le') + b'\0\0'
        self.mem[addr:addr+len(data)] = data

    def get(self, addr):
        chars = []
        while value := self.read(addr,2):
            chars.append(chr(value))
            addr += 2
        return ''.join(chars)

    def service(self, pc, r, f):
        if pc == 0x130b70:  # memset
            self.mem[r[4]:r[4]+r[6]] = bytes([r[5]])*r[6]
            r[2] = r[4]
        elif pc == 0x456ff0:  # GetString
            check(r[6] == 0 and 1 <= r[5] <= len(self.english), 'English word index')
            self.requested.append(r[5])
            self.put(0x18000, self.english[r[5]-1])
            r[2] = 0x18000
        elif pc in (0x8091c0,0x809180):  # snprintf16 at the observed formats only
            if pc == 0x8091c0:
                value = self.get(r[6])
                check('%' not in value, 'Expected literal zone name')
            elif r[6] == 0x536fa0:
                value = self.get(r[7]) + ' (' + self.get(r[8]) + ')'
            elif r[6] == 0x536f98:
                value = self.get(r[7])
            elif r[6] == 0x536f78:
                value = '***'
            else:
                raise ValueError('Unknown format '+hex(r[6]))
            check(2*(len(value)+1) <= r[5], 'Unexpected truncation')
            self.put(r[4], value)
            r[2] = len(value)
        elif pc == 0x809378:
            r[2] = len(self.get(r[4]))
        elif pc == 0x450858:  # VIRFont width from generated glyphs plus spacing.
            r[2] = sum(self.width[ord(c)] for c in self.get(r[7]))
        else:
            super().service(pc,r,f)

    def location(self, world, x, z, label):
        self.requested = []
        self.store(APP+0x6630,world)
        struct.pack_into('<3f', self.mem, APP+0x6f08, x, 0, z)
        struct.pack_into('<2i4f', self.mem, APP+0x7590+0x1c, *self.grids[world])
        self.run(0x4ba158,GAME)
        if label is not None:
            check(self.requested[0] == label, ('Different zone word',world,x,z))
        return self.get(GAME+0x60) + '|' + self.get(GAME+0xa0)


def run_host(cases):
    # Compile the actual field text measurement and location code, with no
    # graphics driver, networking, or substitute implementation of wrapping.
    field = (XBOX/'src/field_hud.inc').read_text()
    length = field[field.index('int length('):field.index('void text(')]
    code = r"""
#include <cstdio>
#include <cstring>
#include <cmath>
#include "menu_assets.hpp"
#include "ui_data.hpp"
namespace ui {
using namespace eqoa_menu_assets;
using namespace disc_ui;
}
namespace {
using namespace ui;
struct {struct {unsigned world;} player;} s;
struct {float camera_origin[3];} view;
namespace field_display {
""" + length + r"""
}
#include "menu_location.hpp"
}
int main(){
    using namespace menu_location;
    if(third(-333.34f)!=1 || third(333.34f)!=1 ||
       third(std::nextafter(-333.34f,-INFINITY))!=0 ||
       third(std::nextafter(333.34f, INFINITY))!=2)return 8;
    Rows result;
    while(scanf("%u %f %f",&s.player.world,&view.camera_origin[0],&view.camera_origin[2])==3){
        lines(result);
        printf("%s|%s\n",result[0],result[1]);
    }
}
"""
    with TemporaryDirectory() as tmp:
        exe = Path(tmp)/'location.exe'
        env = dict(os.environ, PATH=str(COMPILER.parent)+os.pathsep+os.environ['PATH'])
        subprocess.run([COMPILER,'-x','c++','-I',ASSETS,'-I',XBOX/'src','-I',XBOX/'content',
                        '-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-o',exe,'-'],
                       input=code,text=True,env=env,check=True,timeout=45)
        text = ''.join('%d %.9g %.9g\n'%case[:3] for case in cases)
        output = subprocess.run([exe], input=text, text=True, capture_output=True,
                                env=env, check=True, timeout=30)
    return output.stdout.splitlines()


def verify():
    check(digest(ROOT/'analysis/Frontiers.elf') ==
          '6a5f1ea44c6a9e2d319278fc536397b1e94ce8afea6c0d9f44c5d3a61c818b9b', 'Unexpected ELF')
    grids, cases = inputs()
    guest = LocationEE(grids)
    rows = run_host(cases)
    for case, actual in zip(cases, rows, strict=True):
        expected = guest.location(*case)
        check(actual == expected, (case, expected, actual))
    check(rows[-2:] == ['***|','Halas (N)|'], 'Single-cell fallback or Halas example')
    return dict(worlds=6, cells=251, directions=9, cases=len(cases),
                wrapped_in_cells=sum(not value.endswith('|') for value in rows[:251*9]),
                ee_steps=guest.steps, revision='Frontiers')


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
