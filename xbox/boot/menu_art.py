"""Read-only Frontiers Start menu and hold-to-target art for native builds."""
from pathlib import Path
import hashlib
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.asset_formats import expand_csf, objects, resource_hash, surface_mips

MENU = ROOT/'xbox/conversion/menus.csv'
ART = ROOT/'extracted/DATA2/ADDART.CSF'
SOURCES = (Path(__file__).resolve(), ROOT/'tools/asset_formats.py', MENU, ART)



def require(test, what):
    if not test:
        raise ValueError(what)


def titles(ui):
    """Walk the nine retail entries, after the extra TEST entry. Keep x04 even
    when the label on the preceding screen is different (e.g. Support)."""
    # The title for the final submenu differs from the word on its parent row.
    import csv
    sections = [[] for _ in range(14)]
    headers = [0] * len(sections)
    with MENU.open(encoding="ascii", newline="") as file:
        for row in csv.reader(file):
            index, *entry = map(int, row)
            require(0 <= index < len(sections) and len(entry) == 8, 'Invalid menu row')
            sections[index].append(entry)
            title, child = entry[3], entry[5]
            if child != -1:
                require(0 < child < 14 and headers[child] == 0, 'Invalid menu tree')
                headers[child] = 670 if child == 13 else title
    require(all(headers[1:]), 'Incomplete Start menu')
    for index, section in enumerate(sections):
        match = re.search(r'constexpr Item menu%d\[\]=\{\n(.*?)\};' % index, ui, re.S)
        require(match is not None, 'Missing retail menu')
        rows = [list(map(int, line.strip('{},').split(','))) for line in match[1].splitlines()]
        require(rows == section, f'Menu layout changed at {index}')
    return headers


def reticle():
    raw = ART.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == '98439b57efe364703e9b0455a5dc8244fb43c55fdc007224fc811248fe9e8137',
            'Unexpected ADDART archive')
    data = expand_csf(raw)[0]
    target = resource_hash(r'P:\studio\eqps2\Game_Assets\UI\AT_Reticle.tga')
    for obj in objects(data):
        mip, = surface_mips(data,obj)
        if mip[0] != target:
            continue
        require(mip[1:6] == (1,0,32,32,32), 'Unexpected reticle dimensions')
        # The expanded archive stores RGBA. Canvas accepts packed ARGB.
        palette = [(a<<24)|(r<<16)|(g<<8)|b for r,g,b,a in
                   struct.iter_unpack('4B', data[obj.payload+24:obj.payload+1048])]
        return [palette[i] for i in data[mip[-1]:mip[-1]+1024]]
    raise ValueError('Missing hold-to-aim art')


def stage(work):
    ids = titles((work/'ui_data.hpp').read_text())
    pixels = reticle()
    output = work/'start_data.hpp'
    with output.open('x', encoding='ascii') as f:
        f.write('#pragma once\nnamespace start_data {\nconstexpr unsigned titles[]={')
        f.write(','.join(map(str,ids)))
        f.write('};\nconstexpr unsigned reticle[]={\n')
        for i in range(0,len(pixels),16):
            f.write(''.join('0x%08xu,' % pixel for pixel in pixels[i:i+16])+'\n')
        f.write('};\n}\n')
