"""Independent source-data and pixel audit of the native room diagnostic.

The pixel oracle intersects camera rays with original decoded world triangles;
it does not import the C++ rasterizer or the interchange exporter. NumPy and
Pillow are existing host dependencies. This never reads or runs PS2 code.
"""
from pathlib import Path
import hashlib
import json
import math
import struct

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / 'asset_research/world_scene_examples/decoded_world_scene.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_source():
    document = json.loads(SOURCE.read_text())
    palettes = {p['dictionary_id']: p['materials'] for p in document['material_palettes']}
    surfaces = {(s['palette_id'], s['resource_id']): s for s in document['surfaces']}
    vertices, triangles, keys, layers = [], [], [], {}
    for mesh in document['meshes']:
        assert mesh['position_space'] == 'world'
        base = len(vertices)
        vertices.extend(mesh['vertices'])
        for tri in mesh['triangles']:
            triangles.append([base + i for i in tri['indices']])
            key = (mesh['material_palette_id'], tri['material'])
            keys.append(key)
            layer = palettes[key[0]][key[1]]['layers'][0]
            assert layer['wrap_mode'] == 0 and layer['uv_rate'] == [0., 0.]
            layers[key] = layer
    textures = {}
    for key, layer in layers.items():
        s = surfaces[(key[0], layer['surface_id'])]
        png = SOURCE.parent / s['mipmaps'][0]['png']
        rgba = np.array(Image.open(png).convert('RGBA'))
        assert rgba.shape == (s['height'], s['width'], 4)
        assert np.all(rgba[:, :, 3] == 255)
        textures[key] = rgba
    return {'document': document, 'vertices': vertices, 'triangles': np.array(triangles),
            'keys': keys, 'layers': layers, 'textures': textures,
            'positions': np.array([v['position'] for v in vertices], dtype=np.float64),
            'uvs': np.array([v['uv'] for v in vertices], dtype=np.float64)}


def audit_interchange(source):
    ordered_keys = list(dict.fromkeys(source['keys']))
    material_index = {key: i for i, key in enumerate(ordered_keys)}
    texture_keys = list(dict.fromkeys((key[0], source['layers'][key]['surface_id'])
                                    for key in ordered_keys))
    texture_index = {key: i for i, key in enumerate(texture_keys)}
    surfaces = {(s['palette_id'], s['resource_id']): s
                for s in source['document']['surfaces']}
    body = bytearray()
    for vertex in source['vertices']:
        body += struct.pack('<8f4B', *vertex['position'], *vertex['normal'],
                            *vertex['uv'], *vertex['color'])
    for indices, key in zip(source['triangles'], source['keys']):
        body += struct.pack('<4I', *indices, material_index[key])
    for key in ordered_keys:
        layer = source['layers'][key]
        ti = texture_index[(key[0], layer['surface_id'])]
        body += struct.pack('<4I9f', key[0], key[1], ti, 0, *layer['uv_matrix'])
    image_bytes = 0
    for key in texture_keys:
        surface = surfaces[key]
        png = SOURCE.parent / surface['mipmaps'][0]['png']
        pixels = Image.open(png).convert('RGBA').tobytes()
        body += struct.pack('<5I', *key, surface['width'], surface['height'], len(pixels))
        body += pixels
        image_bytes += len(pixels)
    expected = struct.pack('<8s10I', b'EQWORLD1', 1, 206, len(source['vertices']),
                           len(source['triangles']), len(ordered_keys),
                           len(texture_keys), 36, 52, 20, len(body)) + body
    target = HERE / 'data/room206.eqw'
    actual = target.read_bytes()
    assert actual == expected, 'Interchange differs from independent complete source encoding'
    manifest = json.loads((HERE / 'data/manifest.json').read_text())
    assert manifest['source_json_sha256'] == sha(SOURCE)
    assert manifest['file_sha256'] == sha(target)
    return {'bytes': len(actual), 'sha256': sha(target), 'source_sha256': sha(SOURCE),
            'all_bytes_match_independent_source_encoding': True,
            'vertices': len(source['vertices']), 'triangles': len(source['triangles']),
            'materials': len(ordered_keys), 'textures': len(texture_keys),
            'source_rgba_bytes': image_bytes, 'source_vertex_colors_retained': True,
            'source_world_positions_retained': True}


def intersect_pixel_rays(source, camera, pixels):
    """Moller-Trumbore double-sided intersections, independent of screen edges.

    Camera directions have forward component one, so intersection parameter
    equals camera-space depth. Source UVs interpolate at the 3D hit point.
    """
    positions = (source['positions'] - camera['center']) * camera['scale']
    triangle_positions = positions[source['triangles']]
    a = triangle_positions[:, 0]
    e1 = triangle_positions[:, 1] - a
    e2 = triangle_positions[:, 2] - a
    eye = np.array(camera['eye'])
    forward, right, up = (np.array(camera[k]) for k in ('forward', 'right', 'up'))
    basis = np.array([right, up, forward])
    assert np.max(np.abs(basis @ basis.T - np.eye(3))) < 1e-9
    tvec = eye - a
    qvec = np.cross(tvec, e1)
    t_numerator = np.einsum('ij,ij->i', e2, qvec)
    tri_uvs = source['uvs'][source['triangles']]
    results = []
    for start in range(0, len(pixels), 128):
        xy = np.array(pixels[start:start + 128], dtype=float)
        dx = (xy[:, 0] + .5 - camera['width'] * .5) / camera['focal']
        dy = (camera['height'] * .5 - xy[:, 1] - .5) / camera['focal']
        directions = forward + dx[:, None] * right + dy[:, None] * up
        pvec = np.cross(directions[:, None, :], e2[None, :, :])
        determinant = np.einsum('tj,btj->bt', e1, pvec)
        inverse = np.divide(1., determinant, out=np.zeros_like(determinant),
                            where=np.abs(determinant) > 1e-14)
        u = np.einsum('tj,btj->bt', tvec, pvec) * inverse
        v = np.einsum('bj,tj->bt', directions, qvec) * inverse
        depth = t_numerator[None, :] * inverse
        valid = ((np.abs(determinant) > 1e-14) & (u >= -1e-11) &
                 (v >= -1e-11) & (u + v <= 1. + 1e-11) &
                 (depth >= camera['near']) & (depth <= camera['far']))
        distance = np.where(valid, depth, np.inf)
        nearest = np.argmin(distance, axis=1)
        for row, (x, y) in enumerate(xy.astype(int)):
            ti = int(nearest[row])
            z = float(distance[row, ti])
            if not math.isfinite(z):
                results.append({'x': int(x), 'y': int(y), 'kind': 'background'})
                continue
            barycentric = np.array([1. - u[row, ti] - v[row, ti], u[row, ti], v[row, ti]])
            # Edge ownership and coplanar tie rules are tested by the author.
            # This independent oracle only asserts unambiguous interior pixels.
            ties = int(np.count_nonzero(valid[row] & (np.abs(depth[row] - z) < 1e-9)))
            if np.min(barycentric) < 1e-6 or ties > 1:
                results.append({'x': int(x), 'y': int(y), 'kind': 'edge_or_tie'})
                continue
            uv = barycentric @ tri_uvs[ti]
            key = source['keys'][ti]
            matrix = source['layers'][key]['uv_matrix']
            uv = np.array([uv[0] * matrix[0] + uv[1] * matrix[3] + matrix[6],
                           uv[0] * matrix[1] + uv[1] * matrix[4] + matrix[7]])
            texture = source['textures'][key]
            height, width, _ = texture.shape
            texel = (uv - np.floor(uv)) * [width, height]
            if np.min(np.abs(texel - np.rint(texel))) < 1e-6:
                results.append({'x': int(x), 'y': int(y), 'kind': 'texel_boundary'})
                continue
            tx, ty = np.floor(texel).astype(int)
            results.append({'x': int(x), 'y': int(y), 'kind': 'interior',
                            'triangle': ti, 'material': key[1], 'depth': z,
                            'rgb': texture[ty, tx, :3].tolist(),
                            'intersections': int(np.count_nonzero(valid[row])),
                            'outside_unit_uv': bool(np.any((uv < 0.) | (uv >= 1.)))})
    return results


def oracle_self_test():
    texture = np.zeros((8, 8, 4), dtype=np.uint8)
    for y in range(8):
        for x in range(8):
            texture[y, x] = [x * 20, y * 20, 90, 255]
    camera = {'center': [0., 0., 0.], 'scale': 1., 'eye': [0., 0., 0.],
              'forward': [0., 0., 1.], 'right': [1., 0., 0.], 'up': [0., 1., 0.],
              'width': 1, 'height': 1, 'focal': 1., 'near': .1, 'far': 10.}
    key = (1, 1)
    sample = {'positions': np.array([[-1., -1., 2.], [1., -1., 4.], [0., 1., 3.]]),
              'triangles': np.array([[0, 1, 2]]),
              'uvs': np.array([[.03125, .03125], [1.03125, .03125], [.03125, 1.03125]]),
              'keys': [key], 'layers': {key: {'uv_matrix': [1., 0., 0., 0., 1., 0., 0., 0., 0.]}},
              'textures': {key: texture}}
    # Analytic center hit (0,0,3): world barycentrics (1/4,1/4,1/2),
    # UV=(0.28125,0.53125), texel=(2,4), independent of projected barycentrics.
    hit = intersect_pixel_rays(sample, camera, [(0, 0)])[0]
    assert hit['kind'] == 'interior' and abs(hit['depth'] - 3.) < 1e-12
    assert hit['rgb'] == [40, 80, 90]
    sample['triangles'] = np.array([[2, 1, 0]])
    assert intersect_pixel_rays(sample, camera, [(0, 0)])[0]['rgb'] == hit['rgb']
    assert intersect_pixel_rays(sample, camera, [(20, 20)])[0]['kind'] == 'background'
    sample['uvs'][:] = [-.25 + .03125, 2.25 + .03125]
    repeat = intersect_pixel_rays(sample, camera, [(0, 0)])[0]
    assert repeat['rgb'] == [120, 40, 90] and repeat['outside_unit_uv']
    clipped = dict(camera, near=3.1)
    assert intersect_pixel_rays(sample, clipped, [(0, 0)])[0]['kind'] == 'background'
    return ['analytic perspective center hit', 'reversed winding', 'background miss',
            'negative and multi-repeat UV', 'near depth exclusion']


def audit_capture(source, name):
    path = HERE / 'captures' / name
    stats_path = path.with_suffix('.json')
    stats = json.loads(stats_path.read_text())
    camera = stats['camera']
    assert not stats['native_window_created'] and not stats['original_runtime_compared']
    minimum = source['positions'].min(axis=0)
    maximum = source['positions'].max(axis=0)
    assert np.array_equal(camera['center'], (minimum + maximum) / 2)
    assert abs(camera['scale'] - 1 / max(maximum-minimum)) < 1e-15
    assert abs(camera['focal'] - camera['height'] / (2 * math.tan(math.radians(55) / 2))) < 1e-10
    yaw, pitch = math.radians(camera['yaw_degrees']), math.radians(camera['pitch_degrees'])
    eye = np.array([math.sin(yaw)*math.cos(pitch), math.sin(pitch), math.cos(yaw)*math.cos(pitch)]) * camera['distance']
    assert np.max(np.abs(eye-camera['eye'])) < 1e-12
    rgba = np.array(Image.open(path.with_suffix('.bmp')).convert('RGBA'))
    height, width = rgba.shape[:2]
    assert (width, height) == (camera['width'], camera['height'])
    assert np.all(rgba[:, :, 3] == 255)
    depth = np.fromfile(path.with_suffix('.depth.f32'), dtype='<f4').reshape(height, width)
    ids = np.fromfile(path.with_suffix('.triangle.u32'), dtype='<u4').reshape(height, width)
    assert int(np.count_nonzero(ids != 0xffffffff)) == stats['visible_pixels']
    assert np.all(np.isfinite(depth[ids != 0xffffffff]))
    assert np.all(np.isposinf(depth[ids == 0xffffffff]))
    points = {(x, y) for y in range(2, height, 5) for x in range(2, width, 5)}
    rng = np.random.default_rng(206)
    points.update(zip(rng.integers(0, width, 2048).tolist(), rng.integers(0, height, 2048).tolist()))
    references = intersect_pixel_rays(source, camera, sorted(points))
    counts, materials, failures = {}, {}, []
    max_depth_error = 0.
    repeat_pixels, occlusion_pixels = 0, 0
    for ref in references:
        x, y, kind = ref['x'], ref['y'], ref['kind']
        counts[kind] = counts.get(kind, 0) + 1
        if kind == 'background':
            if (ids[y, x] != 0xffffffff or not np.isposinf(depth[y, x]) or
                    rgba[y, x].tolist() != stats['background_rgba']):
                failures.append({'pixel': [x, y], 'expected': 'background',
                                 'actual_triangle': int(ids[y, x])})
        elif kind == 'interior':
            materials[ref['material']] = materials.get(ref['material'], 0) + 1
            error = abs(float(depth[y, x]) - ref['depth'])
            max_depth_error = max(max_depth_error, error)
            if (int(ids[y, x]) != ref['triangle'] or error > 1e-6 or
                    rgba[y, x, :3].tolist() != ref['rgb']):
                failures.append({'pixel': [x, y], 'expected_triangle': ref['triangle'],
                                 'actual_triangle': int(ids[y, x]), 'depth_error': error,
                                 'expected_rgb': ref['rgb'], 'actual_rgb': rgba[y, x, :3].tolist()})
            repeat_pixels += ref['outside_unit_uv']
            occlusion_pixels += ref['intersections'] > 1
    assert counts.get('interior', 0) > 500 and counts.get('background', 0) > 500
    assert repeat_pixels > 100 and occlusion_pixels > 100
    return {'capture': name, 'status': 'pass' if not failures else 'fail',
            'pixels_sampled': len(points), 'classification': counts,
            'checked_interiors_by_original_material': materials,
            'signed_or_multi_repeat_pixels_checked': repeat_pixels,
            'multiple_intersection_pixels_checked_for_nearest_depth': occlusion_pixels,
            'maximum_float32_depth_error': max_depth_error,
            'mismatch_count': len(failures), 'first_mismatches': failures[:12],
            'files': {path.with_suffix(ext).name: sha(path.with_suffix(ext))
                      for ext in ('.bmp', '.json', '.depth.f32', '.triangle.u32')}}


def main():
    source = read_source()
    oracle_checks = oracle_self_test()
    interchange = audit_interchange(source)
    captures = [audit_capture(source, name) for name in ('angle_035', 'angle_145')]
    result = {'status': 'pass' if all(c['status'] == 'pass' for c in captures) else 'fail',
              'interchange': interchange, 'oracle_analytical_checks': oracle_checks,
              'pixel_oracle': 'independent 3D camera ray / source triangle intersections; no rasterizer import',
              'captures': captures,
              'files': {name: sha(HERE/name) for name in
                        ('world.hpp', 'world_viewer.cpp', 'bin/world_viewer.exe', 'audit_world_viewer.py')},
              'limits': ['selected unambiguous interior and background pixels, not exhaustive image equality',
                         'edge/coplanar/texel-boundary pixels excluded from ray oracle',
                         'host double-precision diagnostic, not PS2 or Xbox rendering equivalence',
                         'original alpha, vertex lighting/colors, secondary material layer omitted by renderer']}
    (HERE/'audit_world_viewer.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))
    assert result['status'] == 'pass'


if __name__ == '__main__':
    main()
