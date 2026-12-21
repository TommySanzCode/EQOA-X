"""Check room bytes, texture texels and actual descriptor pointers in the XBE."""
from pathlib import Path
from itertools import groupby
import hashlib
import json
import math
import struct
from verify_textures import locate
from prepare_textures import read_png, morton

HERE = Path(__file__).resolve().parent


def h(data): return hashlib.sha256(data).hexdigest()


def audit(xbe,sections):
    report = json.loads((HERE/'world_provenance.json').read_text())
    source_path = Path(report['source_json']); raw = source_path.read_bytes()
    assert h(raw) == report['source_json_sha256']
    doc = json.loads(raw); mesh = doc['meshes'][0]
    palette = next(p for p in doc['material_palettes'] if p['dictionary_id'] == mesh['material_palette_id'])
    original_vertices = b''.join(struct.pack('<8f',*(v['position']+v['normal']+v['uv'])) for v in mesh['vertices'])
    original_indices = b''.join(struct.pack('<3H',*t['indices']) for t in mesh['triangles'])
    arrays = []
    for label,blob in [('vertices',original_vertices),('indices',original_indices)]:
        assert blob == (HERE/f'generated_blobs/world.{label}.bin').read_bytes()
        arrays.append(locate(xbe,sections,blob,'world '+label))
    assert len(original_vertices) == 1670*32 and len(original_indices) == 1096*6
    textures = []
    for t in report['textures']:
        png = Path(t['source_png']).read_bytes(); assert h(png) == t['png_sha256']
        linear = read_png(png,t['width'],t['height'])
        assert h(linear) == t['linear_rgba_sha256']
        tiled = (HERE/t['blob_path']).read_bytes()
        assert len(tiled) == t['bytes'] and h(tiled) == t['swizzled_rgba_sha256']
        embedded = locate(xbe,sections,tiled,f'world texture {t["resource_id"]:08x}')
        for y in range(t['height']):
            for x in range(t['width']):
                src = (y*t['width']+x)*4
                dst = embedded['file_offset']+morton(x,y,t['width'].bit_length()-1)*4
                assert xbe[dst:dst+4] == linear[src:src+4]
        textures.append({**t,'embedded_array':embedded})
    descriptors = b''.join(struct.pack('<6I',t['resource_id'],t['width'],t['height'],t['format_word'],t['bytes'],
                                       t['embedded_array']['virtual_address']) for t in textures)
    descriptor_check = locate(xbe,sections,descriptors,'world texture descriptors with actual pointers')
    first = 0; draws = []
    for material,group in groupby(mesh['triangles'],key=lambda t:t['material']):
        group = list(group); assert len(group)%2 == 0
        layer = palette['materials'][material]['layers'][0]
        ti = next(t['index'] for t in textures if t['resource_id'] == layer['surface_id'])
        count = len(group)*3//2
        assert original_indices[first*4:(first+count)*4] == b''.join(struct.pack('<3H',*t['indices']) for t in group)
        draws.append((first,count,ti,material)); first += count
    assert first == 1644
    draw_blob = b''.join(struct.pack('<4I',*d) for d in draws)
    assert draw_blob == (HERE/'generated_blobs/world.material_draws.bin').read_bytes()
    draw_check = locate(xbe,sections,draw_blob,'world material draws')
    name = locate(xbe,sections,b'LAVASTM room 206\0','world name')
    center = [(a+b)/2 for a,b in zip(mesh['bounds_min'],mesh['bounds_max'])]
    span = max(b-a for a,b in zip(mesh['bounds_min'],mesh['bounds_max']))
    descriptor = struct.pack('<6I4f',name['virtual_address'],arrays[0]['virtual_address'],arrays[1]['virtual_address'],
                             1670,1644,1096,*center,span)
    mesh_check = locate(xbe,sections,descriptor,'world mesh descriptor with actual pointers')
    framed = [[(p-c)*180/span for p,c in zip(v['position'],center)] for v in mesh['vertices']]
    assert all(math.isfinite(x) and -90 <= x <= 90 for v in framed for x in v)
    preserved = ('meshes.h','skin_math.h','skin_data.h','textures.h','base.ps.cg','base.inl','vs.inl',
                 'prepare_skin.py','host_skin.c','Makefile','animation_data/char_animation.eqs')
    for path in preserved:
        assert (HERE/path).read_bytes() == (HERE/'baseline_textured'/path).read_bytes(),path
    return {'status':'pass','room':206,'source_json_sha256':h(raw),'source_palette_id':palette['dictionary_id'],
            'vertices':1670,'triangles':1096,'arrays':arrays,'mesh_descriptor':mesh_check,
            'textures':textures,'texture_descriptors':descriptor_check,'material_draw_descriptors':draw_check,
            'texture_pixel_bytes':sum(t['bytes'] for t in textures),'material_triangle_counts':[d[1]*2//3 for d in draws],
            'display_center':center,'display_span':span,'framed_coordinates_finite_and_within_90':True,
            'preserved_baseline_files':{path:h((HERE/path).read_bytes()) for path in preserved},
            'all_1096_triangle_materials_match':True,'source_world_positions_retained':True,
            'xbox_runtime_tested':False}
