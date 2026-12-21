"""Extract this single-extent ISO9660 revision only. Fail closed on any mismatch."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
ISO = ROOT / 'EverQuest - Online Adventures - Frontiers.iso'
EXPECTED = '87a3924901f18ff9cdef6846177d35292e73377e88b05a9b7a872272c5192d2b'
BLOCK = 2048


def both(data, pos, width=4):
    a = int.from_bytes(data[pos:pos+width], 'little')
    if a != int.from_bytes(data[pos+width:pos+2*width], 'big'):
        raise ValueError(f'Endian mismatch at +{pos}')
    return a


def record(data, pos, size):
    raw = data[pos:pos+data[pos]]
    if len(raw) < 34 or len(raw) != raw[0] or not 0 < raw[32] <= len(raw)-33:
        raise ValueError('Short ISO record')
    if raw[1] or raw[25] & ~3 or raw[26:28] != b'\0\0' or both(raw, 28, 2) != 1:
        raise ValueError('Unsupported extents, flags or volume')
    sector, length = both(raw, 2), both(raw, 10)
    if sector*BLOCK + length > size:
        raise ValueError('Extent outside volume')
    return dict(sector=sector, offset=sector*BLOCK, size=length, flags=raw[25],
                identifier=raw[33:33+raw[32]].decode('ascii'), date_hex=raw[18:25].hex())


def read_volume(stream, size):
    stream.seek(16*BLOCK)
    pvd = None
    for i in range(16, 256):
        desc = stream.read(BLOCK)
        if desc[1:7] != b'CD001\1':
            raise ValueError(f'Unexpected volume descriptor {i}')
        if desc[0] == 1:
            pvd = desc
        if desc[0] == 255:
            break
    else:
        raise ValueError('Missing terminator')
    if not pvd or both(pvd, 128, 2) != BLOCK or both(pvd, 80)*BLOCK != size:
        raise ValueError('Unexpected sector size or volume length')
    files, dirs, seen = [], [], set()

    def visit(parent, prefix=''):
        if parent['sector'] in seen:
            raise ValueError('Repeated directory')
        seen.add(parent['sector'])
        stream.seek(parent['offset'])
        data = stream.read(parent['size'])
        pos = 0
        while pos < len(data):
            if not data[pos]:
                pos = (pos//BLOCK+1)*BLOCK
                continue
            row = record(data, pos, size)
            pos += data[pos]
            if row['identifier'] in ('\0', '\1'):
                continue
            name = row['identifier'].removesuffix(';1')
            if not re.fullmatch(r'[A-Z0-9_][A-Z0-9_.]*', name) or name.endswith('.'):
                raise ValueError(f'Unexpected filename {name}')
            row['path'] = prefix + name
            if row['flags'] & 2:
                dirs.append(row)
                visit(row, row['path']+'/')
            else:
                files.append(row)

    visit(record(pvd, 156, size))
    if len({r['path'] for r in files + dirs}) != len(files + dirs):
        raise ValueError('Duplicate path')
    volume = dict(filesystem='ISO 9660', system=pvd[8:40].decode().strip(),
                  volume_id=pvd[40:72].decode().strip(), application=pvd[574:702].decode().strip(),
                  sector_bytes=BLOCK, sectors=both(pvd, 80), directories=dirs)
    return volume, sorted(files, key=lambda f: f['sector'])


IRX = {
    'network stack / configuration': 'EZNETCTL NTGUI2 INETCTL EZNETCNF PPPOE SMAP INET NETCNF LIBNET PPP AN986 CXTMDM',
    'controller or serial I/O': 'PADMAN SIO2MAN SPDUART',
    'USB or input peripheral': 'USBD USBMLOAD USBINIT USBKB USBMOUSE LGKBM',
    'memory card': 'MCSERV MCMAN',
    'sound / synthesis': 'LIBSD SNDDRV EZMIDI MODMIDI MODHSYN SDRDRV',
    'disc streaming': 'CDSTREAM', 'system / expansion / RPC': 'MEM2MB SETINIT DEV9 MSIFRPC',
}


def purpose(path):
    p = Path(path)
    if p.suffix == '.IRX':
        return 'IOP module, ' + next((k for k, v in IRX.items() if p.stem in v.split()), 'unknown')
    if p.suffix == '.BGM':
        return 'voice track candidate' if '/VO' in path else 'streamed audio candidate'
    if p.suffix in ('.ESF', '.CSF'):
        return ('FJBO archive, ' if p.suffix == '.ESF' else 'CESF compressed archive, ') + p.stem
    exact = {
        'SLUS_207.44': 'EE boot ELF', 'NTGUI2.ELF': 'network settings EE ELF',
        'SYSTEM.CNF': 'boot settings', 'CLIENT.AUT': 'game client module',
        'SUPPORT.AUT': 'shared engine module', 'SETUP.AUT': 'setup module',
        'STATION.AUT': 'account UI module', 'MCERR.AUT': 'memory card error UI module',
        'UTIL.REL': 'SNR1 loader utilities', 'STATION.PAK': 'account UI and configuration',
        'PSVRPATH.DAT': 'patch path', 'NET.DB': 'network configuration lookup',
        'LOGIN.XML': 'login UI', 'PHRASES.TXT': 'multilingual phrases', 'WORDS.TXT': 'word list',
        'EULA.TXT': 'license text', 'TEXTURES.TXT': 'texture lookup', 'UISOUND.TXT': 'UI sound names',
    }
    return exact.get(p.name) or {
        '.16': 'loading / error surface candidate', '.BIN': 'character conversion table',
        '.RGB': 'network GUI background', '.PF': 'font candidate', '.PSS': 'movie program stream',
        '.CNF': 'network or device settings', '.SYS': 'memory card icon metadata',
        '.ICO': 'memory card icon', '.IMG': 'IOP ROM image', '.HD': 'sound bank header candidate',
        '.BD': 'sound bank payload candidate',
    }.get(p.suffix, 'unknown')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def extract_one(stream, row, directory, verify_only):
    target = directory / row['path']
    if not target.resolve().is_relative_to(directory.resolve()) or directory.is_symlink():
        raise ValueError('Unsafe target')
    stream.seek(row['offset'])
    h, remaining = hashlib.sha256(), row['size']
    out = None
    if not verify_only and not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        out = target.open('xb')
    try:
        while remaining:
            chunk = stream.read(min(4 << 20, remaining))
            if not chunk:
                raise EOFError(row['path'])
            if remaining == row['size']:
                row['magic_hex'] = chunk[:32].hex()
            h.update(chunk)
            if out:
                out.write(chunk)
            remaining -= len(chunk)
    finally:
        if out:
            out.close()
    if target.stat().st_size != row['size'] or digest(target) != h.hexdigest():
        raise ValueError(f'Extraction differs, refusing overwrite of {target}')
    row.update(sha256=h.hexdigest(), suspected_purpose=purpose(row['path']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso', type=Path, default=ISO, help='read-only path to your Frontiers ISO')
    parser.add_argument('--verify', action='store_true', help='check every extent without writing')
    args = parser.parse_args()
    image = args.iso.resolve(strict=True)
    before = image.stat()
    with image.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        if sha != EXPECTED:
            raise ValueError(f'Unsupported disc image. Expected Frontiers SHA-256 {EXPECTED}, got {sha}')
        volume, files = read_volume(stream, before.st_size)
        for row in files:
            extract_one(stream, row, ROOT/'extracted', args.verify)
    if image.stat().st_mtime_ns != before.st_mtime_ns:
        raise ValueError('Disc changed during processing')
    cnf = (ROOT/'extracted/SYSTEM.CNF').read_text('ascii')
    settings = dict(tuple(x.strip() for x in line.split('=', 1)) for line in cnf.splitlines() if '=' in line)
    boot = settings['BOOT2'].split('\\')[-1].split(';')[0]
    if not any(r['path'] == boot and r['magic_hex'].startswith('7f454c46') for r in files):
        raise ValueError('BOOT2 did not resolve to an ELF')
    volume.update(source=image.name, sha256=sha, bytes=before.st_size, config=settings, boot=boot,
                  file_count=len(files), file_bytes=sum(f['size'] for f in files),
                  unique_sha256=len({f['sha256'] for f in files}),
                  extensions=dict(Counter(Path(f['path']).suffix for f in files)))
    report = ROOT/'analysis/disc.json'
    if args.verify:
        if json.loads(report.read_text('utf8')) != dict(volume, files=files):
            raise ValueError('Manifest mismatch')
    else:
        report.parent.mkdir(exist_ok=True)
        report.write_text(json.dumps(dict(volume, files=files), indent=2)+'\n', encoding='utf8')
        (ROOT/'original').mkdir(exist_ok=True)
        (ROOT/'original/disc.sha256').write_text(f'{sha}  {image.name}\n', encoding='utf8')
        with (report.parent/'inventory.tsv').open('w', encoding='utf8', newline='') as fp:
            writer = csv.DictWriter(fp, ['path','size','sha256','suspected_purpose','sector','offset',
                                         'identifier','flags','date_hex','magic_hex'], delimiter='\t')
            writer.writeheader()
            writer.writerows(sorted(files, key=lambda r: r['path']))
    print({k:v for k,v in volume.items() if k!='directories'})


if __name__ == '__main__':
    main()
