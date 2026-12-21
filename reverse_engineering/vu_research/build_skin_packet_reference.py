"""Reconstruct format-5 CPU VIF packets from bounded, read-only disc fixtures.

This is a static reference to VIPrimBuffer::{Begin,Vertex,End}, not an emulator.
Only the explicitly written V3 lanes are represented; their W lanes stay unknown.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / 'asset_research'
sys.path.insert(0, str(ASSETS))
from asset_archive import Cursor, open_asset


def require(test, message):
    if not test:
        raise ValueError(message)


def packet(vertices, uv_bits):
    require(0 <= uv_bits <= 14, 'reference only supports positive signed16 UV unity')
    require(3 <= len(vertices) <= 58, 'strip exceeds this double-buffer reference capacity')
    out = bytearray(struct.pack('<8I', 0, 0, 0, 0x6c018000, len(vertices), 0, 0, 0))
    for i, v in enumerate(vertices):
        require(len(v) == 16, 'packed vertex field count')
        out.extend(struct.pack('<I6hI4b4b4B', 0x69028000 | (5*i + 1),
                               *v[:5], 1 << uv_bits, 0x6e038000 | (5*i + 3),
                               *v[5:8], 0, *v[12:16],
                               *(0 if b == 255 else b for b in v[8:12])))
    out.extend(struct.pack('<4I', 0, 0, 0, 0x1400029c))
    return bytes(out)


def read_packet(data):
    """Independent command walk: equal STCYCL WL/CL / STMOD 0 assumed.

    Return relative qword addresses. This does not simulate TOPS toggling,
    V3's indeterminate W value, VIF stalls or microinstruction execution.
    """
    require(len(data) >= 48 and len(data) % 16 == 0, 'packet framing')
    c, memory, calls = Cursor(data), {}, []
    while c.pos < len(data):
        word = c.read('I')
        if word == 0:
            continue
        cmd = (word >> 24) & 127
        require(word >> 31 == 0, 'unexpected interrupt flag')
        if cmd == 0x14:
            calls.append(word & 0xffff)
            require(c.pos == len(data), 'MSCAL must terminate reference packet')
            continue
        require(cmd in (0x69, 0x6e, 0x6c), 'unsupported VIF opcode')
        require(word & 0x8000 and not word & 0x4000, 'expected TOPS relative signed UNPACK')
        require(not word & 0x3c00, 'reserved address bits')
        count, addr = (word >> 16) & 255, word & 1023
        require(count > 0 and addr + count <= 0x125, 'UNPACK outside selected primitive buffer')
        for q in range(count):
            require(addr + q not in memory, 'overlapping UNPACK')
            if cmd == 0x69:
                values = [*c.read('3h'), None]
            elif cmd == 0x6e:
                values = list(c.read('4b'))
            else:
                values = list(c.read('4i'))
            memory[addr + q] = values
    require(calls == [0x29c], 'expected one RStrip4 call')
    require(0 in memory and memory[0][1:] == [0, 0, 0], 'missing count header')
    count = memory[0][0]
    require(3 <= count <= 58 and set(memory) == set(range(1 + 5*count)), 'vertex count/address mismatch')
    return memory


def verify_mesh(node, reader, decoded):
    raw = node.payload(reader)
    require(hashlib.sha256(raw).hexdigest() == decoded['payload_sha256'], 'source payload hash differs')
    c = Cursor(raw)
    if node.version > 1:
        c.read('I')
    fmt, runs, strips, count, pos_bits, uv_bits, normal_bits = c.read('7i')
    require(fmt == 5 and [pos_bits, uv_bits, normal_bits] == decoded['packing'], 'format/packing mismatch')
    results, first, sentinel, largest = [], 0, 0, 0
    selected = None
    for index in range(strips):
        n, material = c.read('2i')
        require(decoded['strips'][index] == {'first': first, 'count': n, 'material': material}, 'strip mismatch')
        vertices = [c.read('5h3b4B4b') for _ in range(n)]
        blob = packet(vertices, uv_bits)
        memory = read_packet(blob)
        for j, v in enumerate(vertices):
            saved = decoded['vertices'][first + j]
            require(list(v[8:12]) == saved['bones'] and list(v[12:16]) == saved['weights_raw'], 'skin field mismatch')
            require([x / 2**pos_bits for x in v[:3]] == saved['position'], 'position mismatch')
            require([x / 2**uv_bits for x in v[3:5]] == saved['uv'], 'UV mismatch')
            require([x / 127 for x in v[5:8]] == saved['normal'], 'diagnostic normal mismatch')
            expected = [list(v[:3]) + [None], list(v[3:5]) + [1 << uv_bits, None],
                        list(v[5:8]) + [0], list(v[12:16]), [0 if b == 255 else b for b in v[8:12]]]
            require([memory[1 + 5*j + k] for k in range(5)] == expected, 'mapped vertex mismatch')
            for b, w in zip(v[8:12], v[12:16]):
                require(b == 255 and w == 0 or b < 128, 'signed bone unpack outside proven fixture scope')
                sentinel += b == 255
        results.append({'strip': index, 'vertices': n, 'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest()})
        if index == 0:
            selected = (blob, memory)
        first += n
        largest = max(largest, n)
    c.finish()
    require(first == count == decoded['vertex_count'], 'vertex count mismatch')
    weight_scale = struct.unpack('<f', struct.pack('<I', 0x3c010204))[0]
    return {'object_offset': node.offset, 'payload_sha256': hashlib.sha256(raw).hexdigest(),
            'vertex_count': first, 'strip_count': strips, 'largest_strip_vertices': largest,
            'sentinel_slots_remapped_to_zero': sentinel, 'all_signed_bone_unpacks_nonnegative': True,
            'packing_qword18': [2.0**-pos_bits, 2.0**-uv_bits, 2.0**-normal_bits, weight_scale],
            'packet_records': results, 'all_explicit_lanes_match_source': True}, selected


def self_test(blob):
    checks = []
    def reject(name, changed):
        try:
            read_packet(changed)
        except (ValueError, struct.error):
            checks.append(name)
        else:
            raise AssertionError(f'accepted malformed {name}')
    reject('truncated', blob[:-1])
    for name, offset, word in [('wrong_entry', len(blob)-4, 0x1400029d),
                               ('unsigned_unpack', 32, 0x6902c001),
                               ('outside_buffer', 32, 0x69028124),
                               ('overlap_header', 32, 0x69028000),
                               ('false_vertex_count', 16, 1),
                               ('unknown_command', 0, 0x55000000)]:
        changed = bytearray(blob)
        struct.pack_into('<I', changed, offset, word)
        reject(name, changed)
    return checks


def startup_vif_reference():
    path = HERE.parent / 'extracted' / 'SLUS_207.44'
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(digest == '40909bc57f83be237a5dbbaef1ca935c98188fddfa4ffc715039e1d3307fdcd2', 'BOOT hash differs')
    require(raw[:6] == b'\x7fELF\x01\x01', 'expected ELF32 LE')
    h = struct.unpack_from('<16sHHIIIIIHHHHHH', raw)
    address = 0x14a750
    candidates = []
    for index in range(h[12]):
        section = struct.unpack_from('<10I', raw, h[6] + index*h[11])
        if section[1] != 8 and section[2] & 2 and section[3] <= address and address+32 <= section[3]+section[5]:
            candidates.append(section[4] + address - section[3])
    require(len(candidates) == 1, 'ambiguous reset-data mapping')
    offset = candidates[0]
    words = struct.unpack_from('<8I', raw, offset)
    require(words == (0x01000404, 0x20000000, 0, 0x05000000, 0x06000000, 0x03000000, 0x02000000, 0x04000000), 'reset command bytes differ')
    return {'boot_sha256': digest, 'data_address': address, 'file_offset': offset,
            'words': [f'0x{x:08x}' for x in words], 'caller': 'BOOT main 0x100200 -> sceGsResetPath 0x1164b8',
            'commands': ['STCYCL WL=4 CL=4', 'STMASK mask=0 (next word is payload)', 'STMOD mode=0',
                         'MSKPATH3=0', 'BASE=0', 'OFFSET=0', 'ITOP=0'],
            'scope': 'Verified startup initializer; later full-program VIF state changes not exhaustively audited.'}


def main():
    records, selected = [], None
    with open_asset('/DATA/CHAR.ESF') as (reader, roots, source):
        nodes = {n.offset: n for root in roots for n in root.walk()}
        for ident in (0x686d, 0x3f22c, 0x6aeb9):
            path = ASSETS / 'character_mesh_examples' / f'char_sprite_{ident:08x}.json'
            document = json.loads(path.read_text(encoding='utf-8'))
            for mesh in document['meshes']:
                record, sample = verify_mesh(nodes[mesh['object_offset']], reader, mesh)
                record.update(sprite_offset=ident, decoded_fixture_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
                records.append(record)
                if ident == 0x6aeb9:
                    selected = sample
    require(selected is not None, 'missing paired character fixture')
    blob, memory = selected
    (HERE / 'skin_packet_reference.bin').write_bytes(blob)
    report = {'schema_version': 1, 'scope': 'Static CPU packet reconstruction; no original instructions executed.',
              'source': source, 'fixtures': records,
              'total_vertices_checked': sum(x['vertex_count'] for x in records),
              'total_strips_checked': sum(x['strip_count'] for x in records),
              'sample': {'sprite_offset': 0x6aeb9, 'mesh_offset': 0x85a45, 'strip_index': 0,
                         'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest(),
                         'relative_qwords': memory}, 'malformed_checks_passed': self_test(blob),
              'startup_vif_reference': startup_vif_reference(),
              'limits': ['VIF map assumes equal STCYCL WL/CL and STMOD 0, matching verified startup4:4/mode0; subsequent global state changes not exhaustively traced.',
                         'No DMA execution, TOPS toggling, stalls, or V3 indeterminate W behavior simulated.',
                         'Current mesh JSON normal components use raw/127 as a diagnostic normalization. Uploaded normal packing scalar is 2^-normal_bits (1/128 for these fixtures).',
                         'VU microcode determines when/how these inputs and scales are used. No final skinning or shading equivalence claimed.'],
              'cpu_evidence_synthetic_addresses': {'Begin': '0x81a0d8', 'Vertex': '0x81a468', 'End': '0x81ab18',
                  'SetPacking': '0x819f90', 'Unlock': '0x819ed0', 'DrawPrimBufferPackVUNBW': '0x823a88',
                  'UploadMatrices': '0x824740', 'SetObjectBlends': '0x81c8b8', 'SetBlendMatrices': '0x866478'}}
    (HERE / 'skin_packet_reference.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'vertices': report['total_vertices_checked'], 'strips': report['total_strips_checked'],
                      'sample_bytes': len(blob), 'malformed_checks': len(report['malformed_checks_passed'])}))


if __name__ == '__main__':
    main()
