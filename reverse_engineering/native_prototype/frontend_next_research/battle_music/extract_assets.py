"""Extract only the eight original Frontiers battle streams; never alter the ISO.

The 0x20000-chunk / 0x10000-channel layout is recovered in the adjacent IOP
source contract. Header histograms describe bytes, not an audio parity claim.
"""
import collections
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ISO_HASH = '87a3924901f18ff9cdef6846177d35292e73377e88b05a9b7a872272c5192d2b'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect(data):
    assert data and len(data) % 0x20000 == 0, 'Stream is not a complete stereo read unit'
    channels = [bytearray(), bytearray()]
    for offset in range(0, len(data), 0x20000):
        for channel in range(2):
            channels[channel].extend(data[offset + channel * 0x10000:offset + (channel + 1) * 0x10000])
    rows = []
    for data_channel in channels:
        headers = data_channel[::16]
        rows.append({
            'bytes': len(data_channel), 'sha256': sha(data_channel),
            'adpcm_blocks': len(headers),
            'filter_counts': dict(sorted(collections.Counter(v >> 4 for v in headers).items())),
            'shift_counts': dict(sorted(collections.Counter(v & 15 for v in headers).items())),
            'original_flag_counts': dict(sorted(collections.Counter(data_channel[1::16]).items())),
            'supported_decoder_filters': all(v >> 4 <= 4 for v in headers),
        })
    return {'stereo_read_units': len(data)//0x20000, 'channels': rows}


def main():
    inventory_path = ROOT/'iso_inventory.json'
    inventory = json.loads(inventory_path.read_text())
    iso = Path(inventory['source']).resolve(strict=True)
    assert inventory['sha256'] == ISO_HASH and iso.stat().st_size == inventory['image_size']
    entries = {e['path']: e for e in inventory['entries']}
    output = HERE/'assets'
    output.mkdir(exist_ok=True)
    result = {'schema': 1, 'iso_sha256': ISO_HASH, 'files': {},
              'inventory_sha256': sha(inventory_path.read_bytes()),
              'extractor_sha256': sha(Path(__file__).read_bytes()),
              'limit': 'Original file bytes and block layout only. No emulated, native, or PS2 audio waveform equivalence is established.'}
    with iso.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == ISO_HASH, 'Original image hash differs'
        for track in range(1, 9):
            name = f'BATTLE{track:02}.BGM'
            entry = entries['/BGM/'+name]
            assert not entry['directory'] and not entry['flags'] & 128
            assert 0 <= entry['offset'] < entry['offset'] + entry['size'] <= inventory['image_size']
            assert entry['offset'] == entry['extent'] * inventory['sector_size']
            stream.seek(entry['offset'])
            data = stream.read(entry['size'])
            assert len(data) == entry['size'] and data[:32].hex() == entry['magic_hex']
            destination = output/name
            if destination.exists():
                assert destination.read_bytes() == data, 'Existing extraction differs; never overwrite it'
            else:
                with destination.open('xb') as target:
                    target.write(data)
            assert sha(destination.read_bytes()) == sha(data)
            result['files'][name] = {'iso_path': entry['path'], 'offset': entry['offset'],
                                    'bytes': len(data), 'sha256': sha(data), **inspect(data)}
    report = output/'inventory.json'
    if report.exists():
        assert json.loads(report.read_text()) == result, 'Existing manifest differs; retain it for review'
    else:
        with report.open('x') as target:
            target.write(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'tracks': len(result['files']), 'bytes': sum(r['bytes'] for r in result['files'].values()),
                      'all_filters_supported': all(c['supported_decoder_filters'] for r in result['files'].values() for c in r['channels']),
                      'manifest_sha256': sha(report.read_bytes())}, indent=2))


if __name__ == '__main__':
    main()
