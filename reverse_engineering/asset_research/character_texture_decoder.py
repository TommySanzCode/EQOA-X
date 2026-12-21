"""Export bounded indexed8 textures for the three selected CHAR sprite fixtures.

Uses the original-parser-based mesh_decoder.decode_surface. Verifies generated
PNG structure/CRC/scanlines with stdlib code and retains explicit material links.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import zlib

from asset_archive import open_asset
from mesh_decoder import decode_surface, require

HERE = Path(__file__).resolve().parent
SPRITES = (0x686D, 0x3F22C, 0x6AEB9)
MAX_TOTAL_DECODED_RGBA = 2 * 1024 * 1024
MAX_OUTPUT_BYTES = 3 * 1024 * 1024


def verify_png(path, width, height):
    """Validate this writer's RGBA8/filter-zero PNGs, independently of its encoder."""
    data = path.read_bytes()
    require(data[:8] == b'\x89PNG\r\n\x1a\n', 'invalid PNG signature')
    pos, kinds, compressed = 8, [], bytearray()
    while pos < len(data):
        require(pos + 12 <= len(data), 'truncated PNG chunk')
        count = struct.unpack_from('>I', data, pos)[0]
        require(count <= len(data) - pos - 12, 'PNG chunk outside file')
        kind, payload = data[pos+4:pos+8], data[pos+8:pos+8+count]
        crc = struct.unpack_from('>I', data, pos+8+count)[0]
        require(zlib.crc32(kind + payload) == crc, 'PNG CRC mismatch')
        kinds.append(kind.decode('ascii'))
        if kind == b'IHDR':
            require(payload == struct.pack('>II5B', width, height, 8, 6, 0, 0, 0), 'unexpected PNG IHDR')
        elif kind == b'IDAT':
            compressed.extend(payload)
        elif kind == b'IEND':
            require(count == 0 and pos + 12 == len(data), 'invalid PNG end/trailing bytes')
        else:
            raise ValueError('unexpected PNG chunk in diagnostic export')
        pos += 12 + count
    require(kinds == ['IHDR', 'IDAT', 'IEND'], 'unexpected PNG chunk ordering')
    expected = (1 + 4*width)*height
    require(expected <= MAX_TOTAL_DECODED_RGBA, 'PNG decoded-size cap')
    inflater = zlib.decompressobj()
    decoded = inflater.decompress(compressed, expected + 1)
    require(len(decoded) == expected and inflater.eof and not inflater.unused_data and
            not inflater.unconsumed_tail, 'PNG zlib stream boundary mismatch')
    stride = 1 + width*4
    require(all(decoded[y*stride] == 0 for y in range(height)), 'unexpected PNG row filter')
    pixels = b''.join(decoded[y*stride+1:(y+1)*stride] for y in range(height))
    return {'png_bytes': len(data), 'png_sha256': hashlib.sha256(data).hexdigest(),
            'rgba_sha256': hashlib.sha256(pixels).hexdigest(), 'crc_and_scanline_checks_passed': True,
            'pixel_alpha_histogram': dict(sorted(Counter(pixels[3::4]).items())),
            'unique_rgba_colors': len({pixels[p:p+4] for p in range(0, len(pixels), 4)})}


def main():
    output = HERE / 'character_texture_examples'
    output.mkdir(exist_ok=True)
    hashes = {n: hashlib.sha256((HERE/n).read_bytes()).hexdigest()
              for n in ('character_texture_decoder.py', 'mesh_decoder.py', 'asset_archive.py')}
    decoded_surfaces, bindings, sprite_reports = [], [], []
    input_bytes = pixels_total = output_bytes = 0
    with open_asset('/DATA/CHAR.ESF') as (reader, roots, source):
        nodes = {n.offset: n for root in roots for n in root.walk()}
        selected = []
        for offset in SPRITES:
            require(nodes[offset].kind == 0x2700, 'selected offset is not CSprite')
            surfaces = [n for n in nodes[offset].walk() if n.kind == 0x1000]
            for node in surfaces:
                require(node.version == 0 and node.payload_size >= 24, 'unsupported surface object version/header')
                ident, width, height, fmt, mips = struct.unpack('<I4i', reader.read(node.payload_offset, 20))
                require(fmt == 1, 'additional texture format requires original-parser review')
                require(0 < width <= 512 and 0 < height <= 512 and 0 < mips <= 10, 'fixture surface size cap')
                w, h = width, height
                for _ in range(mips):
                    pixels_total += w*h
                    w, h = max(1, w//2), max(1, h//2)
                selected.append((offset, node, ident))
            sprite_reports.append({'sprite_offset': offset, 'surface_offsets': [n.offset for n in surfaces]})
        require(pixels_total*4 <= MAX_TOTAL_DECODED_RGBA, 'total decoded pixel cap')
        seen = set()
        for offset, node, ident in selected:
            require(ident not in seen, 'duplicate selected surface ID requires dictionary-resolution review')
            seen.add(ident)
            surface = decode_surface(node, reader, output)
            require(surface['resource_id'] == ident, 'surface identity mismatch')
            surface.update({'owner_sprite_offset': offset, 'dictionary_id_hex': f'0x{ident:08X}',
                            'payload_offset': node.payload_offset, 'payload_bytes': node.payload_size,
                            'payload_sha256': hashlib.sha256(node.payload(reader)).hexdigest()})
            input_bytes += node.payload_size
            for mip in surface['mipmaps']:
                path = output / mip['png']
                mip.update(verify_png(path, mip['width'], mip['height']))
                mip['png_path'] = str(path)
                output_bytes += mip['png_bytes']
                require(output_bytes <= MAX_OUTPUT_BYTES, 'PNG output size cap')
            decoded_surfaces.append(surface)
        by_id = {s['resource_id']: s for s in decoded_surfaces}
        for offset in SPRITES:
            mesh_path = HERE / 'character_mesh_examples' / f'char_sprite_{offset:08x}.json'
            fixture = json.loads(mesh_path.read_text(encoding='utf-8'))
            require(fixture['sprite_offset'] == offset, 'mesh fixture owner mismatch')
            for palette in fixture['material_palettes']:
                for material in palette['materials']:
                    for index, layer in enumerate(material['layers']):
                        sid = layer['surface_id']
                        surface = by_id.get(sid)
                        bindings.append({'sprite_offset': offset, 'palette_dictionary_id': palette['dictionary_id'],
                                         'palette_material_index': material['palette_index'],
                                         'material_object_offset': material['object_offset'], 'layer_index': index,
                                         'surface_dictionary_id': sid, 'resolved_to_exported_texture': surface is not None,
                                         'base_mip_png': surface['mipmaps'][0]['png_path'] if surface else None})
        require(all(b['resolved_to_exported_texture'] for b in bindings), 'unresolved selected material texture')
        source['logical_bytes_read'] = reader.bytes_read
    report = {'schema_version': 1, 'source': source, 'decoder_module_sha256': hashes,
              'selected_sprite_count': len(SPRITES), 'surface_count': len(decoded_surfaces),
              'mip_png_count': sum(len(s['mipmaps']) for s in decoded_surfaces),
              'source_surface_payload_bytes': input_bytes, 'total_decoded_pixels': pixels_total,
              'png_output_bytes': output_bytes, 'surfaces': decoded_surfaces,
              'sprites': sprite_reports, 'material_layer_bindings': bindings, 'validation_errors': [],
              'limits': {'max_decoded_rgba_bytes': MAX_TOTAL_DECODED_RGBA, 'max_png_bytes': MAX_OUTPUT_BYTES},
              'interpretation': ['Linear source indexed8 expanded using source palette in file order.',
                                 'Source palette bytes retained as RGBA, without PS2 alpha remapping.',
                                 'Palette reorder used by GPU upload is not applied to the logical PNG.',
                                 'Original material blend/wrap/UV transforms are not baked into texture pixels.',
                                 'No claim of original-runtime rendered pixel equivalence.']}
    (HERE / 'character_texture_report.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('surface_count', 'mip_png_count', 'total_decoded_pixels', 'png_output_bytes')}))


if __name__ == '__main__':
    main()
