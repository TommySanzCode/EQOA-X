"""Independent room206 collision reconstruction; imports no asset decoder."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import math
import struct

HERE = Path(__file__).resolve().parent
COLLISION = HERE / 'world_scene_collision_examples/decoded_collision.json'
RENDER = HERE / 'world_scene_examples/decoded_world_scene.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run():
    inventory = json.loads((HERE.parent / 'iso_inventory.json').read_text(encoding='utf-8-sig'))
    collision_bytes = COLLISION.read_bytes()
    document = json.loads(collision_bytes)
    exported = document['collision']
    render_bytes = RENDER.read_bytes()
    mesh = json.loads(render_bytes)['meshes'][0]
    with Path(inventory['source']).open('rb') as iso:
        iso.seek(2373898240 + 0x1f9e57)
        payload = iso.read(15676)
        iso.seek(2373898240 + 0x7f1d94)
        translation_bytes = iso.read(76)
    assert digest(payload) == 'a4932f2047740325b74fe92af0c01d3d9c0ec3f15715effc9c1d7cd99d62f434'
    translation_values = struct.unpack('<i18f', translation_bytes)
    assert translation_values[0] == 6
    translations = [list(translation_values[1+i*3:4+i*3]) for i in range(6)]
    assert translations == document['pretranslations']
    fmt, ngroups, nstrips, nverts, exponent = struct.unpack_from('<5i', payload)
    assert (fmt, ngroups, nstrips, nverts, exponent) == (3, 10, 246, 1588, 5)
    cursor, vertices, triangles, group_keys = 20, [], [], []
    max_plane_error = 0.
    for si in range(nstrips):
        record_offset = cursor
        count, key, raw_tag = struct.unpack_from('<3i', payload, cursor)
        cursor += 12
        first = len(vertices)
        if not group_keys or key != group_keys[-1]:
            group_keys.append(key)
        primitive = exported['primitives'][si]
        assert (primitive['payload_offset'], primitive['first'], primitive['count'],
                primitive['group_key'], primitive['group_run_index']) == (
                    record_offset, first, count, key, len(group_keys)-1)
        tag = ((raw_tag + 32768) % 65536) - 32768
        assert primitive['hit_tag_runtime_i16'] == tag
        for vi in range(count):
            x, y, z, group, flora = struct.unpack_from('<3hbb', payload, cursor)
            assert 0 <= group < len(translations)
            point = [value / (2 ** exponent) + translations[group][axis]
                     for axis, value in enumerate((x, y, z))]
            expected = exported['vertices'][len(vertices)]
            assert expected['payload_offset'] == cursor
            assert expected['packed_position'] == [x, y, z]
            assert expected['local_position'] == [v / 32 for v in (x, y, z)]
            assert expected['position'] == point
            assert (expected['group'], expected['flora_type']) == (group, flora)
            vertices.append(point)
            cursor += 8
            if vi < 2:
                continue
            indices = [first+vi-2, first+vi-1, first+vi]
            if vi % 2:
                indices[0], indices[1] = indices[1], indices[0]
            actual = exported['triangles'][len(triangles)]
            assert actual['indices'] == indices and actual['primitive_index'] == si
            assert actual['diagnostic_indices'] == [indices[1], indices[0], indices[2]]
            assert (actual['hit_tag'], actual['query_flora_type'], actual['query_flora_source_vertex']) == (
                tag, flora, first+vi)
            a, b, c = (vertices[i] for i in indices)
            p = [c[i] - a[i] for i in range(3)]
            q = [b[i] - a[i] for i in range(3)]
            cross = [p[1]*q[2]-p[2]*q[1], p[2]*q[0]-p[0]*q[2], p[0]*q[1]-p[1]*q[0]]
            magnitude = math.sqrt(sum(v*v for v in cross))
            assert magnitude > 0 and not actual['degenerate']
            normal = [v / magnitude for v in cross]
            offset = -sum(normal[i] * a[i] for i in range(3))
            error = max(abs(x-y) for x, y in zip(normal + [offset],
                                                  actual['plane']['normal'] + [actual['plane']['offset']]))
            max_plane_error = max(max_plane_error, error)
            triangles.append(indices)
    assert cursor == len(payload) and len(vertices) == nverts and len(group_keys) == ngroups
    assert len(triangles) == len(exported['triangles']) == 1096
    assert max_plane_error < 1e-10
    assert len(set(map(tuple, vertices))) == 725
    canonical = lambda points, indices: tuple(sorted(tuple(points[i]) for i in indices))
    reconstructed = Counter(canonical(vertices, tri) for tri in triangles)
    render_positions = [v['position'] for v in mesh['vertices']]
    rendered = Counter(canonical(render_positions, t['indices']) for t in mesh['triangles'])
    assert reconstructed == rendered
    assert all(count == 1 for count in reconstructed.values())
    assert set(map(tuple, vertices)) == set(map(tuple, render_positions))
    result = {'status': 'pass', 'scope': 'independent serialized collision/placement/triangle audit; no runtime collision',
              'iso_bytes_read': len(payload)+len(translation_bytes),
              'collision_payload_sha256': digest(payload),
              'pretranslation_payload_sha256': digest(translation_bytes),
              'collision_json_sha256': digest(collision_bytes), 'render_json_sha256': digest(render_bytes),
              'collision_vertices': len(vertices), 'collision_strips': nstrips,
              'primitive_group_runs': len(group_keys), 'exact_source_order_triangles': len(triangles),
              'distinct_world_positions': 725, 'all_geometric_triangles_match_render': True,
              'maximum_plane_component_error': max_plane_error,
              'source_imported_decoder_modules': [], 'original_code_executed': False}
    (HERE / 'world_scene_collision_independent_audit.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    run()
