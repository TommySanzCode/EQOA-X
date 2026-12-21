"""Assemble a decoded world patch for the orthographic browser diagnostic.

This does not read the ISO, transform source coordinates, or implement streaming.
It preserves each source mesh range and remaps only browser array indices.
"""
import copy
import math


def assemble_scene(report, preview):
    archive = report['source']['iso_path']
    palettes = report.get('material_palettes')
    if palettes is None:
        ids = {m['material_palette_id'] for m in report['meshes']}
        if len(ids) != 1:
            raise ValueError('Unscoped material array with multiple world palettes')
        palettes = [{'dictionary_id': next(iter(ids)), 'materials': report['materials']}]
    by_palette = {p['dictionary_id']: p for p in palettes}
    if len(by_palette) != len(palettes):
        raise ValueError('Duplicate world palette definition')
    surfaces, surface_map = [], {}
    for source in report['surfaces']:
        pid = source.get('palette_id')
        if pid is None:
            if len(by_palette) != 1:
                raise ValueError('World surface lacks palette scope')
            pid = next(iter(by_palette))
        key = (pid, source['resource_id'])
        if key in surface_map:
            raise ValueError('Duplicate world surface in one palette')
        entry = copy.deepcopy(source)
        entry['archive'] = archive
        entry['cache_key'] = f"{archive}:{pid}:{source['resource_id']}"
        entry['preview'] = preview(source['mipmaps'][0]['png'])
        surfaces.append(entry)
        surface_map[key] = entry

    vertices, triangles, materials, material_map, ranges = [], [], [], {}, []
    omitted_layers = 0
    for mesh in report['meshes']:
        if mesh.get('position_space') != 'world':
            raise ValueError('Scene vertices must already be world coordinates')
        if mesh['vertex_count'] != len(mesh['vertices']):
            raise ValueError('World mesh vertex count differs from payload')
        pid = mesh['material_palette_id']
        palette = by_palette[pid]['materials']
        start, first_triangle = len(vertices), len(triangles)
        for vertex in mesh['vertices']:
            if (len(vertex['position']) != 3 or len(vertex['normal']) != 3
                    or len(vertex['uv']) != 2
                    or not all(math.isfinite(x) for name in ('position', 'normal', 'uv')
                               for x in vertex[name])):
                raise ValueError('Invalid world vertex')
        vertices.extend(mesh['vertices'])
        for triangle in mesh['triangles']:
            mi = triangle['material']
            if not isinstance(mi, int) or not 0 <= mi < len(palette):
                raise ValueError('World triangle material outside referenced palette')
            key = (pid, mi)
            if key not in material_map:
                original = palette[mi]
                if not original['layers']:
                    raise ValueError('World fixture requires a first texture layer')
                layer = copy.deepcopy(original['layers'][0])
                if layer['wrap_mode'] != 0 or layer['uv_rate'] != [0.0, 0.0]:
                    raise ValueError('World fixture exceeds static repeat texture scope')
                if len(layer['uv_matrix']) != 9 or not all(map(math.isfinite, layer['uv_matrix'])):
                    raise ValueError('Invalid world texture matrix')
                surface = surface_map[(pid, layer['surface_id'])]
                layer.update({'texture_key': surface['cache_key'],
                              'source_palette_id': pid, 'source_material_index': mi})
                material_map[key] = len(materials)
                materials.append(layer)
                omitted_layers += len(original['layers']) - 1
            if (len(triangle['indices']) != 3 or any(not isinstance(i, int) or
                    not 0 <= i < len(mesh['vertices']) for i in triangle['indices'])):
                raise ValueError('World triangle index outside source mesh')
            triangles.append({'indices': [start + i for i in triangle['indices']],
                              'material': material_map[key]})
        ranges.append({'source_object_offset': mesh['object_offset'],
                       'material_palette_id': pid, 'first_vertex': start,
                       'vertex_count': len(mesh['vertices']),
                       'first_triangle': first_triangle,
                       'triangle_count': len(mesh['triangles'])})
    if not vertices or not triangles:
        raise ValueError('Empty world patch')
    points = [v['position'] for v in vertices]
    room_ids = ', '.join(str(r['index']) for r in report.get('rooms', []))
    merged = {'archive': archive, 'label': report.get('label', f'LAVASTM · room {room_ids}'),
              'vertices': vertices, 'triangles': triangles, 'vertex_count': len(vertices),
              'primitive_count': sum(m['primitive_count'] for m in report['meshes']),
              'object_offset': report['meshes'][0]['object_offset'],
              'object_type': 'merged diagnostic', 'format': 'static world',
              'position_space': 'world', 'source_mesh_ranges': ranges,
              'room_count': len(report.get('rooms', [])),
              'base_materials': materials, 'omitted_secondary_layers': omitted_layers,
              'surface_ids': sorted({s['resource_id'] for s in surfaces}),
              'surface_cache_keys': [s['cache_key'] for s in surfaces],
              'bounds_min': [min(p[i] for p in points) for i in range(3)],
              'bounds_max': [max(p[i] for p in points) for i in range(3)]}
    return merged, surfaces
