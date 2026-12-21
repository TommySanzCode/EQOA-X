"""Make one static address space for the disc revision. Never run the output."""
from pathlib import Path
import json
import struct
import subprocess
import sys
import hashlib

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / 'reverse_engineering'
OUT = ROOT / 'analysis'
LAYOUT = {
    'CLIENT': (0x400000, 0x119c00),
    'SUPPORT': (0x800000, 0xe4f00),
    'MCERR': (0xa00000, 0x7390),
    'SETUP': (0xb00000, 0x7df38),
    'STATION': (0xc00000, 0x99600),
    'UTIL': (0x200000, 0x8cf00),
}


def run(*args):
    subprocess.run([sys.executable, '-B', *args], cwd=ROOT, check=True)


def load_json(path):
    return path.read_text(encoding='utf-8-sig')


def module_path(name):
    if name == 'UTIL':
        return ROOT/'extracted/UTIL.REL'
    return OUT/'modules'/f'{name}.REL'


def check_inputs():
    baseline = LEGACY/'module_research/recovered_AUT'
    for name in LAYOUT:
        path = module_path(name)
        old = baseline/path.name if name != 'UTIL' else LEGACY/'extracted/UTIL.REL'
        if path.read_bytes() != old.read_bytes():
            raise ValueError(f'Module mismatch with earlier recovery: {name}')
    for name, offset in [('SETUP', 0x7df30), ('STATION', 0x995f8), ('MCERR', 0x7388)]:
        words = struct.unpack_from('<3I', module_path(name).read_bytes(), offset-4)
        if words != (0x3c040000, 0x08000000, 0x24840000) or LAYOUT[name][1] != offset+8:
            raise ValueError(f'Tail call or delay slot mismatch: {name}')


def seeds():
    # Only promote relocated JAL targets and data pointers to likely prologues
    # or short leaves. Skip switch targets without function-entry evidence.
    entries = {}
    images = {n: module_path(n).read_bytes() for n in LAYOUT}
    for name, data in images.items():
        for pos in (24, 28):
            off = struct.unpack_from('<I', data, pos)[0]
            if 0x100 <= off < LAYOUT[name][1]:
                entries[LAYOUT[name][0]+off] = 'SNR1 lifecycle pointer'
    for r in json.loads(load_json(OUT/'linked.patches.json')):
        word = r['new_word']
        if r['type'] == 4 and word >> 26 == 3:
            address = (word & 0x03ffffff)*4
            reason = 'relocated JAL'
        elif r['type'] == 2:
            address = word
            reason = 'pointer'
        else:
            continue
        for name, (base, end) in LAYOUT.items():
            off = address-base
            if not (0x100 <= off < end and off%4 == 0):
                continue
            if reason == 'pointer':
                if off%8:
                    continue
                words = struct.unpack_from('<3I', images[name], off)
                if (words[0] & 0xffff8000) == 0x27bd8000 and not (words[0] & 15):
                    reason = 'pointer to aligned stack frame'
                elif 0x03e00008 in words[:2]:
                    reason = 'pointer to short return candidate'
                else:
                    continue
            entries.setdefault(address, reason)
    (OUT/'function_seeds.tsv').write_text(''.join(f'{a:08x}\t{v}\n' for a,v in sorted(entries.items())),
                                         encoding='ascii')
    print(f'{len(entries)} entry hints including known exports and candidates')


def main():
    check_inputs()
    base, end = LAYOUT['CLIENT']
    cmd = [LEGACY/'tools/build_game_module_elf.py', '--boot', ROOT/'extracted/SLUS_207.44',
           '--name', 'CLIENT', '--module', module_path('CLIENT'), '--base', hex(base),
           '--entry-symbol', 'client_main__FPcT0', '--text-end', hex(end),
           '--text-end-note', 'Inferred end after tail transfer and padding. See docs/EXECUTABLE.md.',
           '--prefer', 'BOOT', '--out', OUT/'linked.elf']
    for name,(base,end) in LAYOUT.items():
        if name != 'CLIENT':
            cmd += ['--provider', name, hex(base), module_path(name), hex(end)]
    run(*cmd)
    # Reuse the earlier team's static instruction-recovery pass on this new image.
    run(LEGACY/'module_research/decode_dnas_spans.py', '--input', OUT/'linked.elf',
        '--output', OUT/'Frontiers.elf', '--all-families', '--callsite-decomp',
        LEGACY/'decompiled/dnas_callsite_decoded/decompiled.c')
    patches = json.loads(load_json(OUT/'Frontiers.patches.json'))
    previous = LEGACY/'module_research/boot_util_dnas_payload_path_decoded.patches.json'
    if patches != json.loads(load_json(previous)):
        raise ValueError('Unexpected utility instruction changes')
    seeds()
    print('Final analysis image SHA-256', hashlib.sha256((OUT/'Frontiers.elf').read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
