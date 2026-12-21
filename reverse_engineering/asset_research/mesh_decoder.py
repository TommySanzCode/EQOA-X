"""Decode bounded mesh/material/indexed-surface fixtures from original parser evidence.

SUPPORT synthetic addresses: ParsePrimBuffer 0x84e3b8, ParseSkinPrimBuffer
0x84f298, ParseSurfaceObj 0x851178, ParseMaterial 0x851810. Original REL
offsets are those addresses minus 0x800000. No PS2 code is executed.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import zlib
from asset_archive import Cursor, open_asset


def require(value, message):
    if not value:
        raise ValueError(message)


def png(path, width, height, rgba):
    require(len(rgba) == width * height * 4, 'RGBA size mismatch')
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\0' + rgba[y * width * 4:(y + 1) * width * 4] for y in range(height))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', width, height, 8, 6, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


def decode_mesh(node, reader):
    require(node.kind in (0x1200, 0x1210) and node.version >= 1, 'Unsupported primitive object/version')
    c = Cursor(node.payload(reader))
    resource_id = c.read('I') if node.version > 1 else 0
    fmt, material_runs, primitive_count, vertex_count, pos_bits, uv_bits, normal_bits = c.read('7i')
    supported = (0, 2, 4) if node.kind == 0x1200 else (5,)
    require(fmt in supported, f'Primitive input format {fmt} is outside this decoder scope')
    require(0 < primitive_count <= 100000 and 0 < vertex_count <= 1000000, 'Invalid primitive counts')
    require(0 < material_runs <= primitive_count and 0 <= pos_bits <= 30 and 0 <= uv_bits <= 30,
            'Invalid material-run count or packing exponent')
    stride = {0: 36, 2: 17, 4: 19, 5: 21}[fmt]
    require(c.pos + primitive_count * 8 + vertex_count * stride == len(c.data), 'Primitive layout/declared counts mismatch')
    vertices, strips, triangles = [], [], []
    normal_agree = normal_disagree = degenerate = 0
    for strip_index in range(primitive_count):
        count, material = c.read('2i')
        require(3 <= count <= vertex_count - len(vertices), 'Invalid strip vertex count')
        require(material >= 0, 'Negative material index; upper bound requires the referenced palette')
        first = len(vertices)
        for _ in range(count):
            if fmt == 0:
                fields = c.read('8f')
                position, uv, normal = fields[:3], fields[3:5], fields[5:]
                color = c.read('4B')
            else:
                packed = c.read('5h')
                position = tuple(x / (2 ** pos_bits) for x in packed[:3])
                uv = tuple(x / (2 ** uv_bits) for x in packed[3:])
                normal = tuple(x / 127 for x in c.read('3b'))
                color = None if fmt == 5 else c.read('4B')
            require(all(math.isfinite(x) for x in (*position, *uv, *normal)), 'Nonfinite vertex component')
            vertex = {'position': position, 'uv': uv, 'normal': normal, 'color': color}
            if fmt == 4:
                vertex['group'] = c.read('h')
            if fmt == 5:
                vertex['bones'] = c.read('4B')
                vertex['weights_raw'] = c.read('4b')
                vertex['weights'] = tuple(x / 127 for x in vertex['weights_raw'])
            vertices.append(vertex)
        strips.append({'first': first, 'count': count, 'material': material})
        # Triangle-strip interpretation is supported by GetNumTriangles's n-2
        # rule and checked against supplied normals below; culling is off in viewer.
        for j in range(count - 2):
            # Export orientation chosen so normals agree in a right-handed
            # diagnostic viewer; this is not a claim about PS2 culling state.
            face = (first + j + 1 - (j & 1), first + j + (j & 1), first + j + 2)
            p, q, r = (vertices[i]['position'] for i in face)
            u, v = [q[i] - p[i] for i in range(3)], [r[i] - p[i] for i in range(3)]
            cross = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
            if sum(x*x for x in cross) < 1e-16:
                degenerate += 1
                continue
            dot = sum(cross[k] * sum(vertices[i]['normal'][k] for i in face) for k in range(3))
            normal_agree += dot > 1e-7
            normal_disagree += dot < -1e-7
            triangles.append({'indices': face, 'material': material})
    c.finish()
    require(len(vertices) == vertex_count, 'Actual vertex count mismatch')
    actual_material_runs = sum(i == 0 or strips[i - 1]['material'] != s['material']
                               for i, s in enumerate(strips))
    require(actual_material_runs == material_runs, 'Declared material-run count differs from strip transitions')
    return {'object_offset': node.offset, 'object_type': hex(node.kind), 'version': node.version,
            'resource_id': resource_id, 'format': fmt, 'packing': [pos_bits, uv_bits, normal_bits],
            'material_run_count': material_runs, 'primitive_count': primitive_count, 'vertex_count': vertex_count,
            'actual_material_runs': actual_material_runs,
            'vertex_stride': stride, 'payload_sha256': hashlib.sha256(c.data).hexdigest(),
            'bounds_min': [min(v['position'][i] for v in vertices) for i in range(3)],
            'bounds_max': [max(v['position'][i] for v in vertices) for i in range(3)],
            'triangle_normal_agreement': normal_agree, 'triangle_normal_disagreement': normal_disagree,
            'degenerate_triangles_skipped': degenerate, 'vertices': vertices, 'strips': strips,
            'triangles': triangles, 'exact_payload_end': True}


def decode_material(node, reader):
    c = Cursor(node.payload(reader))
    count = c.read('i')
    require(0 < count <= 16, 'Unsupported material layer count')
    flags = c.read('I') if node.version > 1 else 0
    emissive = c.read('4B') if node.version > 2 else (0, 0, 0, 255)
    layers = []
    for _ in range(count):
        layer_flags, texture, wrap, blend = c.read('IIii')
        color = c.read('4B')
        matrix = c.read('9f')
        stored_lod = c.read('f')
        uv_rate = c.read('2f')
        require(all(math.isfinite(x) for x in (*matrix, stored_lod, *uv_rate)), 'Nonfinite material value')
        layers.append({'flags': layer_flags, 'surface_id': texture, 'wrap_mode': wrap, 'blend_mode': blend,
                       'color': color, 'uv_matrix': matrix, 'stored_lod': stored_lod,
                       'effective_lod': 0.8 if node.version == 0 else stored_lod, 'uv_rate': uv_rate})
    c.finish()
    return {'object_offset': node.offset, 'version': node.version, 'flags': flags,
            'emissive': emissive, 'layers': layers, 'exact_payload_end': True}


def decode_surface(node, reader, output):
    c = Cursor(node.payload(reader))
    resource_id, width, height, fmt, mip_count = c.read('I4i')
    require(0 < width <= 4096 and 0 < height <= 4096 and 0 < mip_count <= 13, 'Invalid surface dimensions')
    require(fmt == 1, 'This first surface decoder handles indexed8 only')
    palette_count = c.read('i')
    require(0 < palette_count <= 256, 'Invalid indexed8 palette length')
    palette_bytes = c.bytes(palette_count * 4)
    palette = [palette_bytes[i:i + 4] for i in range(0, len(palette_bytes), 4)]
    levels = []
    w, h = width, height
    for level in range(mip_count):
        stride = c.read('i')
        require(w <= stride <= 16384, 'Invalid source row stride')
        indices = b''.join(c.bytes(stride)[:w] for _ in range(h))
        require(max(indices) < palette_count, 'Pixel palette index outside palette')
        rgba = b''.join(palette[i] for i in indices)
        name = f'texture_{resource_id:08x}_mip{level}.png'
        png(output / name, w, h, rgba)
        levels.append({'level': level, 'width': w, 'height': h, 'source_stride': stride,
                       'png': name, 'indices_sha256': hashlib.sha256(indices).hexdigest()})
        w, h = max(1, w // 2), max(1, h // 2)
    c.finish()
    return {'object_offset': node.offset, 'resource_id': resource_id, 'width': width, 'height': height,
            'format': fmt, 'palette_count': palette_count, 'palette_rgba': [list(p) for p in palette],
            'mipmaps': levels, 'exact_payload_end': True,
            'color_note': 'Source four-byte color order retained as RGBA, consistent with Convert32 packed conversion; GPU-specific alpha treatment not reproduced.'}


def owner(node):
    while node.parent is not None and node.kind not in (0x2200, 0x2700):
        node = node.parent
    return node


def export_obj(mesh, path):
    lines = ['# EQOA decoded diagnostic mesh; original coordinates, triangle-strip expansion.',
             '# No bone transforms or original renderer effects are applied.']
    for vertex in mesh['vertices']:
        lines.append('v ' + ' '.join(str(x) for x in vertex['position']))
    for vertex in mesh['vertices']:
        lines.append('vt ' + ' '.join(str(x) for x in vertex['uv']))
    for vertex in mesh['vertices']:
        lines.append('vn ' + ' '.join(str(x) for x in vertex['normal']))
    for face in mesh['triangles']:
        lines.append('f ' + ' '.join(f'{i+1}/{i+1}/{i+1}' for i in face['indices']))
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--asset', default='/DATA2/DEBUG.CSF')
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'mesh_examples')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with open_asset(args.asset) as (reader, roots, source):
        nodes = [n for root in roots for n in root.walk()]
        meshes, materials, surfaces = [], [], []
        for node in nodes:
            if node.kind in (0x1200, 0x1210):
                mesh = decode_mesh(node, reader)
                mesh['owner_offset'] = owner(node).offset
                mesh['obj'] = f'mesh_{node.offset:08x}.obj'
                export_obj(mesh, args.output / mesh['obj'])
                meshes.append(mesh)
            elif node.kind == 0x1100:
                material = decode_material(node, reader)
                material['owner_offset'] = owner(node).offset
                materials.append(material)
            elif node.kind == 0x1000:
                surfaces.append(decode_surface(node, reader, args.output))
        ids = {s['resource_id'] for s in surfaces}
        require(len(ids) == len(surfaces), 'Duplicate surface resource ID')
        # Palette membership and indexing follow serialized resource IDs and
        # the material-array child order, not a count inferred from a mesh.
        palettes = {}
        by_offset = {m['object_offset']: i for i, m in enumerate(materials)}
        for node in nodes:
            if node.kind != 0x1110:
                continue
            headers = [n for n in node.children if n.kind == 0x1111]
            arrays = [n for n in node.children if n.kind == 0x1101]
            require(len(headers) == len(arrays) == 1, 'Ambiguous material palette structure')
            c = Cursor(headers[0].payload(reader))
            palette_id = c.read('I')
            c.finish()
            require(palette_id not in palettes, 'Duplicate material palette resource ID')
            require(all(n.kind == 0x1100 for n in arrays[0].children), 'Unexpected palette member')
            palettes[palette_id] = [by_offset[n.offset] for n in arrays[0].children]
        for mesh in meshes:
            node = next(n for n in nodes if n.offset == mesh['object_offset'])
            sub = node.parent
            require(sub is not None and sub.kind in (0x2310, 0x2320), 'Unsupported primitive parent')
            headers = [n for n in sub.children if n.kind in (0x2311, 0x2321)]
            require(len(headers) == 1, 'Ambiguous subsprite header')
            c = Cursor(headers[0].payload(reader))
            mesh['subsprite_id'], mesh['material_palette_id'] = c.read('2I')
            mesh['declared_bounds_min'], mesh['declared_bounds_max'] = c.read('3f'), c.read('3f')
            c.finish()
            require(all(math.isfinite(x) for x in (*mesh['declared_bounds_min'], *mesh['declared_bounds_max'])),
                    'Nonfinite declared bounds')
            mesh['within_declared_bounds'] = all(mesh['declared_bounds_min'][i] <= mesh['bounds_min'][i]
                                                 <= mesh['bounds_max'][i] <= mesh['declared_bounds_max'][i]
                                                 for i in range(3))
            require(mesh['material_palette_id'] in palettes, 'Unresolved material palette resource ID')
            mesh['material_indices'] = palettes[mesh['material_palette_id']]
            require(all(s['material'] < len(mesh['material_indices']) for s in mesh['strips']),
                    'Strip material index outside referenced palette')
        for material in materials:
            require(all(layer['surface_id'] == 0 or layer['surface_id'] in ids for layer in material['layers']),
                    'Unresolved material surface')
        report = {'source': source, 'meshes': meshes, 'materials': materials, 'surfaces': surfaces,
                  'limits': ['Material IDs resolved within this archive; references to external dictionaries remain out of scope.',
                             'Format 5 carries no vertex color; its JSON color is null.',
                             'Geometry is in decoded source coordinates; skeleton/attachment transforms not applied.',
                             'Triangle strip interpretation checked with counts/normals, but original runtime culling not validated.',
                             'PNG shows raw source palette; PS2 material blending and texture alpha treatment are not emulated.']}
    (args.output / 'decoded_meshes.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'meshes': [{k: v for k, v in m.items() if k not in ('vertices', 'strips', 'triangles')} for m in meshes],
                      'surfaces': len(surfaces), 'materials': len(materials)}, indent=2))


if __name__ == '__main__':
    main()
