"""Read an ISO9660 image without mounting or modifying it; inventory and extract code.

Usage: python inspect_iso.py IMAGE OUTPUT_DIR
Only executables, module containers and selected startup configuration are extracted.
"""
import argparse
import hashlib
import json
import pathlib
import struct

SECTOR = 2048


def record(data, offset=0):
    n = data[offset]
    if not n:
        return None
    r = data[offset:offset+n]
    if len(r) < 34:
        raise ValueError('Short ISO directory record')
    name = r[33:33+r[32]]
    return {'name': name.decode('ascii', errors='replace'),
            'extent': struct.unpack_from('<I', r, 2)[0],
            'size': struct.unpack_from('<I', r, 10)[0],
            'flags': r[25], 'record_length': n}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('iso', type=pathlib.Path)
    p.add_argument('output', type=pathlib.Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with args.iso.open('rb') as f:
        sha = hashlib.file_digest(f, 'sha256').hexdigest()
        pvd = None
        for sector in range(16, 256):
            f.seek(sector*SECTOR)
            block = f.read(SECTOR)
            if block[1:6] != b'CD001':
                raise ValueError('Not an ISO9660 volume descriptor')
            if block[0] == 1:
                pvd = block
            if block[0] == 255:
                break
        if pvd is None:
            raise ValueError('No primary volume descriptor')
        root = record(pvd, 156)
        entries = []
        visited = set()

        def walk(directory, parent=''):
            key = (directory['extent'], directory['size'])
            if key in visited:
                return
            visited.add(key)
            f.seek(directory['extent']*SECTOR)
            data = f.read(directory['size'])
            off = 0
            while off < len(data):
                r = record(data, off)
                if r is None:
                    off = (off//SECTOR+1)*SECTOR
                    continue
                off += r['record_length']
                if r['name'] in ('\x00', '\x01'):
                    continue
                name = r['name'].split(';')[0]
                if any(c in name for c in '/\\:') or name in ('.', '..'):
                    raise ValueError('Unsafe ISO path')
                path = parent + '/' + name
                r['path'] = path
                r['offset'] = r['extent']*SECTOR
                if r['offset'] + r['size'] > args.iso.stat().st_size:
                    raise ValueError('ISO entry outside image: '+path)
                r['directory'] = bool(r['flags'] & 2)
                entries.append(r)
                if r['directory']:
                    walk(r, path)

        walk(root)
        boot = None
        for e in entries:
            if e['path'].upper().endswith('/SYSTEM.CNF'):
                f.seek(e['offset'])
                content = f.read(e['size']).decode('ascii', errors='replace')
                for line in content.splitlines():
                    if line.upper().startswith('BOOT2'):
                        boot = line.split('=', 1)[1].strip().split(':', 1)[-1].replace('\\', '/').split(';')[0]
                        if not boot.startswith('/'):
                            boot = '/' + boot
        extracted = []
        for e in entries:
            if e['directory']:
                continue
            f.seek(e['offset'])
            e['magic_hex'] = f.read(min(32, e['size'])).hex()
            is_elf = e['magic_hex'].startswith('7f454c46')
            selected = is_elf or e['path'] == boot or e['path'].upper().endswith(('.IRX', '.AUT', '.REL', '.PAK', '/SYSTEM.CNF', '/PSVRPATH.DAT'))
            if not selected:
                continue
            if e['flags'] & 128:
                raise ValueError('Multi-extent extraction needs explicit implementation: '+e['path'])
            dest = args.output / 'extracted' / e['path'].lstrip('/')
            if not dest.resolve().is_relative_to((args.output/'extracted').resolve()):
                raise ValueError('Extraction target outside output folder')
            dest.parent.mkdir(parents=True, exist_ok=True)
            f.seek(e['offset'])
            data = f.read(e['size'])
            if len(data) != e['size']:
                raise ValueError('Truncated image')
            dest.write_bytes(data)
            e['extracted_sha256'] = hashlib.sha256(data).hexdigest()
            extracted.append(e['path'])
        result = {'source': str(args.iso.resolve()), 'image_size': args.iso.stat().st_size,
                  'sha256': sha, 'sector_size': SECTOR,
                  'volume_identifier': pvd[40:72].decode('ascii').strip(),
                  'volume_sectors': struct.unpack_from('<I', pvd, 80)[0],
                  'boot_executable': boot, 'entries': entries, 'extracted': extracted}
        (args.output/'iso_inventory.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        (args.output/'iso_inventory.tsv').write_text('path\tbytes\tsector\tmagic\n' + '\n'.join(
            f"{e['path']}\t{e['size']}\t{e['extent']}\t{e.get('magic_hex', '')}" for e in entries if not e['directory']), encoding='utf-8')
        print(json.dumps({k:v for k,v in result.items() if k != 'entries'}, indent=2))
        print('Files:', sum(not e['directory'] for e in entries))


if __name__ == '__main__':
    main()
