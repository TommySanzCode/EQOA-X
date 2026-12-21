"""Read-only metadata and strings from recovered Frontiers frontend modules.

Only outputs files beneath this new source_work folder; never executes game code.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import struct

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('snr', ROOT / 'module_research/inspect_snr.py')
snr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snr)

def main():
    result = {}
    for name in ['STATION', 'SETUP']:
        path = ROOT / 'module_research/recovered_AUT' / (name + '.REL')
        summary, symbols, relocations = snr.inspect_snr(path)
        data = path.read_bytes()
        strings = [{'offset': m.start(), 'offset_hex': hex(m.start()),
                    'text': m.group().decode('ascii')}
                   for m in re.finditer(rb'[\x20-\x7e]{4,}', data)]
        (OUT / (name + '.strings.json')).write_text(json.dumps(strings, indent=2) + '\n')
        (OUT / (name + '.symbols.json')).write_text(json.dumps(symbols, indent=2) + '\n')
        (OUT / (name + '.relocations.json')).write_text(json.dumps(relocations, indent=2) + '\n')
        defs = [s for s in symbols if s['kind'] == 'definition']
        interesting = [s for s in strings if re.search(
            r'menu|login|password|station|account|connect|frontier|everquest|press|select|cancel|confirm|\.csf|\.tga|\.raw|PlayStation|Cross|Triangle|Square|Circle', s['text'], re.I)]
        result[name] = {'summary': summary, 'definitions': defs, 'interesting_strings': interesting}
    pak_path = ROOT / 'extracted/STATION.PAK'
    pak = pak_path.read_bytes()
    pos = 0
    records = []
    while pos < len(pak):
        record_start = pos
        name_len = struct.unpack_from('>I', pak, pos)[0]
        pos += 4
        if not 1 <= name_len <= 1024 or pos + name_len + 4 > len(pak):
            raise ValueError(('bad filename length', record_start, name_len))
        raw_name = pak[pos:pos+name_len]
        if b'\x00' in raw_name:
            raise ValueError(('null in filename', record_start))
        name = raw_name.decode('ascii')
        pos += name_len
        size = struct.unpack_from('>I', pak, pos)[0]
        pos += 4
        if pos + size > len(pak):
            raise ValueError(('truncated payload', record_start, size))
        payload = pak[pos:pos+size]
        record = dict(name=name, record_offset=record_start, payload_offset=pos, size=size,
                      sha256=hashlib.sha256(payload).hexdigest())
        records.append(record)
        if name.lower().endswith('.xml'):
            safe = name.replace('/', '__').replace('\\', '__')
            (OUT / safe).write_bytes(payload)
        pos += size
    result['STATION_PAK'] = dict(path=str(pak_path), size=len(pak),
                                sha256=hashlib.sha256(pak).hexdigest(), records=records)
    (OUT / 'frontend_metadata.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'module_counts': {name:len(result[name]['interesting_strings']) for name in ['STATION','SETUP']},
                      'pak_records':records}, indent=2))

if __name__ == '__main__':
    main()
