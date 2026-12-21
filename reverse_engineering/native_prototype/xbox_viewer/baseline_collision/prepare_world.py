"""Generate an exact static room-206 GPU fixture from pinned decoded source."""
from pathlib import Path
from itertools import groupby
import hashlib
import json
import math
import struct
from prepare_textures import read_png, swizzle

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[1]/'asset_research/world_scene_examples'
SOURCE = ASSETS/'decoded_world_scene.json'
EXPECTED = '10352ae2a8c3a69d1a8cf74295062e081a8d0d11066364d752898c41192f012c'


def h(data): return hashlib.sha256(data).hexdigest()


def f32(value):
    value = struct.unpack('<f',struct.pack('<f',value))[0]
    text = format(value,'.9g')
    if '.' not in text and 'e' not in text.lower(): text += '.0'
    return text+'f'


def generate():
    raw = SOURCE.read_bytes(); assert h(raw) == EXPECTED
    doc = json.loads(raw)
    assert doc['schema'] == 'eqoa-world-scene-1' and doc['rooms'][0]['index'] == 206
    assert len(doc['meshes']) == 1
    mesh = doc['meshes'][0]
    assert mesh['position_space'] == 'world' and mesh['exact_payload_end']
    assert len(mesh['vertices']) == 1670 and len(mesh['triangles']) == 1096
    palette = next(p for p in doc['material_palettes'] if p['dictionary_id'] == mesh['material_palette_id'])
    flat = [i for t in mesh['triangles'] for i in t['indices']]
    assert len(flat) == 3288 and all(0 <= i < 1670 for i in flat)
    vertices = bytearray()
    lines = ['/* Generated exact room-206 world positions, normals and continuous UVs. */',
             '/* Presentation normalization is applied only to a transient GPU copy. */',
             'static const Vertex eqoa_world_vertices[] = {']
    for vertex in mesh['vertices']:
        values = vertex['position']+vertex['normal']+vertex['uv']
        assert len(values) == 8 and all(math.isfinite(v) for v in values)
        vertices += struct.pack('<8f',*values)
        lines.append('    {{'+','.join(f32(v) for v in values[:3])+'},{'+','.join(f32(v) for v in values[3:6])+'},{'+','.join(f32(v) for v in values[6:])+'}},')
    indices = struct.pack('<3288H',*flat)
    packed = struct.unpack('<1644I',indices)
    lines += ['};','static const uint32_t eqoa_world_indices[] = {']
    for start in range(0,len(packed),8): lines.append('    '+','.join(f'0x{v:08x}' for v in packed[start:start+8])+',')
    center = [(a+b)/2 for a,b in zip(mesh['bounds_min'],mesh['bounds_max'])]
    span = max(b-a for a,b in zip(mesh['bounds_min'],mesh['bounds_max']))
    assert span > 0
    lines += ['};','static const EqoaMesh eqoa_world_mesh = {"LAVASTM room 206",eqoa_world_vertices,eqoa_world_indices,1670,1644,1096,{'+','.join(f32(v) for v in center)+'},'+f32(span)+'};',
              '#define EQOA_SCENE_COUNT 3','#define EQOA_SCENE_MAX_VERTICES 1670']
    blobs = HERE/'generated_blobs'; blobs.mkdir(exist_ok=True)
    (blobs/'world.vertices.bin').write_bytes(vertices)
    (blobs/'world.indices.bin').write_bytes(indices)
    textures = []; draws = []; first_word = 0
    for material, group in groupby(mesh['triangles'],key=lambda t:t['material']):
        triangles = list(group); count = len(triangles)
        assert count % 2 == 0
        mat = palette['materials'][material]; layer = mat['layers'][0]
        assert mat['exact_payload_end'] and layer['uv_matrix'] == [1,0,0,0,1,0,0,0,0]
        assert layer['uv_rate'] == [0,0] and layer['wrap_mode'] == layer['blend_mode'] == layer['flags'] == 0
        surface = next(s for s in doc['surfaces'] if s['palette_id'] == palette['dictionary_id'] and s['resource_id'] == layer['surface_id'])
        mip = next(m for m in surface['mipmaps'] if m['level'] == 0)
        assert surface['exact_payload_end'] and surface['width'] == surface['height']
        png_path = ASSETS/mip['png']; png = png_path.read_bytes()
        assert h(png) == mip['png_sha256'] and len(png) == mip['png_bytes']
        size = surface['width']; rgba = read_png(png,size,size)
        assert h(rgba) == mip['rgba_sha256'] and all(a == 255 for a in rgba[3::4])
        tiled = swizzle(rgba,size); index = len(textures)
        exponent = size.bit_length()-1
        fmt = (exponent<<24)|(exponent<<20)|(1<<16)|(0x3a<<8)|0x2a
        blob_path = f'generated_blobs/world_texture_{surface["resource_id"]:08x}.swizzled_rgba.bin'
        (HERE/blob_path).write_bytes(tiled)
        lines.append(f'static const uint8_t eqoa_world_texture_{index}[] = {{')
        for start in range(0,len(tiled),32): lines.append('    '+','.join(str(v) for v in tiled[start:start+32])+',')
        lines.append('};')
        textures.append({'index':index,'palette_id':palette['dictionary_id'],'resource_id':surface['resource_id'],
                         'width':size,'height':size,'bytes':len(tiled),'format_word':fmt,
                         'source_png':str(png_path),'png_sha256':h(png),'linear_rgba_sha256':h(rgba),
                         'swizzled_rgba_sha256':h(tiled),'blob_path':blob_path,
                         'surface_payload_sha256':surface['payload_sha256']})
        draws.append({'first_word':first_word,'word_count':count*3//2,'texture_index':index,
                      'material_index':material,'triangle_count':count,'palette_id':palette['dictionary_id'],
                      'surface_id':surface['resource_id'],'omitted_overlay_layers':len(mat['layers'])-1})
        first_word += count*3//2
    assert [d['triangle_count'] for d in draws] == [54,262,48,64,668]
    assert len(textures) == 5 and sum(t['bytes'] for t in textures) == 278528 and first_word == 1644
    lines.append('static const EqoaTexture eqoa_world_textures[] = {')
    for t in textures:
        lines.append('    {0x%08xu,%u,%u,0x%08xu,%u,eqoa_world_texture_%u},' %
                     (t['resource_id'],t['width'],t['height'],t['format_word'],t['bytes'],t['index']))
    lines += ['};','#define EQOA_WORLD_TEXTURE_COUNT 5','static const EqoaMaterialDraw eqoa_world_draws[] = {']
    fields = ('first_word','word_count','texture_index','material_index')
    lines += ['    {'+','.join(str(d[k]) for k in fields)+'},' for d in draws]
    lines += ['};','#define EQOA_WORLD_DRAW_COUNT 5',
              f'#define EQOA_WORLD_PALETTE_ID 0x{palette["dictionary_id"]:08x}u']
    draw_blob = b''.join(struct.pack('<4I',*(d[k] for k in fields)) for d in draws)
    (blobs/'world.material_draws.bin').write_bytes(draw_blob)
    (HERE/'world.h').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    report = {'room':206,'source_json':str(SOURCE),'source_json_sha256':EXPECTED,
              'source_object_offset':mesh['object_offset'],'source_payload_sha256':mesh['payload_sha256'],
              'palette_id':palette['dictionary_id'],'vertices':1670,'triangles':1096,'index_words':1644,
              'vertex_blob_sha256':h(vertices),'index_blob_sha256':h(indices),'draw_blob_sha256':h(draw_blob),
              'generated_header_sha256':h((HERE/'world.h').read_bytes()),
              'display_center':center,'display_span':span,'display_scale':180/span,
              'textures':textures,'draws':draws,'texture_payload_bytes':278528,
              'vertex_layout':'8 little-endian float32: original world position XYZ, normal XYZ, UV',
              'index_layout':'Original triangle order; unsigned16 indices packed low half first',
              'omitted_effects':['source vertex color and lighting','second layer of material 5','authored filtering/LOD',
                                 'alpha testing/blending','portals/actors/streaming','collision and walking'],
              'policy':'Neutral unlit opaque base RGB; original signed continuous normalized UV; repeat nearest mip0; no V flip',
              'original_world_positions_retained':True,'runtime_tested':False}
    (HERE/'world_provenance.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report


if __name__ == '__main__':
    r = generate()
    print(json.dumps({'vertices':r['vertices'],'triangles':r['triangles'],'texture_bytes':r['texture_payload_bytes']}))
