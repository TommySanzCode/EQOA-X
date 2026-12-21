"""Extract only the three CHAR sprite meshes matching animation_examples.

Reuses asset_archive and mesh_decoder without changing them. Does not extract
textures, alter the ISO, evaluate animation, or execute original client code.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct

from asset_archive import Cursor, open_asset
from mesh_decoder import decode_mesh, decode_material, export_obj, require

HERE = Path(__file__).resolve().parent
SPRITES = (0x686D, 0x3F22C, 0x6AEB9)
MAX_OUTPUT_BYTES = 4 * 1024 * 1024


def header(node, reader, header_kind):
    h = next((c for c in node.children if c.kind == header_kind), None)
    require(h is not None, f"missing header {header_kind:#x}")
    c = Cursor(h.payload(reader))
    ident = c.read('I')
    palette = c.read('I') if header_kind == 0x2321 else None
    bounds = c.read('6f')
    require(all(math.isfinite(v) for v in bounds), 'nonfinite bounding box')
    require(all(bounds[i] <= bounds[i+3] for i in range(3)), 'inverted bounding box')
    # CSprite header has further versioned fields outside this geometry subtask.
    if header_kind == 0x2321:
        require(h.version == 0, 'unsupported skin subsprite header version')
        c.finish()
    return {'object_offset': h.offset, 'version': h.version, 'dictionary_id': ident,
            'material_palette_id': palette, 'bounds_min': bounds[:3], 'bounds_max': bounds[3:],
            'remaining_header_bytes_not_decoded': len(c.data) - c.pos}


def read_skin_list(node, reader):
    require(node.kind == 0x2900 and node.version == 0, 'unsupported skin list')
    c = Cursor(node.payload(reader))
    count = c.read('i')
    require(0 <= count <= 256 and len(c.data) == 4 + 8*count, 'skin list count mismatch')
    entries = [{'subsprite_dictionary_id': c.read('I'), 'slot_index': c.read('i')}
               for _ in range(count)]
    c.finish()
    require(all(0 <= e['slot_index'] < 256 for e in entries), 'invalid skin slot')
    return {'object_offset': node.offset, 'entries': entries, 'exact_payload_end': True}


def bounds(points):
    return {'min': [min(p[i] for p in points) for i in range(3)],
            'max': [max(p[i] for p in points) for i in range(3)]}


def analyze_skin(mesh, hierarchy, subheader):
    count = hierarchy['node_count']
    influences, weights, bone_usage = Counter(), Counter(), Counter()
    sentinel_count = zero_weight_valid_bones = 0
    for vertex in mesh['vertices']:
        require(len(vertex.get('bones', [])) == 4 and len(vertex.get('weights_raw', [])) == 4,
                'expected four packed skin influences')
        raw = vertex['weights_raw']
        require(all(0 <= w <= 127 for w in raw), 'negative/out-of-range skin weight')
        require(sum(raw) == 127, 'skin weights do not sum to 127')
        active = 0
        for bone, weight in zip(vertex['bones'], raw):
            if bone == 255:
                sentinel_count += 1
                require(weight == 0, 'sentinel bone has a nonzero influence')
            else:
                require(0 <= bone < count, 'bone index outside hierarchy')
                if weight:
                    active += 1
                    bone_usage[bone] += 1
                else:
                    zero_weight_valid_bones += 1
            weights[weight] += 1
        influences[active] += 1
    tolerance = 1 / (2 ** mesh['packing'][0])
    outside = [i for i, v in enumerate(mesh['vertices'])
               if any(v['position'][a] < subheader['bounds_min'][a] - tolerance or
                      v['position'][a] > subheader['bounds_max'][a] + tolerance for a in range(3))]
    require(not outside, 'mesh positions exceed declared sub-sprite bounds plus one quantization step')
    return {'bone_index_interpretation': 'direct hierarchy index; 255 is an unused-influence sentinel',
            'hierarchy_node_count': count, 'used_bone_indices': sorted(bone_usage),
            'active_influence_count_histogram': dict(sorted(influences.items())),
            'raw_weight_histogram': dict(sorted(weights.items())),
            'every_vertex_raw_weight_sum': 127,
            'sentinel_255_influence_slots': sentinel_count,
            'sentinel_nonzero_weights': 0, 'zero_weight_valid_bone_slots': zero_weight_valid_bones,
            'all_non_sentinel_bones_in_hierarchy': True,
            'vertices_outside_subsprite_bounds_with_tolerance': len(outside),
            'bounding_tolerance_one_position_quantization_step': tolerance,
            'hierarchy_bind_position_bounds': bounds([n['bind_position_xyz'] for n in hierarchy['nodes']]),
            'matrix_formula_from_original_cpu_code': 'blend[i] = inverse_bind_global[i] * current_global[i]',
            'vertex_skinning_equation_inference': 'p_skinned = sum(weight[k] * (p_bind * blend[bone[k]]))',
            'vertex_equation_status': 'inferred standard blend use; vector-unit microcode not independently executed or audited'}


def material_metadata(sprite, reader):
    palettes, surfaces = [], []
    for palette in (c for c in sprite.children if c.kind == 0x1110):
        h = next((c for c in palette.children if c.kind == 0x1111), None)
        require(h is not None, 'palette header absent')
        raw = h.payload(reader)
        require(len(raw) == 4, 'unsupported palette ID header')
        ident = struct.unpack('<I', raw)[0]
        array = next((c for c in palette.children if c.kind == 0x1101), None)
        require(array is not None, 'palette material array absent')
        materials = []
        for index, node in enumerate(array.children):
            require(node.kind == 0x1100, 'non-material in material array')
            decoded = decode_material(node, reader)
            decoded['palette_index'] = index
            materials.append(decoded)
        palettes.append({'object_offset': palette.offset, 'dictionary_id': ident,
                         'materials': materials})
        for node in palette.walk():
            if node.kind == 0x1000:
                require(node.payload_size >= 20, 'truncated surface header')
                ident, width, height, fmt, mips = struct.unpack('<I4i', reader.read(node.payload_offset, 20))
                require(0 < width <= 4096 and 0 < height <= 4096 and 0 < mips <= 13,
                        'invalid texture metadata dimensions')
                surfaces.append({'object_offset': node.offset, 'dictionary_id': ident,
                                 'width': width, 'height': height, 'format': fmt, 'mip_count': mips,
                                 'pixel_payload_exported': False, 'surface_payload_fully_decoded': False})
    return palettes, surfaces


def main():
    outdir = HERE / 'character_mesh_examples'
    outdir.mkdir(exist_ok=True)
    reports, output_bytes = [], 0
    module_hashes = {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest()
                     for n in ('asset_archive.py', 'mesh_decoder.py', 'character_mesh_decoder.py')}
    with open_asset('/DATA/CHAR.ESF') as (reader, roots, source):
        nodes = {n.offset: n for root in roots for n in root.walk()}
        for offset in SPRITES:
            sprite = nodes[offset]
            require(sprite.kind == 0x2700, 'selected offset is not a CSprite')
            animation_path = HERE / 'animation_examples' / f'char_sprite_{offset:08x}.json'
            animation = json.loads(animation_path.read_text(encoding='utf-8'))
            require(animation['sprite']['object_offset'] == offset, 'animation owner mismatch')
            hierarchy = animation['hierarchy']
            sprite_header = header(sprite, reader, 0x2710)
            require(sprite_header['dictionary_id'] == animation['sprite']['dictionary_id'], 'sprite ID mismatch')
            palettes, surfaces = material_metadata(sprite, reader)
            palette_lookup = {p['dictionary_id']: p for p in palettes}
            surface_lookup = {s['dictionary_id']: s for s in surfaces}
            skin_list = read_skin_list(next(n for n in sprite.children if n.kind == 0x2900), reader)
            meshes = []
            for sub in (n for n in sprite.walk() if n.kind == 0x2320):
                sub_header = header(sub, reader, 0x2321)
                for node in sub.children:
                    if node.kind != 0x1210:
                        continue
                    mesh = decode_mesh(node, reader)
                    require(mesh['format'] == 5, 'selected mesh is not packed skin format 5')
                    mesh['skin_subsprite'] = sub_header
                    mesh['skin_analysis'] = analyze_skin(mesh, hierarchy, sub_header)
                    pal_id = sub_header['material_palette_id']
                    pal = palette_lookup.get(pal_id)
                    refs = []
                    for index in sorted({strip['material'] for strip in mesh['strips']}):
                        material = pal['materials'][index] if pal and index < len(pal['materials']) else None
                        refs.append({'mesh_material_index': index, 'palette_dictionary_id': pal_id,
                                     'material_resolved_in_selected_sprite': material is not None,
                                     'material_object_offset': material['object_offset'] if material else None,
                                     'texture_refs': [] if material is None else [
                                         {'surface_dictionary_id': layer['surface_id'],
                                          'surface_header_resolved_in_selected_sprite': layer['surface_id'] in surface_lookup,
                                          'texture_pixels_exported': False}
                                         for layer in material['layers']]})
                    mesh['material_references'] = refs
                    mesh['attribute_note'] = 'format 5 has no stored vertex color; any display default is not source data'
                    obj_name = f'char_{offset:08x}_mesh_{node.offset:08x}.obj'
                    export_obj(mesh, outdir / obj_name)
                    mesh['obj'] = obj_name
                    meshes.append(mesh)
            require(meshes, 'selected sprite has no decoded skin meshes')
            sub_ids = {m['skin_subsprite']['dictionary_id'] for m in meshes}
            for entry in skin_list['entries']:
                entry['resolved_to_exported_skin_mesh'] = entry['subsprite_dictionary_id'] in sub_ids
            result = {'schema_version': 1, 'archive': '/DATA/CHAR.ESF', 'sprite_offset': offset,
                      'sprite_header': sprite_header, 'animation_example': str(animation_path),
                      'animation_example_sha256': hashlib.sha256(animation_path.read_bytes()).hexdigest(),
                      'hierarchy_node_count': hierarchy['node_count'], 'skin_list': skin_list,
                      'meshes': meshes, 'material_palettes': palettes, 'surface_headers': surfaces,
                      'limits': ['Only three selected sprites decoded; no general archive claim.',
                                 'OBJ contains untransformed bind geometry; skin attributes are retained in JSON.',
                                 'Textures are referenced by original IDs; pixels and material rendering are not exported.',
                                 'Triangle orientation is inherited diagnostic convention; original GPU culling remains unvalidated.',
                                 'Animation and skinning are not evaluated by this extractor.']}
            json_name = f'char_sprite_{offset:08x}.json'
            text = json.dumps(result, separators=(',', ':'), allow_nan=False) + '\n'
            require(len(text.encode()) <= MAX_OUTPUT_BYTES, 'character JSON exceeds output cap')
            (outdir / json_name).write_text(text, encoding='utf-8')
            files = [outdir / json_name] + [outdir / m['obj'] for m in meshes]
            output_bytes += sum(p.stat().st_size for p in files)
            require(output_bytes <= MAX_OUTPUT_BYTES, 'total example output exceeds cap')
            reports.append({'sprite_offset': offset, 'sprite_offset_hex': hex(offset),
                            'dictionary_id': sprite_header['dictionary_id'], 'hierarchy_bones': hierarchy['node_count'],
                            'mesh_count': len(meshes), 'skin_list': skin_list,
                            'meshes': [{k: v for k, v in m.items() if k not in ('vertices', 'triangles', 'strips')}
                                       for m in meshes],
                            'surface_header_count': len(surfaces), 'texture_pixels_exported': False,
                            'files': [{'path': str(p), 'bytes': p.stat().st_size,
                                       'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]})
        source['logical_bytes_read'] = reader.bytes_read
    report = {'schema_version': 1, 'source': source, 'decoder_module_sha256': module_hashes,
              'output_bytes': output_bytes, 'selected_sprite_count': len(reports), 'sprites': reports,
              'validation_errors': [], 'original_client_executed': False,
              'skinning_status': 'indices, normalized weights, bind bounds and CPU blend matrix order recovered; VU execution not validated'}
    (HERE / 'character_mesh_report.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({'sprites': len(reports), 'vertices': sum(m['vertex_count'] for r in reports for m in r['meshes']),
                      'output_bytes': output_bytes, 'errors': 0}))


if __name__ == '__main__':
    main()
