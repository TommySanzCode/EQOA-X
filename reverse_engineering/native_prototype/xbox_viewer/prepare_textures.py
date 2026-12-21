"""Package four audited CHAR mip-0 images and ordered base-material draws.

PNG decoding is bounded to the exact RGBA8/filter-zero files our asset reader
produced. The only pixel conversion is a bijective 2D NV2A Morton swizzle.
"""
from pathlib import Path
from itertools import groupby
import hashlib
import json
import struct
import zlib

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[1]/'asset_research'
IDS = (0x4328B710, 0xF50617E7, 0xEB416A29, 0x40B0DDA7)
MESH_SHA = 'ef19b31305992f331caada62261e05329bb56915648f8e95c8b3276aeaa68239'


def h(data):
    return hashlib.sha256(data).hexdigest()


def read_png(data, width, height):
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    pos = 8
    chunks = []
    compressed = bytearray()
    while pos < len(data):
        count = struct.unpack_from('>I', data, pos)[0]
        kind = data[pos+4:pos+8]
        assert count <= len(data)-pos-12
        payload = data[pos+8:pos+8+count]
        crc = struct.unpack_from('>I', data, pos+8+count)[0]
        assert zlib.crc32(kind+payload) & 0xffffffff == crc
        chunks.append(kind)
        if kind == b'IHDR':
            assert payload == struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
        elif kind == b'IDAT':
            compressed.extend(payload)
        else:
            assert kind == b'IEND' and not payload
        pos += count+12
    assert chunks[0] == b'IHDR' and chunks[-1] == b'IEND'
    assert chunks.count(b'IHDR') == chunks.count(b'IEND') == 1 and b'IDAT' in chunks
    raw = zlib.decompress(compressed)
    assert len(raw) == height*(width*4+1)
    assert all(raw[y*(width*4+1)] == 0 for y in range(height))
    return b''.join(raw[y*(width*4+1)+1:(y+1)*(width*4+1)] for y in range(height))


def morton(x, y, bits):
    result = 0
    for bit in range(bits):
        result |= ((x >> bit) & 1) << (2*bit)
        result |= ((y >> bit) & 1) << (2*bit+1)
    return result


def swizzle(rgba, size):
    assert size in (64, 128) and len(rgba) == size*size*4
    bits = size.bit_length()-1
    order = [morton(x, y, bits) for y in range(size) for x in range(size)]
    assert sorted(order) == list(range(size*size))
    output = bytearray(len(rgba))
    for linear, tiled in enumerate(order):
        output[tiled*4:tiled*4+4] = rgba[linear*4:linear*4+4]
    assert b''.join(output[tiled*4:tiled*4+4] for tiled in order) == rgba
    return bytes(output)


def generate():
    # Fixture independent of texture contents: 4x4 coordinates -> Morton ranks.
    assert [morton(x,y,2) for y in range(4) for x in range(4)] == [0,1,4,5,2,3,6,7,8,9,12,13,10,11,14,15]
    mesh_path = ASSETS/'character_mesh_examples/char_sprite_0006aeb9.json'
    assert h(mesh_path.read_bytes()) == MESH_SHA
    doc = json.loads(mesh_path.read_text())
    mesh = next(m for m in doc['meshes'] if m['object_offset'] == 0x85a45)
    palette = next(p for p in doc['material_palettes'] if p['dictionary_id'] == 0x4b9c21a4)
    materials = palette['materials']
    assert len(materials) == 8 and len(mesh['vertices']) == 332 and len(mesh['triangles']) == 212
    report_path = ASSETS/'character_texture_report.json'
    source = json.loads(report_path.read_text())
    blobs = HERE/'generated_blobs'
    blobs.mkdir(exist_ok=True)
    lines = ['/* Generated from original CHAR base mip-0 RGBA; texel order only is swizzled. */',
             'typedef struct { uint32_t resource_id,width,height,format,bytes; const uint8_t *rgba; } EqoaTexture;',
             'typedef struct { uint32_t first_word,word_count,texture_index,material_index; } EqoaMaterialDraw;',
             '_Static_assert(sizeof(EqoaMaterialDraw)==16,"draw descriptor ABI");']
    textures = []
    for index, resource in enumerate(IDS):
        surface = next(s for s in source['surfaces'] if s['resource_id'] == resource and s['owner_sprite_offset'] == 0x6aeb9)
        mip = next(m for m in surface['mipmaps'] if m['level'] == 0)
        assert surface['format'] == 1 and surface['exact_payload_end']
        width,height = mip['width'],mip['height']
        assert width == height and width == surface['width'] and height == surface['height']
        path = ASSETS/'character_texture_examples'/mip['png']
        png = path.read_bytes()
        assert h(png) == mip['png_sha256'] and len(png) == mip['png_bytes']
        rgba = read_png(png,width,height)
        assert h(rgba) == mip['rgba_sha256']
        tiled = swizzle(rgba,width)
        blob_path = f'generated_blobs/texture_{resource:08x}.swizzled_rgba.bin'
        (HERE/blob_path).write_bytes(tiled)
        exponent = width.bit_length()-1
        fmt = (exponent << 24) | (exponent << 20) | (1 << 16) | (0x3a << 8) | 0x2a
        lines.append(f'static const uint8_t eqoa_texture_{index}[] = {{')
        for start in range(0,len(tiled),32):
            lines.append('    '+','.join(str(x) for x in tiled[start:start+32])+',')
        lines.append('};')
        textures.append({'index':index,'resource_id':resource,'resource_id_hex':f'0x{resource:08X}',
                         'width':width,'height':height,'bytes':len(tiled),'format_word':fmt,
                         'source_png':str(path),'png_sha256':h(png),'linear_rgba_sha256':h(rgba),
                         'swizzled_rgba_sha256':h(tiled),'blob_path':blob_path,
                         'surface_payload_sha256':surface['payload_sha256'],
                         'all_pixel_bytes_preserved':True,'all_pixel_offsets_unique':True,
                         'inverse_swizzle_matches_source':True})
    lines.append('static const EqoaTexture eqoa_textures[] = {')
    for t in textures:
        lines.append('    {0x%08xu,%u,%u,0x%08xu,%u,eqoa_texture_%u},' %
                     (t['resource_id'],t['width'],t['height'],t['format_word'],t['bytes'],t['index']))
    lines += ['};','#define EQOA_TEXTURE_COUNT 4']
    draws = []
    first_word = 0
    for material_index, triangles in groupby(mesh['triangles'], key=lambda t:t['material']):
        triangles = list(triangles)
        count = len(triangles)
        assert count % 2 == 0  # No padding or reordering in packed u16 stream.
        material = materials[material_index]
        assert material['palette_index'] == material_index and material['exact_payload_end']
        layer = material['layers'][0]
        assert layer['uv_matrix'] == [1,0,0,0,1,0,0,0,0] and layer['uv_rate'] == [0,0]
        assert layer['wrap_mode'] == layer['blend_mode'] == layer['flags'] == 0
        index = IDS.index(layer['surface_id'])
        words = count*3//2
        draws.append({'first_word':first_word,'word_count':words,'texture_index':index,
                      'material_index':material_index,'triangle_count':count,
                      'surface_id':layer['surface_id'],'omitted_overlay_layers':len(material['layers'])-1,
                      'omitted_source_color':layer['color']})
        first_word += words
    assert first_word == 318
    assert [d['triangle_count'] for d in draws] == [20,22,24,40,20,22,40,24]
    assert [d['texture_index'] for d in draws] == [0,1,2,3,0,1,3,2]
    fields = ('first_word','word_count','texture_index','material_index')
    draw_blob = b''.join(struct.pack('<4I',*(d[k] for k in fields)) for d in draws)
    (blobs/'material_draws.bin').write_bytes(draw_blob)
    lines.append('static const EqoaMaterialDraw eqoa_material_draws[] = {')
    lines += ['    {'+','.join(str(d[k]) for k in fields)+'},' for d in draws]
    lines += ['};','#define EQOA_MATERIAL_DRAW_COUNT 8']
    (HERE/'textures.h').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    report = {'scope':'Four original base textures on CHAR 0x6AEB9 only; no overlay/blend equivalence',
              'source_mesh_json':str(mesh_path),'source_mesh_json_sha256':MESH_SHA,
              'source_texture_report_sha256':h(report_path.read_bytes()),'textures':textures,'draws':draws,
              'draw_blob_path':'generated_blobs/material_draws.bin','draw_blob_sha256':h(draw_blob),
              'texture_payload_bytes':sum(t['bytes'] for t in textures),'draw_descriptor_bytes':len(draw_blob),
              'texture_header_sha256':h((HERE/'textures.h').read_bytes()),
              'storage':'2D square POT Morton swizzle, raw RGBA8 bytes; NV097 SZ_A8B8G8R8=0x3A',
              'address_word':0x00010101,'filter_word':0x01010000,'control0_word':0x40000000,
              'uv_policy':'Original continuous signed normalized UV; GPU repeat U/V; no V flip or per-vertex fract',
              'color_policy':'Unlit source RGB; neutral tint; preserve source alpha in storage but output alpha 1, alpha test/blend disabled',
              'filter_policy':'Nearest min/mag, mip 0 only; diagnostic choice',
              'checker_fallback':True,'runtime_tested':False}
    (HERE/'texture_provenance.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report


if __name__ == '__main__':
    result = generate()
    print(json.dumps({'textures':len(result['textures']),'draws':len(result['draws']),
                      'texture_bytes':result['texture_payload_bytes'],'checks':'passed'}))
