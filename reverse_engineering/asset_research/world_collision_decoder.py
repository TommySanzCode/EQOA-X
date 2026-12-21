"""Decode the 64-byte collision sibling of LAVASTM zone 0 room 199.

Read-only sparse ISO access. No walking physics, engine execution, or claims of
complete collision equivalence. Source evidence is documented in WORLD_COLLISION.md.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

from asset_archive import Cursor, open_asset

ASSET = '/DATA2/LAVASTM.ESF'
READ_CAP = 256 * 1024
COLLISION_OFFSET = 0x1d870e
HASHES = {
    COLLISION_OFFSET: 'c8e47a6b056fb21d64edd885afdb29e41b701a22784c39c5bafee6fb7cec0964',
    0x7f1d88: '4031b39670fc57a2af87072b25574a25c4237fafa9d545d004fdb068cba3d426',
    0x7f4974: 'c5f7edd3dca2e5237a03531303b971efbc69b084d71c53733515eea580e3be74',
    0x1d8662: 'ebd9286461f0b949590fe03d43d8f8a5e01130e7daec8dc8fe315902b0e37e5c',
    0x1d868e: '4d9c07d2b2cff88c433da4ad7f8ce4c826c9cf7f1f614d69deafbe62bd950828',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounds(vertices):
    return {'min': [min(v['position'][i] for v in vertices) for i in range(3)],
            'max': [max(v['position'][i] for v in vertices) for i in range(3)]}


def engine_plane(a, b, c):
    """VIPlane::operator() at 0x008144c0: normalize((c-b) cross (b-a))."""
    u = [c[i] - b[i] for i in range(3)]
    v = [b[i] - a[i] for i in range(3)]
    normal = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
    length = math.sqrt(sum(x*x for x in normal))
    if length == 0:
        return None
    normal = [x / length for x in normal]
    return {'normal': normal, 'offset': -sum(normal[i] * a[i] for i in range(3))}


def decode_collision(data, translations):
    """Bounded version-2, format-3 leaf decoder; exact payload end required."""
    require(len(data) <= 65536, 'Collision payload exceeds bounded decoder scope')
    require(0 < len(translations) <= 32 and all(len(t) == 3 and all(math.isfinite(x) for x in t)
                                             for t in translations), 'Invalid translation array')
    cursor = Cursor(data)
    fmt, group_count, primitive_count, vertex_count, packing = cursor.read('5i')
    require(fmt == 3, 'Only collision input format 3 is supported')
    require(0 < group_count <= primitive_count <= 4096 and 3 <= vertex_count <= 32767,
            'Invalid collision group/primitive/vertex counts')
    require(0 <= packing <= 30, 'Invalid collision position packing exponent')
    require(20 + 12 * primitive_count + 8 * vertex_count == len(data),
            'Collision layout does not match declared counts')
    vertices, primitives, groups, triangles = [], [], [], []
    previous_key = -1
    for primitive_index in range(primitive_count):
        record_offset = cursor.pos
        count, group_key, hit_tag = cursor.read('3i')
        require(3 <= count <= vertex_count - len(vertices), 'Invalid collision strip vertex count')
        if group_key != previous_key:
            groups.append({'index': len(groups), 'serialized_key': group_key,
                           'first_primitive': primitive_index, 'primitive_count': 0,
                           'first_vertex': len(vertices), 'vertex_count': 0})
            previous_key = group_key
        require(groups, 'First primitive uses the loader sentinel group key -1')
        group = groups[-1]
        group['primitive_count'] += 1
        group['vertex_count'] += count
        first = len(vertices)
        for _ in range(count):
            offset = cursor.pos
            x, y, z, vertex_group, flora_type = cursor.read('3h2b')
            require(0 <= vertex_group < len(translations), 'Collision vertex group outside translation array')
            packed = [x, y, z]
            local = [v / (2 ** packing) for v in packed]
            position = [local[i] + translations[vertex_group][i] for i in range(3)]
            vertices.append({'payload_offset': offset, 'packed_position': packed, 'local_position': local,
                             'position': position, 'group': vertex_group, 'flora_type': flora_type,
                             'flora_type_raw_u8': flora_type & 255})
        # Begin(int) truncates the stored i32 to i16; collision consumers sign-extend it.
        runtime_tag = ((hit_tag + 32768) & 65535) - 32768
        primitive = {'index': primitive_index, 'payload_offset': record_offset, 'first': first,
                     'count': count, 'group_key': group_key, 'group_run_index': group['index'],
                     'hit_tag_raw_i32': hit_tag, 'hit_tag_runtime_i16': runtime_tag,
                     'computed_bounds': bounds(vertices[first:first + count])}
        primitives.append(primitive)
        for j in range(count - 2):
            indices = [first + j + (j & 1), first + j + 1 - (j & 1), first + j + 2]
            plane = engine_plane(*(vertices[i]['position'] for i in indices))
            triangles.append({'primitive_index': primitive_index, 'indices': indices,
                              'diagnostic_indices': [indices[1], indices[0], indices[2]],
                              'hit_tag': runtime_tag,
                              'query_flora_type': vertices[first + j + 2]['flora_type'],
                              'query_flora_source_vertex': first + j + 2,
                              'plane': plane, 'degenerate': plane is None})
    cursor.finish()
    require(len(vertices) == vertex_count, 'Actual collision vertex count mismatch')
    require(len(groups) == group_count, 'Collision primitive-group transitions differ from header')
    for group in groups:
        start = group['first_vertex']
        group['computed_bounds'] = bounds(vertices[start:start + group['vertex_count']])
    return {'object_type': '0x4200', 'version': 2, 'input_format': fmt,
            'primitive_group_count': group_count, 'primitive_count': primitive_count,
            'vertex_count': vertex_count, 'position_packing_exponent': packing,
            'position_scale': 2 ** -packing, 'vertex_stride': 8,
            'payload_size': len(data), 'payload_sha256': hashlib.sha256(data).hexdigest(),
            'exact_payload_end': True, 'position_space': 'world',
            'position_formula': 'packed_position * 2^-packing + zone_pretranslations[group]',
            'vertices': vertices, 'primitives': primitives, 'primitive_groups': groups,
            'triangles': triangles, 'computed_bounds': bounds(vertices),
            'runtime_data_layout': {'source': 'VICollBuffer::CalcDataSize 0x008a5438',
                                    'group_record_stride': 32, 'primitive_record_stride': 28,
                                    'vertex_record_stride': 8,
                                    'group_records_offset': 0,
                                    'primitive_records_offset': group_count * 32,
                                    'vertex_records_offset': group_count * 32 + primitive_count * 28,
                                    'data_buffer_size': group_count * 32 + primitive_count * 28 + vertex_count * 8,
                                    'note': 'Derived runtime array layout; not a serialized ESF layout or live memory dump.'}}


def read_fixture():
    records = []
    with open_asset(ASSET) as (reader, roots, source):
        require(reader.size == 17054919 and source['iso_byte_offset'] == 2373898240,
                'Unexpected original world extent')
        require(source['esf']['objects'] == 17769, 'Unexpected world object inventory')
        nodes = {n.offset: n for root in roots for n in root.walk()}

        def get(offset, kind, version, size):
            n = nodes[offset]
            require(n.kind == kind and n.version == version and n.payload_size == size,
                    f'Unexpected fixture object layout at {offset:#x}')
            data = n.payload(reader, maximum=4096)
            digest = hashlib.sha256(data).hexdigest()
            require(digest == HASHES[offset], f'Original fixture payload hash mismatch at {offset:#x}')
            records.append({'object_offset': offset, 'object_type': hex(kind), 'version': version,
                            'payload_offset': n.payload_offset, 'payload_size': len(data), 'sha256': digest})
            return n, data

        translation_node, data = get(0x7f1d88, 0x3250, 0, 76)
        c = Cursor(data)
        require(c.read('i') == 6, 'Expected six translations')
        translations = [c.read('3f') for _ in range(6)]
        c.finish()
        collision_node, collision_data = get(COLLISION_OFFSET, 0x4200, 2, 64)
        parent = collision_node.parent
        require(parent.offset == 0x1d8656 and parent.kind == 0x2310 and parent.version == 1,
                'Collision is not the expected version-1 sub-sprite sibling')
        header_node, data = get(0x1d8662, 0x2311, 0, 32)
        require(header_node.parent is parent, 'Collision/header owner mismatch')
        sprite_id, palette_id, *sprite_box = struct.unpack('<2I6f', data)
        room_node, data = get(0x7f4974, 0x3240, 2, 44)
        room_sprite, room_palette, flags, *tail = struct.unpack('<3I6f2i', data)
        require(sprite_id == room_sprite == 0x1d95480e and palette_id == room_palette == 0x0ab25ba3,
                'Room/sprite/palette identity mismatch')
        zone_base = translation_node.parent
        require(zone_base.offset == 0x7e4c20 and room_node.parent.parent is zone_base
                and room_node.parent.children[199] is room_node,
                'Room/translation zone-base relation mismatch')
        require(parent.parent.kind == 0x3100 and parent.parent.parent is zone_base.parent,
                'Collision owner belongs to a different zone')
        require(tail[-2:] == [0, 0], 'Unexpected room portals')
        render_node, render_data = get(0x1d868e, 0x1200, 2, 116)
        require(render_node.parent is parent, 'Collision/render primitive sibling mismatch')
        c = Cursor(render_data)
        render_id = c.read('I')
        require(c.read('7i') == (4, 1, 1, 4, 5, 10, 7), 'Unexpected render primitive layout')
        render_count, render_material = c.read('2i')
        require(render_count == 4 and render_material == 3, 'Unexpected render strip')
        render_vertices = []
        for _ in range(4):
            position = list(c.read('3h'))
            uv = c.read('2h')
            normal = c.read('3b')
            color = c.read('4B')
            group = c.read('h')
            render_vertices.append({'packed_position': position, 'group': group,
                                    'normal': [x / 127 for x in normal]})
        c.finish()
        collision = decode_collision(collision_data, translations)
        require(collision['vertex_count'] == 4 and len(collision['triangles']) == 2,
                'Unexpected collision fixture complexity')
        require(all(a['packed_position'] == b['packed_position'] and a['group'] == b['group']
                    for a, b in zip(collision['vertices'], render_vertices)),
                'Collision coordinates/groups differ from the paired render stream')
        require(all(not t['degenerate'] and t['plane']['normal'] == [0.0, 1.0, 0.0]
                    for t in collision['triangles']), 'Unexpected collision plane geometry')
        require(sorted(tuple(sorted(t['indices'])) for t in collision['triangles'])
                == [(0, 1, 2), (1, 2, 3)], 'Collision triangle vertex sets differ from render strip')
        require(all(v['normal'] == [0.0, 1.0, 0.0] for v in render_vertices),
                'Render normals disagree with collision planes')
        for name, box in [('sprite', sprite_box), ('room', tail[:6])]:
            require(all(box[i] <= v['position'][i] <= box[i + 3]
                        for v in collision['vertices'] for i in range(3)),
                    f'Collision vertices outside {name} bounds')
        require(reader.bytes_read <= READ_CAP, 'Collision fixture exceeded read budget')
        report = {
            'schema': 'eqoa-world-collision-1', 'source': source, 'source_payloads': records,
            'read_budget': {'bytes_read': reader.bytes_read, 'maximum_bytes': READ_CAP,
                            'archive_extracted': False},
            'fixture': {'zone_index': 0, 'room_index': 199, 'room_object_offset': room_node.offset,
                        'subsprite_offset': parent.offset, 'subsprite_version': parent.version,
                        'subsprite_id': sprite_id, 'render_material_palette_id': palette_id,
                        'collision_object_offset': collision_node.offset, 'render_object_offset': render_node.offset},
            'pretranslations': translations, 'collision': collision,
            'render_comparison': {'matched_vertex_count': 4, 'packed_coordinates_match': True,
                                  'translation_groups_match': True, 'triangle_vertex_sets_match': True,
                                  'triangle_order_note': 'Collision source order differs from earlier diagnostic render-export order; VIPlane uses reversed cross order.',
                                  'render_strip_palette_index': render_material,
                                  'collision_hit_tag': collision['primitives'][0]['hit_tag_runtime_i16'],
                                  'material_mapping_proven': False,
                                  'normals_agree_under_engine_plane_convention': True},
            'room_bounds': {'min': tail[:3], 'max': tail[3:6]},
            'sprite_bounds': {'min': sprite_box[:3], 'max': sprite_box[3:]},
            'source_functions': {
                'ParseSimpleSubSpriteObj': '0x00859880', 'ParseCollBuffer': '0x008506d8',
                'VICollBuffer_Init': '0x008a4bb0', 'SetPacking': '0x008a4d00',
                'BeginPrimGroup': '0x008a4d50', 'EndPrimGroup': '0x008a4d80', 'Begin': '0x008a4d98',
                'VertexPacked': '0x008a4e88', 'VertexGroup': '0x008a4f70', 'FloraType': '0x008a4f80',
                'End': '0x008a4f90', 'CalcBVolumes': '0x008a5038', 'CalcDataSize': '0x008a5438',
                'SetPreTranslations': '0x008a5948', 'CollideBufferPackVGF_sphere': '0x008a6588',
                'CollideBufferPackVGF_ray': '0x008a70e8', 'CollideRayTriangle': '0x008a7f98',
                'QueryBufferPackVGF': '0x008a9c00', 'VIQueryTriList_Intersect': '0x00879f50',
                'VIPlane_constructor': '0x008144c0', 'VIZone_Collide_sphere': '0x008b0390',
                'VIZone_Collide_ray': '0x008b0908'},
            'limits': ['One format-3, version-2 collision leaf; no general collision/physics engine.',
                       'No walking, contact response, swept collision, raycast, portal culling, or runtime equivalence implemented.',
                       'Hit tag is not proved to reference the render material palette; it is preserved separately.',
                       'FloraType is a signed source byte; its complete gameplay meaning is not inferred.',
                       'Bounds and planes are statically recomputed; these are not captured runtime objects.',
                       'Other original collision formats and full precision/error behavior are outside this decoder.',
                       'Synthetic analysis source addresses belong to SUPPORT at base0x00800000.',
                       'The earlier WORLD_FIXTURE_PLAN table listed sub-sprite version0; actual version is1. Existing fixture files are preserved.'],
        }
    return report, collision_data


def self_test(data, translations):
    tests = [('format', 0, struct.pack('<i', 99), 'Only collision input format'),
             ('group count', 4, struct.pack('<i', 2), 'Invalid collision group'),
             ('declared vertices', 12, struct.pack('<i', 5), 'Collision layout'),
             ('strip count', 20, struct.pack('<i', 2), 'Invalid collision strip'),
             ('first group sentinel', 24, struct.pack('<i', -1), 'loader sentinel'),
             ('vertex group high', 38, struct.pack('<b', 6), 'outside translation array'),
             ('vertex group negative', 38, struct.pack('<b', -1), 'outside translation array')]
    for name, offset, replacement, expected in tests:
        changed = bytearray(data)
        changed[offset:offset + len(replacement)] = replacement
        try:
            decode_collision(changed, translations)
        except ValueError as error:
            require(expected in str(error), f'Unexpected failure for {name}: {error}')
        else:
            raise ValueError(f'Malformed {name} accepted')
    try:
        decode_collision(data[:-1], translations)
    except ValueError as error:
        require('Collision layout' in str(error), 'Unexpected truncation failure')
    else:
        raise ValueError('Truncated collision body accepted')
    return {'passed': True, 'rejected_mutations': 8, 'original_modified': False}


def write_obj(collision, path, diagnostic):
    lines = ['# EQOA LAVASTM room199 collision; decoded world coordinates.',
             '# ' + ('Standard cross-product diagnostic face order.' if diagnostic
                      else 'Original CollideBufferPackVGF call order; engine plane uses reversed cross product.')]
    lines += ['v ' + ' '.join(map(str, v['position'])) for v in collision['vertices']]
    for t in collision['triangles']:
        key = 'diagnostic_indices' if diagnostic else 'indices'
        lines.append('f ' + ' '.join(str(i + 1) for i in t[key]))
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'world_collision_examples')
    parser.add_argument('--report', type=Path, default=Path(__file__).parent / 'world_collision_report.json')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    report, raw = read_fixture()
    if args.self_test:
        print(json.dumps(self_test(raw, report['pretranslations'])))
        return
    report['validation'] = self_test(raw, report['pretranslations'])
    args.output.mkdir(parents=True, exist_ok=True)
    data_path = args.output / 'decoded_collision.json'
    data_path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    files = [data_path]
    for name, diagnostic in [('collision_source_order.obj', False), ('collision_diagnostic.obj', True)]:
        path = args.output / name
        write_obj(report['collision'], path, diagnostic)
        files.append(path)
    summary = {key: report[key] for key in ('schema', 'source', 'fixture', 'read_budget', 'render_comparison',
                                          'validation', 'limits')}
    summary.update({'payload_sha256': report['collision']['payload_sha256'], 'vertices': 4, 'triangles': 2,
                    'world_bounds': report['collision']['computed_bounds'],
                    'outputs': [{'path': str(p.resolve()), 'bytes': p.stat().st_size,
                                 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]})
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(args.report), 'bytes_read': report['read_budget']['bytes_read'],
                      'collision_payload_bytes': len(raw), 'matched_vertices': 4, 'triangles': 2,
                      'validation': report['validation']}))


if __name__ == '__main__':
    main()
