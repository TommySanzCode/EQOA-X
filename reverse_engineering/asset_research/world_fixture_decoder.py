"""Decode one bounded LAVASTM terrain fixture by sparse reads from the original ISO.

No original files are changed or game code executed. This is a fixed fixture,
not a general world loader. See WORLD_FIXTURE_PLAN.md for source-code evidence.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

from asset_archive import Cursor, open_asset
import mesh_decoder as meshlib

ASSET = '/DATA2/LAVASTM.ESF'
SIZE = 17054919
ISO_OFFSET = 2373898240
READ_CAP = 512 * 1024
HASHES = {
    0x1043b47: '1087761784b871254b5649a2fe0d1037f8ff4cc1bd54d0f40fd75034e41a4681',
    0x7f1d88: '4031b39670fc57a2af87072b25574a25c4237fafa9d545d004fdb068cba3d426',
    0x7f4974: 'c5f7edd3dca2e5237a03531303b971efbc69b084d71c53733515eea580e3be74',
    0x1d8662: 'ebd9286461f0b949590fe03d43d8f8a5e01130e7daec8dc8fe315902b0e37e5c',
    0x1d868e: '4d9c07d2b2cff88c433da4ad7f8ce4c826c9cf7f1f614d69deafbe62bd950828',
    0x5c: 'bfe00979765339afb675ea49aca9890a2d3b80393f803130d292feb0ab887956',
    0x4e7fd: '1f500666d402cc09512d01d0fdb79c100f94c11a07a614a1dd40c9fb1ecbb56a',
    0x10d43: '8c15ce7fc232c1497e0ca5e3afe6412a8e6251b8220a0e3f1c406047041ecc57',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def within(points, low, high):
    return all(low[i] <= p[i] <= high[i] for p in points for i in range(3))


def read_fixture(reader, roots, source):
    """Return validated render data and small RGBA mip buffers, with no writes."""
    require(reader.size == SIZE and source['stored_size'] == SIZE
            and source['iso_byte_offset'] == ISO_OFFSET, 'Unexpected source extent')
    require(source['esf']['objects'] == 17769 and len(roots) == 1,
            'Unexpected fixture tree')
    nodes = {n.offset: n for root in roots for n in root.walk()}
    payload_records = []

    def node_at(offset, kind, version=None, length=None):
        n = nodes[offset]
        require(n.kind == kind and (version is None or n.version == version),
                f'Unexpected object type/version at {offset:#x}')
        require(length is None or n.payload_size == length,
                f'Unexpected payload size at {offset:#x}')
        return n

    def child(n, kind):
        found = [c for c in n.children if c.kind == kind]
        require(len(found) == 1, f'Expected one {kind:#x} child at {n.offset:#x}')
        return found[0]

    def payload(n, cap=4096):
        data = n.payload(reader, maximum=cap)
        payload_records.append({'object_offset': n.offset, 'payload_offset': n.payload_offset,
                                'payload_size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        return data

    proxy_node = node_at(0x1043b47, 0x8210, 2, 116)
    c = Cursor(payload(proxy_node))
    require(c.read('i') == 2, 'Expected two world-zone proxies')
    proxies = []
    for _ in range(2):
        zone_offset, base_offset, base_size = c.read('2QI')
        values = c.read('9f')
        require(all(math.isfinite(x) for x in values), 'Nonfinite world-zone proxy')
        z = node_at(zone_offset, 0x3000, 1)
        b = node_at(base_offset, 0x3200, 1)
        require(b.parent is z and b.end - b.offset == base_size,
                'World-zone proxy does not match zone/base tree bounds')
        proxies.append({'zone_offset': zone_offset, 'base_offset': base_offset,
                        'base_size': base_size, 'position_metadata': values[:3],
                        'bounds_min': values[3:6], 'bounds_max': values[6:]})
    c.finish()
    require(proxies[0]['zone_offset'] == 0x38 and proxies[0]['base_offset'] == 0x7e4c20,
            'Unexpected first zone proxy')
    zone = nodes[0x38]
    zone_base = nodes[0x7e4c20]
    resources = child(zone, 0x3100)
    translations_node = node_at(0x7f1d88, 0x3250, 0, 76)
    require(translations_node.parent is zone_base, 'Translations outside selected zone base')
    c = Cursor(payload(translations_node))
    count = c.read('i')
    require(count == 6, 'Unexpected translation count')
    translations = [c.read('3f') for _ in range(count)]
    c.finish()
    require(all(math.isfinite(x) for row in translations for x in row), 'Nonfinite translation')

    room_node = node_at(0x7f4974, 0x3240, 2, 44)
    room_array = child(zone_base, 0x3230)
    require(room_node.parent is room_array and room_array.children[199] is room_node,
            'Room index/parent mismatch')
    c = Cursor(payload(room_node))
    sprite_id, palette_id, flags = c.read('3I')
    room_min, room_max = c.read('3f'), c.read('3f')
    portals, portal_vertices = c.read('2i')
    c.finish()
    require(portals == portal_vertices == 0, 'Fixture requires zero portals')
    require(flags == 1, 'Unexpected room flags')
    require(all(math.isfinite(x) for x in (*room_min, *room_max)), 'Nonfinite room bounds')

    sub = node_at(0x1d8656, 0x2310)
    require(sub.parent is resources and sub.end - sub.offset == 260,
            'Sub-sprite is outside selected zone resources or has changed size')
    header = node_at(0x1d8662, 0x2311, 0, 32)
    require(header is child(sub, 0x2311), 'Wrong sprite header parent')
    c = Cursor(payload(header))
    header_sprite, header_palette = c.read('2I')
    sprite_min, sprite_max = c.read('3f'), c.read('3f')
    c.finish()
    require(sprite_id == header_sprite == 0x1d95480e, 'Room/sprite resource ID mismatch')
    require(palette_id == header_palette == 0x0ab25ba3, 'Room/sprite palette ID mismatch')
    primitive = node_at(0x1d868e, 0x1200, 2, 116)
    require(primitive is child(sub, 0x1200), 'Wrong primitive parent')
    payload(primitive)
    mesh = meshlib.decode_mesh(primitive, reader)
    require(mesh['format'] == 4 and mesh['packing'] == [5, 10, 7]
            and mesh['vertex_count'] == 4 and mesh['primitive_count'] == 1,
            'Unexpected primitive layout')
    require(mesh['material_run_count'] == 1 and mesh['strips'][0]['material'] == 3,
            'Unexpected primitive material selection')
    mesh['local_bounds_min'], mesh['local_bounds_max'] = mesh['bounds_min'], mesh['bounds_max']
    for vertex in mesh['vertices']:
        require(0 <= vertex['group'] < count, 'Vertex group outside translation array')
        local = vertex['position']
        vertex['packed_position'] = [round(x * (2 ** mesh['packing'][0])) for x in local]
        vertex['local_position'] = local
        vertex['position'] = [local[i] + translations[vertex['group']][i] for i in range(3)]
    points = [v['position'] for v in mesh['vertices']]
    require(within(points, sprite_min, sprite_max), 'World vertices outside sprite bounds')
    require(within(points, room_min, room_max), 'World vertices outside room bounds')
    mesh['bounds_min'] = [min(p[i] for p in points) for i in range(3)]
    mesh['bounds_max'] = [max(p[i] for p in points) for i in range(3)]
    mesh.update({'subsprite_id': sprite_id, 'material_palette_id': palette_id,
                 'declared_bounds_min': sprite_min, 'declared_bounds_max': sprite_max,
                 'within_declared_bounds': True, 'position_space': 'world',
                 'position_formula': 'packed_position * 2^-5 + zone_pretranslations[group]',
                 'owner_offset': zone.offset, 'obj': 'lavastm_room199.obj'})

    palette = node_at(0x50, 0x1110)
    require(palette.parent is resources, 'Palette outside selected zone resources')
    palette_header = node_at(0x5c, 0x1111, 1, 4)
    require(child(palette, 0x1111) is palette_header, 'Wrong palette header parent')
    require(struct.unpack('<I', payload(palette_header))[0] == palette_id, 'Palette ID mismatch')
    materials_node = child(palette, 0x1101)
    require(materials_node.offset == 0x4e6dd and len(materials_node.children) == 8,
            'Unexpected palette material array')
    materials = []
    for index, n in enumerate(materials_node.children):
        require(n.kind == 0x1100 and n.version == 3 and n.payload_size <= 256,
                'Unexpected fixture material layout')
        payload(n)
        material = meshlib.decode_material(n, reader)
        material.update({'palette_id': palette_id, 'palette_index': index})
        materials.append(material)
    require(materials[3]['object_offset'] == 0x4e7fd, 'Wrong material entry 3')
    mesh['material_indices'] = list(range(8))
    used = sorted({s['material'] for s in mesh['strips']})
    require(all(i < len(materials) for i in used), 'Material index outside palette')
    surface_ids = {layer['surface_id'] for i in used for layer in materials[i]['layers']
                   if layer['surface_id'] != 0}
    require(surface_ids == {0x60a69a5c}, 'Unexpected used surface IDs')
    surface_array = child(palette, 0x1001)
    candidates = []
    for n in surface_array.children:
        require(n.kind == 0x1000 and n.payload_size >= 24, 'Unexpected palette surface object')
        if struct.unpack('<I', reader.read(n.payload_offset, 4))[0] in surface_ids:
            candidates.append(n)
    require(len(candidates) == 1, 'Used surface not uniquely defined inside referenced palette')
    surface_node = candidates[0]
    require(surface_node.offset == 0x10d43 and surface_node.version == 0
            and surface_node.payload_size == 22925, 'Unexpected surface extent')
    payload(surface_node, 64 * 1024)
    images = []
    original_png = meshlib.png
    try:
        # Capture this helper's generated pixels until every fixture gate passes.
        meshlib.png = lambda path, w, h, rgba: images.append((path.name, w, h, rgba))
        surface = meshlib.decode_surface(surface_node, reader, Path('.'))
    finally:
        meshlib.png = original_png
    require(surface['width'] == surface['height'] == 128
            and len(surface['mipmaps']) == 8 and len(images) == 8,
            'Unexpected surface dimensions/mip count')
    for record in payload_records:
        if record['object_offset'] in HASHES:
            require(record['sha256'] == HASHES[record['object_offset']],
                    f"Fixture payload hash changed at {record['object_offset']:#x}")
    require(reader.bytes_read <= READ_CAP, 'Fixture exceeded bounded ISO read budget')
    report = {
        'schema': 'eqoa-world-fixture-1', 'source': source,
        'source_payloads': payload_records,
        'read_budget': {'maximum_bytes': READ_CAP, 'bytes_read': reader.bytes_read,
                        'archive_extracted': False},
        'world_zone_proxies': proxies, 'selected_zone': 0,
        'pretranslations': translations, 'pretranslations_object_offset': translations_node.offset,
        'room': {'index': 199, 'object_offset': room_node.offset, 'sprite_id': sprite_id,
                 'material_palette_id': palette_id, 'flags': flags,
                 'bounds_min': room_min, 'bounds_max': room_max,
                 'portal_count': portals, 'portal_vertex_count': portal_vertices},
        'meshes': [mesh], 'materials': materials, 'surfaces': [surface],
        'used_palette_indices': used,
        'proof': {'sprite_and_palette_ids_match_room': True, 'world_bounds_match_sprite': True,
                  'world_bounds_match_room': True, 'all_decoded_payloads_end_exactly': True,
                  'known_payload_hashes_match': True},
        'source_functions': {
            'ParseWorldZoneProxies': '0x00856248', 'ParseZonePreTranslations': '0x00854df8',
            'ParseZoneRoom': '0x00854ff8', 'ParsePrimBuffer': '0x0084e3b8',
            'VertexGroup': '0x0081ab08', 'VertexPacked': '0x0081a468',
            'PickPrimBufferPackVUNCG': '0x00829720', 'DrawPrimBufferTessPackVUNCG': '0x00822e10',
            'VIZone_SetPretranslations': '0x008b02d8', 'ParseMaterialPalObj': '0x00851598',
            'ParseMaterial': '0x00851810', 'ParseSurfaceObj': '0x00851178'},
        'limits': [
            'One fixed room fixture; no general world loader, collision, portals, or zone streaming.',
            'No actor placement/LOD, animation, water/lava effect, or original GS material pipeline.',
            'Packed source colors retained; actual renderer color shifts/blending are not reproduced.',
            'Eight material metadata entries retained; only the texture used by this mesh was read/exported.',
            'Surface selected inside referenced palette; global duplicate resource reuse rules remain unimplemented.',
            'OBJ uses world positions and diagnostic triangle orientation; no original culling-state claim.',
            'Source function addresses are synthetic SUPPORT analysis VAs, not runtime addresses.',
        ],
    }
    return report, images


def export_obj(mesh, path):
    lines = ['# EQOA LAVASTM zone 0 room 199, decoded world coordinates.',
             '# position = packed_position / 32 + zone_pretranslations[group].',
             '# Diagnostic triangle orientation; original culling/blending is not reproduced.']
    lines += ['v ' + ' '.join(map(str, v['position'])) for v in mesh['vertices']]
    lines += ['vt ' + ' '.join(map(str, v['uv'])) for v in mesh['vertices']]
    lines += ['vn ' + ' '.join(map(str, v['normal'])) for v in mesh['vertices']]
    lines += ['f ' + ' '.join(f'{i+1}/{i+1}/{i+1}' for i in face['indices'])
              for face in mesh['triangles']]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def self_test():
    """Exercise semantic and integrity gates using read overlays, with no writes."""
    class OverlayReader:
        def __init__(self, reader, offset, replacement):
            self.reader, self.offset, self.replacement = reader, offset, replacement

        @property
        def size(self):
            return self.reader.size

        @property
        def bytes_read(self):
            return self.reader.bytes_read

        def read(self, offset, count):
            data = bytearray(self.reader.read(offset, count))
            start = max(offset, self.offset)
            end = min(offset + count, self.offset + len(self.replacement))
            if start < end:
                data[start - offset:end - offset] = self.replacement[start - self.offset:end - self.offset]
            return bytes(data)

    tests = [
        ('group range', 0x1d868e + 12 + 32 + 8 + 17, struct.pack('<h', 6), 'Vertex group outside'),
        ('palette link', 0x7f4974 + 12 + 4, struct.pack('<I', 0), 'Room/sprite palette ID mismatch'),
        ('run count', 0x1d868e + 12 + 8, struct.pack('<i', 2), 'Invalid material-run count'),
        ('translation count', 0x7f1d88 + 12, struct.pack('<i', 7), 'Unexpected translation count'),
        ('surface palette count', 0x10d43 + 12 + 20, struct.pack('<i', 0), 'Invalid indexed8 palette'),
        ('payload integrity', 0x1d868e + 12 + 32 + 8 + 13, b'\1', 'Fixture payload hash changed'),
    ]
    with open_asset(ASSET) as (reader, roots, source):
        baseline, images = read_fixture(reader, roots, source)
        require(len(images) == 8 and baseline['meshes'][0]['bounds_min'] == [5383.0, 89.9375, 5250.0],
                'Baseline self-test mismatch')
    for name, offset, replacement, expected in tests:
        with open_asset(ASSET) as (reader, roots, source):
            try:
                read_fixture(OverlayReader(reader, offset, replacement), roots, source)
            except ValueError as error:
                require(expected in str(error), f'Wrong failure for {name}: {error}')
            else:
                raise ValueError(f'Malformed {name} was accepted')
    print(json.dumps({'self_test': 'passed', 'baseline': True, 'rejected_mutations': len(tests),
                      'files_written': 0}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'world_fixture_examples')
    parser.add_argument('--report', type=Path, default=Path(__file__).parent / 'world_fixture_report.json')
    parser.add_argument('--self-test', action='store_true', help='Validate baseline and read-overlay mutations without writing outputs')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    with open_asset(ASSET) as (reader, roots, source):
        report, images = read_fixture(reader, roots, source)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, width, height, rgba in images:
        meshlib.png(args.output / name, width, height, rgba)
    export_obj(report['meshes'][0], args.output / report['meshes'][0]['obj'])
    data_path = args.output / 'decoded_world_fixture.json'
    data_path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    files = [data_path, args.output / report['meshes'][0]['obj']]
    files += [args.output / name for name, *_ in images]
    summary = {'schema': report['schema'], 'source': report['source'],
               'read_budget': report['read_budget'], 'room': report['room'],
               'proof': report['proof'], 'limits': report['limits'],
               'vertices': 4, 'triangles': 2, 'material_run_count': 1,
               'palette_entry_count': 8, 'used_palette_indices': [3],
               'world_bounds_min': report['meshes'][0]['bounds_min'],
               'world_bounds_max': report['meshes'][0]['bounds_max'],
               'outputs': [{'path': str(p.resolve()), 'size': p.stat().st_size,
                            'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(args.report), 'data': str(data_path),
                      'bytes_read': report['read_budget']['bytes_read'],
                      'vertices': 4, 'triangles': 2, 'mipmaps': len(images)}))


if __name__ == '__main__':
    main()
