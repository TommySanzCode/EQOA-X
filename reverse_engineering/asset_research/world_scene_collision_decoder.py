"""Decode only LAVASTM room206 collision; sparse read cap, no game execution.

Reuse the previously source-checked format3/version2 decoder without modifying
it. Preserve its original vertex/strip/group order and compare to the already
exported room206 render fixture by exact positions, not by vertex index.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
from asset_archive import Cursor, tree
from probe_assets import BoundedReader
from world_collision_decoder import decode_collision, engine_plane, require
from world_scene_decoder import BudgetReader, positioned_mesh, room_header

HERE = Path(__file__).resolve().parent
ASSET = '/DATA2/LAVASTM.ESF'
READ_CAP = 2 * 1024 * 1024
OUTPUT_CAP = 4 * 1024 * 1024
COLLISION_OFFSET = 0x1f9e4b
COLLISION_HASH = 'a4932f2047740325b74fe92af0c01d3d9c0ec3f15715effc9c1d7cd99d62f434'
RENDER_JSON = HERE / 'world_scene_examples/decoded_world_scene.json'
RENDER_JSON_HASH = '10352ae2a8c3a69d1a8cf74295062e081a8d0d11066364d752898c41192f012c'
BASELINE_HASH = '32ab5dbd96e57839f96ce98f86d3e191bd4f28eb6affb6c1ae08dac0f055d185'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextmanager
def open_room_asset():
    """Apply the aggregate cap before even the sparse ESF tree is traversed."""
    inv = json.loads((HERE.parent / 'iso_inventory.json').read_text(encoding='utf-8-sig'))
    entry = next(e for e in inv['entries'] if e['path'] == ASSET and not e['directory'])
    iso = Path(inv['source'])
    require(iso.stat().st_size == inv['image_size'], 'Original ISO size changed')
    require(entry['offset'] == 2373898240 and entry['size'] == 17054919,
            'Unexpected world archive extent')
    require(entry['offset'] >= 0 and entry['size'] <= inv['image_size'] - entry['offset'],
            'Archive extent outside ISO')
    with iso.open('rb') as stream:
        reader = BudgetReader(BoundedReader(stream, entry['offset'], entry['size']), READ_CAP)
        require(reader.read(0, 4) == b'FJBO', 'Expected uncompressed ESF')
        roots, metadata = tree(reader)
        require(metadata['objects'] == 17769, 'World inventory changed')
        yield reader, roots, {'iso_path': ASSET, 'iso_byte_offset': entry['offset'],
                             'stored_size': entry['size'], 'inventory_sha256': inv['sha256'],
                             'esf': metadata}


def validate_geometry(collision, room, sprite_box):
    require(all(math.isfinite(x) for v in collision['vertices'] for key in
                ('local_position', 'position') for x in v[key]), 'Nonfinite decoded position')
    for name, box in [('room', room['bounds_min'] + room['bounds_max']), ('sprite', sprite_box)]:
        require(len(box) == 6 and all(math.isfinite(x) for x in box) and
                all(box[i] <= box[i+3] for i in range(3)), 'Invalid declared bounds')
        require(all(box[i] <= v['position'][i] <= box[i+3]
                    for v in collision['vertices'] for i in range(3)),
                f'Collision position outside {name} bounds')
    maximum_residual = 0.0
    for triangle in collision['triangles']:
        require(all(0 <= i < collision['vertex_count'] for i in triangle['indices']),
                'Triangle vertex outside collision stream')
        if triangle['degenerate']:
            continue
        plane = triangle['plane']
        require(all(math.isfinite(x) for x in plane['normal'] + [plane['offset']]),
                'Nonfinite collision plane')
        require(abs(sum(x*x for x in plane['normal']) - 1) < 1e-12, 'Plane not unit length')
        for i in triangle['indices']:
            residual = abs(sum(plane['normal'][k] * collision['vertices'][i]['position'][k]
                               for k in range(3)) + plane['offset'])
            maximum_residual = max(maximum_residual, residual)
    require(maximum_residual < 1e-8, 'Plane does not contain its source triangle')
    return {'finite_coordinates_planes': True, 'within_room_and_sprite_bounds': True,
            'maximum_plane_residual_world_units': maximum_residual,
            'plane_math': 'Python double precision; original float rounding is not emulated'}


def compare_render(collision, mesh):
    def position_key(vertices, indices):
        return tuple(sorted(tuple(vertices[i]['position']) for i in indices))
    render_triangles = defaultdict(list)
    render_vertices = defaultdict(list)
    for i, triangle in enumerate(mesh['triangles']):
        render_triangles[position_key(mesh['vertices'], triangle['indices'])].append(i)
    for i, vertex in enumerate(mesh['vertices']):
        render_vertices[(tuple(vertex['packed_position']), vertex['group'])].append(i)
    ck = Counter(position_key(collision['vertices'], t['indices']) for t in collision['triangles'])
    rk = Counter({k: len(v) for k, v in render_triangles.items()})
    matches = []
    normal_agreement = 0
    tag_material_counts = Counter()
    for i, triangle in enumerate(collision['triangles']):
        candidates = render_triangles.get(position_key(collision['vertices'], triangle['indices']), [])
        match = {'collision_triangle_index': i, 'render_triangle_candidates': candidates}
        if len(candidates) == 1:
            rt = mesh['triangles'][candidates[0]]
            # engine_plane is reversed from the ordinary renderer cross product.
            rp = engine_plane(*(mesh['vertices'][j]['position'] for j in rt['indices']))
            cp = triangle['plane']
            agreement = (cp is not None and rp is not None and
                         sum(a*b for a, b in zip(cp['normal'], rp['normal'])) < -1 + 1e-10)
            normal_agreement += agreement
            match.update({'render_material_index': rt['material'],
                          'engine_plane_agrees_with_render_diagnostic_cross': agreement})
            tag_material_counts[(triangle['hit_tag'], rt['material'])] += 1
        matches.append(match)
    cv = {tuple(v['position']) for v in collision['vertices']}
    rv = {tuple(v['position']) for v in mesh['vertices']}
    vertex_matches = [render_vertices.get((tuple(v['packed_position']), v['group']), [])
                      for v in collision['vertices']]
    return {'render_vertex_count': mesh['vertex_count'], 'collision_vertex_count': collision['vertex_count'],
            'render_strip_count': mesh['primitive_count'], 'collision_strip_count': collision['primitive_count'],
            'render_triangle_count': len(mesh['triangles']), 'collision_triangle_count': len(collision['triangles']),
            'render_unique_position_count': len(rv), 'collision_unique_position_count': len(cv),
            'exact_unique_position_sets_match': cv == rv,
            'exact_geometric_triangle_multisets_match': ck == rk,
            'matched_triangle_instances': sum((ck & rk).values()),
            'collision_only_triangle_instances': sum((ck-rk).values()),
            'render_only_triangle_instances': sum((rk-ck).values()),
            'render_duplicate_geometric_triangle_keys': sum(len(v) > 1 for v in render_triangles.values()),
            'engine_planes_agree_with_render_diagnostic_cross': normal_agreement,
            'all_collision_vertices_have_exact_packed_position_and_group_match': all(vertex_matches),
            'bounds_match': collision['computed_bounds'] == {'min': mesh['bounds_min'], 'max': mesh['bounds_max']},
            'hit_tag_render_material_cooccurrence': [
                {'hit_tag': k[0], 'render_material_index': k[1], 'triangles': v}
                for k, v in sorted(tag_material_counts.items())],
            'material_mapping_proven': False,
            'interpretation': 'Compare exact triangle coordinate multisets, including multiplicity. '
                              'Different source vertex indices, strip partitioning and group runs are retained. '
                              'Render material cooccurrence does not establish hit-tag semantics.',
            'collision_vertex_to_render_candidates': vertex_matches,
            'triangle_correspondence': matches}


def read_fixture():
    require(digest(RENDER_JSON) == RENDER_JSON_HASH, 'Existing render fixture changed')
    require(digest(HERE / 'world_collision_decoder.py') == BASELINE_HASH, 'Baseline collision decoder changed')
    render = json.loads(RENDER_JSON.read_text(encoding='utf-8'))
    require(render['schema'] == 'eqoa-world-scene-1' and len(render['rooms']) == len(render['meshes']) == 1,
            'Unexpected render fixture selection')
    known = {p['object_offset']: p for p in render['source_payloads']}
    payloads = []
    with open_room_asset() as (reader, roots, source):
        require(source == render['source'], 'Render fixture/archive identity mismatch')
        nodes = {n.offset: n for root in roots for n in root.walk()}
        def capture(offset, kind, version, size, expected_hash=None):
            require(offset in nodes, f'Missing fixture node {offset:#x}')
            n = nodes[offset]
            require(n.kind == kind and n.version == version and n.payload_size == size and not n.children,
                    f'Unexpected fixture layout at {offset:#x}')
            data = n.payload(reader, maximum=65536)
            expected_hash = expected_hash or known[offset]['sha256']
            actual = hashlib.sha256(data).hexdigest()
            require(actual == expected_hash, f'Fixture payload mismatch at {offset:#x}')
            payloads.append({'object_offset': offset, 'object_type': hex(kind), 'version': version,
                             'payload_offset': n.payload_offset, 'payload_size': size, 'end': n.end,
                             'sha256': actual})
            return n, data
        tn, td = capture(0x7f1d88, 0x3250, 0, 76)
        cursor = Cursor(td)
        require(cursor.read('i') == 6, 'Expected six zone translations')
        translations = [list(cursor.read('3f')) for _ in range(6)]
        cursor.finish()
        require(translations == render['pretranslations'], 'Render/collision translations differ')
        rn, rd = capture(0x7f4afc, 0x3240, 2, 44)
        room = room_header(rn, rd, 206)
        require(room == render['rooms'][0] and room['portal_count'] == room['portal_vertex_count'] == 0,
                'Room206 identity/portal mismatch')
        hn, hd = capture(0x1f1909, 0x2311, 0, 32)
        sid, pid, *sprite_box = struct.unpack('<2I6f', hd)
        require(sid == room['sprite_id'] == 0x1d958679 and pid == room['material_palette_id'] == 0x0ab25ba3,
                'Sprite/room/palette links differ')
        cn, raw = capture(COLLISION_OFFSET, 0x4200, 2, 15676, COLLISION_HASH)
        mn, md = capture(0x1f1935, 0x1200, 2, 34058)
        owner = cn.parent
        require(owner.offset == 0x1f18fd and owner.kind == 0x2310 and owner.version == 1 and
                hn.parent is owner and mn.parent is owner and owner.children == [hn, mn, cn] and
                cn.end == owner.end, 'Collision is not the exact room206 render sibling')
        base = tn.parent
        require(base.offset == 0x7e4c20 and rn.parent.parent is base and rn.parent.children[206] is rn and
                owner.parent.kind == 0x3100 and owner.parent.parent is base.parent,
                'Room/collision/pretranslation zone ownership mismatch')
        collision = decode_collision(raw, translations)
        require((collision['primitive_group_count'], collision['primitive_count'], collision['vertex_count'],
                 collision['position_packing_exponent']) == (10, 246, 1588, 5), 'Collision fixture counts changed')
        geom = validate_geometry(collision, room, sprite_box)
        fresh_mesh = positioned_mesh(mn, md, translations, sprite_box, room,
                                    len(render['material_palettes'][0]['materials']))
        # Normalize tuples only; no tolerances or geometry edits in this comparison.
        fresh_mesh = json.loads(json.dumps(fresh_mesh, allow_nan=False))
        for key in ('vertices', 'triangles', 'strips', 'bounds_min', 'bounds_max'):
            require(fresh_mesh[key] == render['meshes'][0][key], f'Render fixture {key} differs from original payload')
        comparison = compare_render(collision, fresh_mesh)
        require(comparison['exact_geometric_triangle_multisets_match'] and comparison['exact_unique_position_sets_match'],
                'Room206 geometric correspondence changed')
        require(len(collision['triangles']) == 1096 and not any(t['degenerate'] for t in collision['triangles']),
                'Unexpected triangle/degeneracy count')
        report = {'schema': 'eqoa-world-scene-collision-1', 'source': source, 'source_payloads': payloads,
                  'fixture': {'zone_index': 0, 'room_index': 206, 'room_object_offset': rn.offset,
                              'subsprite_offset': owner.offset, 'subsprite_version': owner.version,
                              'subsprite_id': sid, 'render_material_palette_id': pid,
                              'collision_object_offset': cn.offset, 'render_object_offset': mn.offset},
                  'pretranslations': translations, 'collision': collision, 'render_comparison': comparison,
                  'room_bounds': {'min': room['bounds_min'], 'max': room['bounds_max']},
                  'sprite_bounds': {'min': sprite_box[:3], 'max': sprite_box[3:]},
                  'geometry_validation': geom,
                  'metadata_histograms': {
                      'vertex_group': dict(sorted(Counter(v['group'] for v in collision['vertices']).items())),
                      'flora_type': dict(sorted(Counter(v['flora_type'] for v in collision['vertices']).items())),
                      'hit_tag_raw_i32': dict(sorted(Counter(p['hit_tag_raw_i32'] for p in collision['primitives']).items()))},
                  'read_budget': {'maximum_bytes': READ_CAP, 'bytes_read': reader.bytes_read,
                                  'cap_includes_tree_headers': True, 'archive_extracted': False,
                                  'source_read_errors': 0},
                  'source_functions': {'ParseSimpleSubSpriteObj': '0x00859880', 'ParseCollBuffer': '0x008506d8',
                                       'CalcDataSize': '0x008a5438', 'CalcBVolumes': '0x008a5038',
                                       'CollideBufferPackVGF_ray': '0x008a70e8', 'QueryBufferPackVGF': '0x008a9c00',
                                       'VIPlane_operator': '0x008144c0'},
                  'input_hashes': {'world_scene_examples/decoded_world_scene.json': RENDER_JSON_HASH,
                                   'world_collision_decoder.py': BASELINE_HASH,
                                   'world_scene_decoder.py': digest(HERE/'world_scene_decoder.py'),
                                   'asset_archive.py': digest(HERE/'asset_archive.py')},
                  'limits': ['One source room, collision input format3/version2 only.',
                             'No movement, raycast, sphere sweep, collision response, culling or runtime behavior implemented.',
                             'Planes/bounds are static arithmetic using Python double precision, not original float execution.',
                             'Hit tag and FloraType semantics remain unresolved; no inferred render-material mapping.',
                             'Exact triangle geometry matches this room render export; strip/group/index layouts differ.',
                             'No axis flip, welding, winding rewrite in source-order JSON, or topology repair.',
                             'Source function addresses are synthetic SUPPORT addresses with base0x00800000.']}
    return report, raw, room, sprite_box


def self_test(raw, translations, room, sprite_box):
    accepted = decode_collision(raw, translations)
    vertex_offset = accepted['vertices'][0]['payload_offset']
    mutations = [('unsupported format', 0, '<i', 99, 'Only collision input format'),
                 ('oversized vertex count', 12, '<i', 32768, 'Invalid collision group/primitive/vertex'),
                 ('count/payload mismatch', 12, '<i', 1589, 'Collision layout'),
                 ('group transitions mismatch', 4, '<i', 11, 'group transitions'),
                 ('negative packing', 16, '<i', -1, 'Invalid collision position'),
                 ('too-short strip', 20, '<i', 2, 'Invalid collision strip'),
                 ('oversized strip', 20, '<i', 1589, 'Invalid collision strip'),
                 ('initial sentinel group', 24, '<i', -1, 'loader sentinel'),
                 ('invalid vertex group high', vertex_offset+6, '<b', 6, 'outside translation array'),
                 ('invalid vertex group negative', vertex_offset+6, '<b', -1, 'outside translation array')]
    rejected = []
    def rejects(name, data, ts, expected):
        try:
            decode_collision(data, ts)
        except ValueError as error:
            require(expected in str(error), f'Unexpected {name} rejection: {error}')
            rejected.append(name)
        else:
            raise ValueError(f'Malformed {name} accepted')
    for name, offset, fmt, value, expected in mutations:
        changed = bytearray(raw)
        struct.pack_into(fmt, changed, offset, value)
        rejects(name, changed, translations, expected)
    rejects('truncated payload', raw[:-1], translations, 'Collision layout')
    rejects('trailing payload', raw+b'\0', translations, 'Collision layout')
    bad_translations = [list(t) for t in translations]
    bad_translations[0][0] = float('nan')
    rejects('nonfinite translation', raw, bad_translations, 'Invalid translation array')
    changed = [list(t) for t in translations]
    changed[0][0] += 10000
    try:
        validate_geometry(decode_collision(raw, changed), room, sprite_box)
    except ValueError as error:
        require('outside room bounds' in str(error), 'Unexpected placement rejection')
        rejected.append('incorrect world placement')
    else:
        raise ValueError('Incorrect world placement accepted')
    # These are valid byte patterns: preserve signedness and truncation, not reject them.
    changed = bytearray(raw)
    struct.pack_into('<i', changed, 28, 65535)
    struct.pack_into('<b', changed, vertex_offset+7, -128)
    check = decode_collision(changed, translations)
    require(check['primitives'][0]['hit_tag_raw_i32'] == 65535 and
            check['primitives'][0]['hit_tag_runtime_i16'] == -1 and
            check['vertices'][0]['flora_type'] == -128 and check['vertices'][0]['flora_type_raw_u8'] == 128,
            'Valid tag/FloraType signedness lost')
    # Exercise the actual aggregate guard without reading or modifying the ISO.
    class FakeReader:
        size = 8
        bytes_read = 7
        def read(self, *_):
            raise AssertionError('Budget guard delegated an over-budget read')
    try:
        BudgetReader(FakeReader(), 8).read(0, 2)
    except ValueError as error:
        require('read budget' in str(error), 'Unexpected budget rejection')
        rejected.append('aggregate sparse read cap')
    return {'status': 'pass', 'rejected_in_memory_mutations': rejected,
            'signed_metadata_fixture_passed': True, 'original_files_modified': False}


def export_obj(collision, path, diagnostic):
    lines = ['# EQOA LAVASTM room206 collision; original decoded world positions.',
             '# ' + ('Standard-cross diagnostic winding.' if diagnostic else
                      'Original collision argument order; engine plane uses reversed cross product.')]
    lines += ['v ' + ' '.join(map(str, v['position'])) for v in collision['vertices']]
    previous_group = None
    for triangle in collision['triangles']:
        primitive = collision['primitives'][triangle['primitive_index']]
        group = primitive['group_run_index']
        if group != previous_group:
            lines.append(f'g source_group_run_{group}')
            previous_group = group
        key = 'diagnostic_indices' if diagnostic else 'indices'
        lines.append('f ' + ' '.join(str(i+1) for i in triangle[key]))
    path.write_text('\n'.join(lines)+'\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true', help='Validate original records and in-memory mutations; write no output')
    args = parser.parse_args()
    report, raw, room, sprite_box = read_fixture()
    report['validation'] = self_test(raw, report['pretranslations'], room, sprite_box)
    report['decoder_sha256'] = digest(Path(__file__))
    if args.self_test:
        print(json.dumps({'validation': report['validation'], 'read_budget': report['read_budget'], 'files_written': 0}))
        return
    out = HERE/'world_scene_collision_examples'
    out.mkdir(exist_ok=True)
    files = []
    p = out/'decoded_collision.json'
    text = json.dumps(report, separators=(',', ':'), allow_nan=False)+'\n'
    require(len(text.encode('utf-8')) < OUTPUT_CAP, 'Decoded JSON exceeds output budget')
    p.write_text(text, encoding='utf-8')
    files.append(p)
    for name, diagnostic in [('collision_source_order.obj', False), ('collision_diagnostic.obj', True)]:
        p = out/name
        export_obj(report['collision'], p, diagnostic)
        files.append(p)
    summary = {k:v for k,v in report.items() if k not in ('collision', 'render_comparison')}
    summary['render_comparison'] = {k:v for k,v in report['render_comparison'].items()
                                    if k not in ('collision_vertex_to_render_candidates', 'triangle_correspondence')}
    c = report['collision']
    summary.update({'vertices': c['vertex_count'], 'strips': c['primitive_count'],
                    'primitive_groups': c['primitive_group_count'], 'triangles': len(c['triangles']),
                    'world_bounds': c['computed_bounds'], 'payload_sha256': c['payload_sha256'],
                    'outputs': [{'path': str(p.resolve()), 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in files]})
    summary['output_bytes'] = sum(p['bytes'] for p in summary['outputs'])
    require(summary['output_bytes'] < OUTPUT_CAP, 'Total output budget exceeded')
    (HERE/'world_scene_collision_report.json').write_text(json.dumps(summary, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(json.dumps({k:summary[k] for k in ('vertices', 'strips', 'primitive_groups', 'triangles', 'read_budget', 'output_bytes')}))


if __name__ == '__main__':
    main()
