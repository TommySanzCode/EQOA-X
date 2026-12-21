"""Independent bounded source-texture/package audit; never executes Xbox code.

The original CHAR.ESF remains read-only. Only texture_audit.json is written.
The ESF envelope reader is shared; material, surface, primitive, PNG and Morton
interpretations below are independent of the exporter and generated headers.
"""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import math
import struct
import sys
import zlib

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ROOT/'asset_research'
sys.path.insert(0, str(ASSETS))
sys.path.insert(0, str(ROOT/'tools'))
from asset_archive import open_asset, Cursor
from inspect_xbe import source_definitions, inspect_bytes


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rgba_png(path, w, h):
    data = path.read_bytes()
    require(data[:8] == b'\x89PNG\r\n\x1a\n', 'Invalid PNG signature')
    pos, kinds, compressed = 8, [], bytearray()
    while pos < len(data):
        require(pos+12 <= len(data), 'Truncated PNG')
        n = struct.unpack_from('>I', data, pos)[0]
        require(n <= len(data)-pos-12, 'PNG chunk outside file')
        kind, payload = data[pos+4:pos+8], data[pos+8:pos+8+n]
        require(zlib.crc32(kind+payload) == struct.unpack_from('>I', data, pos+8+n)[0], 'PNG CRC')
        kinds.append(kind)
        if kind == b'IHDR':
            require(payload == struct.pack('>II5B', w,h,8,6,0,0,0), 'PNG format/dimensions')
        elif kind == b'IDAT':
            compressed += payload
        elif kind == b'IEND':
            require(n == 0 and pos+12 == len(data), 'PNG EOF')
        else:
            raise ValueError('PNG outside bounded writer profile')
        pos += n+12
    require(kinds == [b'IHDR', b'IDAT', b'IEND'], 'PNG chunk order')
    count = h*(4*w+1)
    require(count <= 1024*1024, 'PNG output cap')
    decoder = zlib.decompressobj()
    scan = decoder.decompress(compressed, count+1)
    require(len(scan) == count and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
            'PNG deflate bounds')
    require(all(scan[y*(4*w+1)] == 0 for y in range(h)), 'PNG filter outside writer profile')
    return b''.join(scan[y*(4*w+1)+1:(y+1)*(4*w+1)] for y in range(h))


def morton(rgba, w, h):
    """Place each coordinate bit into alternating active-dimension bit slots."""
    require(w > 0 and h > 0 and w & (w-1) == h & (h-1) == 0, 'Non-POT texture')
    require(len(rgba) == w*h*4, 'RGBA extent')
    slots, bit = [], 1
    while bit < max(w,h):
        if bit < w:
            slots.append((0, bit))
        if bit < h:
            slots.append((1, bit))
        bit <<= 1
    output, visited = bytearray(len(rgba)), set()
    for y in range(h):
        for x in range(w):
            address = sum((1 << index) for index,(dimension, mask) in enumerate(slots)
                          if (x,y)[dimension] & mask)
            require(address not in visited and address < w*h, 'Morton collision/bounds')
            visited.add(address)
            output[address*4:address*4+4] = rgba[(y*w+x)*4:(y*w+x+1)*4]
    require(len(visited) == w*h, 'Incomplete Morton permutation')
    return bytes(output)


def parse_material(node, reader):
    require(node.kind == 0x1100 and node.version == 3, 'Material version outside fixture')
    c = Cursor(node.payload(reader))
    count, flags = c.read('iI')
    emissive = list(c.read('4B'))
    require(1 <= count <= 2, 'Fixture layer count')
    layers = []
    for _ in range(count):
        layer_flags, surface, wrap, blend = c.read('IIii')
        color = list(c.read('4B'))
        matrix = list(c.read('9f'))
        lod, rate_u, rate_v = c.read('3f')
        require(all(math.isfinite(x) for x in matrix+[lod,rate_u,rate_v]), 'Nonfinite material')
        layers.append(dict(flags=layer_flags,surface_id=surface,wrap_mode=wrap,blend_mode=blend,
                           color=color,uv_matrix=matrix,stored_lod=lod,uv_rate=[rate_u,rate_v]))
    c.finish()
    return dict(object_offset=node.offset,payload_sha256=sha(c.data),flags=flags,emissive=emissive,layers=layers)


def parse_surface(node, reader):
    require(node.kind == 0x1000 and node.version == 0, 'Surface version outside fixture')
    c = Cursor(node.payload(reader))
    ident,w,h,fmt,mips,palette_count = c.read('I5i')
    require(fmt == 1 and w in (64,128) and h == w and mips == w.bit_length(), 'Surface fixture format')
    require(palette_count == 256, 'Palette fixture length')
    palette = c.bytes(4*palette_count)
    levels, base_rgba = [], None
    mw,mh = w,h
    for level in range(mips):
        stride = c.read('i')
        require(mw <= stride <= 1024, 'Source mip row bounds')
        rows = c.bytes(stride*mh)
        indices = b''.join(rows[y*stride:y*stride+mw] for y in range(mh))
        require(max(indices) < palette_count, 'Palette index out of bounds')
        rgba = b''.join(palette[i*4:i*4+4] for i in indices)
        png = ASSETS/f'character_texture_examples/texture_{ident:08x}_mip{level}.png'
        require(rgba_png(png,mw,mh) == rgba, 'PNG differs from original palette/index records')
        levels.append(dict(level=level,width=mw,height=mh,stride=stride,
                           indices_sha256=sha(indices),rgba_sha256=sha(rgba),png_sha256=sha(png.read_bytes())))
        if level == 0:
            base_rgba = rgba
        mw,mh = max(1,mw//2),max(1,mh//2)
    c.finish()
    return dict(resource_id=ident,object_offset=node.offset,payload_offset=node.payload_offset,
                payload_bytes=len(c.data),payload_sha256=sha(c.data),width=w,height=h,
                palette_sha256=sha(palette),mips=levels,rgba_sha256=sha(base_rgba),
                alpha_histogram=dict(Counter(base_rgba[3::4])),swizzled_sha256=sha(morton(base_rgba,w,h))),base_rgba


def parse_primitive(node, reader):
    require(node.kind == 0x1210 and node.version == 2, 'Skin primitive version')
    c = Cursor(node.payload(reader))
    resource,fmt,run_count,strip_count,vertex_count,posbits,uvbits,normalbits = c.read('I7i')
    require((resource,fmt,run_count,strip_count,vertex_count,posbits,uvbits,normalbits) ==
            (0,5,8,60,332,9,10,7), 'Unexpected bounded primitive fixture')
    vertices,strips,triangles = [],[],[]
    for _ in range(strip_count):
        count, material = c.read('2i')
        require(3 <= count <= vertex_count-len(vertices) and 0 <= material < 8, 'Strip bounds')
        first = len(vertices)
        for _ in range(count):
            packed = c.read('5h')
            normal,bones,weights = c.read('3b'),c.read('4B'),c.read('4b')
            vertices.append(dict(position=[x/(1<<posbits) for x in packed[:3]],
                                 uv=[x/(1<<uvbits) for x in packed[3:]],
                                 normal=[x/127 for x in normal],bones=list(bones),weights_raw=list(weights)))
        strips.append(dict(first=first,count=count,material=material))
        for j in range(count-2):
            triangle = [first+j+1-(j&1),first+j+(j&1),first+j+2]
            a,b,d = [vertices[i]['position'] for i in triangle]
            u,v = [[q[k]-a[k] for k in range(3)] for q in (b,d)]
            cross = [u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
            require(sum(x*x for x in cross) >= 1e-16, 'Unexpected degenerate in bounded fixture')
            triangles.append(dict(indices=triangle,material=material))
    c.finish()
    require(len(vertices) == 332 and len(triangles) == 212, 'Primitive totals')
    require(sum(i == 0 or s['material'] != strips[i-1]['material'] for i,s in enumerate(strips)) == run_count,
            'Material runs differ from header')
    return dict(payload_sha256=sha(c.data),vertices=vertices,strips=strips,triangles=triangles)


def source_reference():
    fixture = json.loads((ASSETS/'character_mesh_examples/char_sprite_0006aeb9.json').read_text())
    with open_asset('/DATA/CHAR.ESF') as (reader,roots,source):
        nodes = {n.offset:n for root in roots for n in root.walk()}
        sprite = nodes[0x6aeb9]
        require(sprite.kind == 0x2700, 'Selected sprite kind')
        children = list(sprite.walk())
        palette = [n for n in children if n.kind == 0x1110]
        require(len(palette) == 1, 'Ambiguous palette owner')
        header = [n for n in palette[0].children if n.kind == 0x1111]
        array = [n for n in palette[0].children if n.kind == 0x1101]
        require(len(header) == len(array) == 1 and header[0].payload_size == 4, 'Palette layout')
        palette_id = struct.unpack('<I',header[0].payload(reader))[0]
        require(palette_id == 0x4b9c21a4 and len(array[0].children) == 8, 'Palette identity/count')
        materials = [parse_material(n,reader) for n in array[0].children]
        surfaces,pixels = [],{}
        for n in children:
            if n.kind == 0x1000:
                surface,rgba = parse_surface(n,reader)
                require(surface['resource_id'] not in pixels, 'Duplicate surface ID')
                surfaces.append(surface);pixels[surface['resource_id']] = rgba
        require(len(surfaces) == 4, 'Surface count')
        sub = nodes[0x85a19]
        require(sub.kind == 0x2321 and sub.payload_size == 32, 'Skin subsprite header')
        subsprite_id,sub_palette_id = struct.unpack_from('<II',sub.payload(reader))
        require(sub_palette_id == palette_id, 'Subsprite palette association')
        mesh = parse_primitive(nodes[0x85a45],reader)
        expected = next(m for m in fixture['meshes'] if m['object_offset'] == 0x85a45)
        require(mesh['strips'] == expected['strips'] and mesh['triangles'] == expected['triangles'] and
                mesh['payload_sha256'] == expected['payload_sha256'], 'Raw primitive vs exported mesh mismatch')
        for a,b in zip(mesh['vertices'],expected['vertices']):
            require(all(a[k] == b[k] for k in a), 'Raw vertex vs exported mesh mismatch')
        exported_materials = fixture['material_palettes'][0]['materials']
        for i,(a,b) in enumerate(zip(materials,exported_materials)):
            require(a['layers'] == [{k:v for k,v in layer.items() if k != 'effective_lod'} for layer in b['layers']],
                    'Original material differs from exported mapping')
            a['palette_index'] = i
            require(all(layer['surface_id'] in pixels for layer in a['layers']), 'Unresolved texture')
        groups = []
        for face in mesh['triangles']:
            if not groups or groups[-1]['material_index'] != face['material']:
                groups.append(dict(material_index=face['material'],indices=[]))
            groups[-1]['indices'] += face['indices']
        require(len(groups) == 8, 'Triangle runs')
        for group in groups:
            group['surface_id'] = materials[group['material_index']]['layers'][0]['surface_id']
            group['triangle_count'] = len(group['indices'])//3
            group['index_count'] = len(group['indices'])
            group['indices_sha256'] = sha(struct.pack('<'+'H'*len(group['indices']),*group['indices']))
        source['logical_bytes_read'] = reader.bytes_read
    summary = dict(source=source,sprite_offset=0x6aeb9,primitive_offset=0x85a45,palette_id=palette_id,
                   subsprite_id=subsprite_id,materials=materials,surfaces=surfaces,
                   groups=[{k:v for k,v in g.items() if k != 'indices'} for g in groups],
                   vertices=332,triangles=212,all_source_png_mips_checked=sum(len(s['mips']) for s in surfaces),
                   uv_bounds=[min(v['uv'][k] for v in mesh['vertices']) for k in range(2)]+
                             [max(v['uv'][k] for v in mesh['vertices']) for k in range(2)])
    return summary,pixels,groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-only',action='store_true',help='Read-only original-data audit, no report write')
    args = parser.parse_args()
    summary,pixels,groups = source_reference()
    if args.source_only:
        print(json.dumps(summary,indent=2))
        return
    raise ValueError('Final package audit awaits the stable texture build; use --source-only')


if __name__ == '__main__':
    main()
