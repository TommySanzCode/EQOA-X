"""Independent bounded source-texture/package audit; never executes Xbox code.

The original CHAR.ESF remains read-only. Only texture_audit.json is written.
The ESF envelope reader is shared; material, surface, primitive, PNG and Morton
interpretations below are independent of the exporter and generated headers.
"""
from pathlib import Path
from collections import Counter
import argparse
import ast
import hashlib
import json
import math
import re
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

XEMU_REVISION = '75650bd8cd91945f7b79774e2cee0b200ca373ff'
PRIMARY_SOURCES = {
    'hw/xbox/nv2a/pgraph/swizzle.c': '397e94eb8a6ece7e42bbe8575b3d8d0721f57ba33d303e9e26702402cd9955c6',
    'hw/xbox/nv2a/pgraph/vk/constants.h': 'fffe5322caf5bbe274bb9d46ef1436eff44a2ad0a538e4069cd629f95eccce1f',
    'hw/xbox/nv2a/pgraph/vk/texture.c': '38dd3a0f98841d95e0bfce3a94508f6f14983b30d32310efdd33cd039f1fb335',
    'hw/xbox/nv2a/pgraph/texture.c': '375df0f8570441e6d6be677b13a80b2c8158c7024e3c713e40cf7958d373c87c',
    'hw/xbox/nv2a/pgraph/glsl/psh.c': 'c68f36467d100c119314e9da5b94b1b1485ffccdd4fceda360934bcc286b19bb',
}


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


def compiled_main_links(xbe,animation,known):
    """Compare main.obj text after masking exactly its COFF relocation words."""
    data = (HERE/'main.obj').read_bytes()
    machine,count,_,symtab,symcount,opt,_ = struct.unpack_from('<HHIIIHH',data)
    require(machine == 0x14c and opt == 0 and 0 < count < 100, 'COFF fixture header')
    strings = symtab+18*symcount
    stringsize = struct.unpack_from('<I',data,strings)[0]
    require(strings+stringsize <= len(data), 'COFF strings boundary')
    symbols,i = {},0
    while i < symcount:
        at = symtab+i*18
        name = data[at:at+8]
        if name[:4] == bytes(4):
            start = strings+struct.unpack('<I',name[4:])[0]
            require(strings+4 <= start < strings+stringsize, 'COFF name offset')
            name = data[start:data.index(b'\0',start,strings+stringsize)]
        else:
            name = name.split(b'\0')[0]
        value,section,typ,storage,aux = struct.unpack_from('<IhHBB',data,at+8)
        symbols[i] = dict(name=name.decode('ascii'),value=value,section=section,type=typ)
        i += 1+aux
    skin = next(s for s in symbols.values() if s['name'] == '_eqoa_skin_vertices')
    at = 20+(skin['section']-1)*40
    _,_,size,raw,reloc,_,relcount,_,_ = struct.unpack_from('<IIIIIIHHI',data,at+8)
    require(raw+size <= len(data) and reloc+relcount*10 <= len(data), 'COFF text extent')
    offset = animation['compiled_skin_routine']['xbe_file_offset']-skin['value']
    va = animation['compiled_skin_routine']['xbe_virtual_address']-skin['value']
    require(0 <= offset <= len(xbe)-size, 'Main text mapped extent')
    require(any(s['executable'] and s['raw_offset'] <= offset and offset+size <= s['raw_end']
                for s in animation['structure']['sections']), 'Main text mapping not executable')
    body,mask = data[raw:raw+size],bytearray(b'\1'*size)
    links = []
    for i in range(relcount):
        address,index,typ = struct.unpack_from('<IIH',data,reloc+i*10)
        require(address+4 <= size and index in symbols and typ in (6,20), 'Unsupported main relocation')
        mask[address:address+4] = bytes(4)
        symbol = symbols[index]
        if symbol['name'] in known:
            require(typ == 6, 'Data reference must be DIR32')
            addend = struct.unpack_from('<I',body,address)[0]
            word = struct.unpack_from('<I',xbe,offset+address)[0]
            require(word == known[symbol['name']]+addend, 'Compiled texture/draw data reference differs')
            links.append(dict(symbol=symbol['name'],main_text_offset=address,
                              xbe_file_offset=offset+address,coff_addend=addend,
                              xbe_word=word,base_address=known[symbol['name']]))
    require(all(not mask[i] or xbe[offset+i] == body[i] for i in range(size)), 'Linked main nonrelocated code differs')
    require(all(any(l['symbol'] == n for l in links) for n in known), 'Missing compiled draw/texture-table reference')
    return dict(main_obj_sha256=sha(data),text_file_offset=offset,text_virtual_address=va,
                text_extent_bytes=size,nonrelocated_bytes_compared=sum(mask),relocation_count=relcount,
                known_data_references=links,all_nonrelocated_text_matches=True,
                limit='Static COFF/link matching and manual C/shader review; CPU/GPU instructions not executed')


def shader_review(xbe,sections):
    import audit_animation
    registers = (ROOT/'vendor/nxdk/lib/pbkit/nv_regs.h').read_text()
    defines = dict(re.findall(r'^#\s*define\s+(\w+)\s+([^\r\n]+)',registers,re.M))
    def number(text):
        def interpret(node):
            if isinstance(node,ast.Constant) and isinstance(node.value,int):
                return node.value
            if isinstance(node,ast.Name):
                require(node.id in defines, 'Unknown register symbol')
                return number(defines[node.id].split('//')[0].strip())
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id == 'MASK':
                require(len(node.args) == 2 and not node.keywords, 'Unexpected MASK form')
                mask,value = [interpret(v) for v in node.args]
                return (value<<((mask&-mask).bit_length()-1))&mask
            if isinstance(node,ast.BinOp):
                a,b = interpret(node.left),interpret(node.right)
                if isinstance(node.op,ast.BitOr): return a|b
                if isinstance(node.op,ast.BitAnd): return a&b
                if isinstance(node.op,ast.LShift): return a<<b
                if isinstance(node.op,ast.Add): return a+b
                if isinstance(node.op,ast.Mult): return a*b
            raise ValueError('Register expression outside bounded arithmetic grammar')
        return interpret(ast.parse(text.replace('\n',' ').strip(),mode='eval').body)
    fragment = (HERE/'base.inl').read_text()
    commands = [dict(method=number(method),word=number(value),method_expression=method.strip())
                for method,value in re.findall(r'pb_push1\(p,\s*(.*?),\s*(.*?)\);',fragment,re.S)]
    require(len(commands) == 9, 'Unexpected base shader command count')
    by_method = {c['method']:c['word'] for c in commands}
    require(by_method[number('NV097_SET_SHADER_STAGE_PROGRAM')] == 1, 'Base shader stage program')
    require(by_method[number('NV097_SET_COMBINER_SPECULAR_FOG_CW0')] == 8 and
            by_method[number('NV097_SET_COMBINER_SPECULAR_FOG_CW1')] == 0x3000,
            'Base shader must select texture0 RGB and inverted-zero alpha')
    vs = (HERE/'vs.inl').read_text()
    words = [int(x,16) for x in re.findall(r'0x[0-9a-fA-F]{8}',vs)]
    require(len(words) == 176, 'Unexpected vertex shader program size')
    program = audit_animation.locate_array(xbe,sections,struct.pack('<176I',*words),'vertex_shader')
    require((HERE/'vs.inl').read_bytes() == (HERE/'baseline_animation/vs.inl').read_bytes(),
            'Vertex shader differs from animation baseline')
    dependencies = (HERE/'main.c.d').read_text()
    require('base.inl' in dependencies and 'textures.h' in dependencies, 'New shader/table absent from target dependency')
    return dict(method='Manual C/Cg/binding review plus bounded generated-register decoding and compiled-code linkage',
                base_shader_commands=commands,vertex_program=program,vertex_program_unchanged=True,
                source_coordinate_path='Source signed UV -> CPU copy unchanged -> attribute9 float2 at byte24/stride32 -> I.tex -> TEX0 -> projective texture stage0',
                color_policy='Base texture0 RGB, unlit, untinted; final alpha1; test/blend/alpha-kill off',
                sampler=dict(address_word=0x10101,filter_word=0x01010000,control0_word=0x40000000,
                             control1_word=0,mip_levels=1,min_lod=0,max_lod=0),
                draw_review='Eight contiguous runs, each <=60 words and multiple of3; begin/end TRIANGLES; source indices unmodified',
                upload_review='One-time contiguous WC copies, allocation checks and sfence; pb_end reaches nxdk WC flush before DMA publication',
                files=[dict(path=str(p),sha256=sha(p.read_bytes())) for p in
                       (HERE/'main.c',HERE/'base.ps.cg',HERE/'base.inl',HERE/'vs.vs.cg',HERE/'vs.inl',
                        ROOT/'vendor/nxdk/tools/fp20compiler/rc1.0_register.h')],
                runtime_tested=False)


def package_reference(summary,pixels,groups):
    # Reuse the separately audited animation verifier in memory. It does not
    # write its old report here; it reconstructs its source data again and runs
    # only the new Windows host C harness, never target code.
    import audit_animation
    animation = audit_animation.package_audit(audit_animation.reference())
    xbe = (HERE/'bin/default.xbe').read_bytes()
    sections = animation['structure']['sections']
    baseline = HERE/'baseline_animation'
    require(sha((baseline/'bin/default.xbe').read_bytes()) ==
            '7c1cbe538ad51fbd48508b8a52fa032db837b70d46de03ad6505dbcb93084db6',
            'Audited animation baseline missing or changed')
    baseline_files = ('skin_math.h','skin_data.h','meshes.h','animation_data/char_animation.eqs')
    for name in baseline_files:
        require((baseline/name).read_bytes() == (HERE/name).read_bytes(), 'Animation/source baseline changed: '+name)
    textures = []
    for s in summary['surfaces']:
        ident,w,h = s['resource_id'],s['width'],s['height']
        blob = morton(pixels[ident],w,h)
        located = audit_animation.locate_array(xbe,sections,blob,f'texture_{ident:08x}')
        textures.append(dict(resource_id=ident,width=w,height=h,**located))
    ids = [s['resource_id'] for s in summary['surfaces']]
    require(len(set(ids)) == 4, 'Texture ID ordering')
    draw_blob,word_offset = bytearray(),0
    expected_draws = []
    for group in groups:
        require(len(group['indices']) % 2 == 0, 'Fixture would require an unpaired GPU index')
        words = len(group['indices'])//2
        texture_index = ids.index(group['surface_id'])
        fields = (word_offset,words,texture_index,group['material_index'])
        draw_blob += struct.pack('<4I',*fields)
        expected_draws.append(dict(first_word=word_offset,word_count=words,texture_index=texture_index,
                                   material_index=group['material_index'],surface_id=group['surface_id']))
        word_offset += words
    require(word_offset == 318, 'Draw indices do not cover the 636 source triangle indices')
    draws = audit_animation.locate_array(xbe,sections,bytes(draw_blob),'material_draws')
    # The compiled table's pointer words must point to the independently located
    # image bytes, not merely coexist with an unrelated duplicate in the file.
    texture_table = bytearray()
    for t in textures:
        bits = t['width'].bit_length()-1
        fmt = (bits<<24)|(bits<<20)|(1<<16)|(0x3a<<8)|0x2a
        texture_table += struct.pack('<6I',t['resource_id'],t['width'],t['height'],fmt,t['bytes'],t['virtual_address'])
        t['format_word'] = fmt
    table = audit_animation.locate_array(xbe,sections,bytes(texture_table),'texture_descriptors')
    linkage = compiled_main_links(xbe,animation,dict(_eqoa_material_draws=draws['virtual_address'],
                                                     _eqoa_textures=table['virtual_address']))
    # The existing full source index array is checked by the independent
    # animation audit; here each descriptor slice must reproduce its raw run.
    index_entry = animation['geometry'][1]['arrays'][1]
    for group,draw in zip(groups,expected_draws):
        start = index_entry['file_offset']+draw['first_word']*4
        words = xbe[start:start+draw['word_count']*4]
        require(words == struct.pack('<'+'H'*len(group['indices']),*group['indices']),
                'Descriptor does not select its exact original triangle run')
    return dict(status='pass',source_reference=summary,textures=textures,
                texture_bytes=sum(t['bytes'] for t in textures),draw_descriptor_array=draws,
                texture_descriptor_array=table,compiled_main_links=linkage,
                shader_and_sampler_review=shader_review(xbe,sections),
                expected_draws=expected_draws,animation_continuity=animation,
                animation_baseline_preserved=True,baseline_unchanged_files=list(baseline_files),
                xbe_sha256=sha(xbe),xbe_bytes=len(xbe),xbox_runtime_tested=False,
                audit_script_sha256=sha(Path(__file__).read_bytes()),
                audit_dependencies=[dict(path=str(p),sha256=sha(p.read_bytes())) for p in
                    (ASSETS/'asset_archive.py',ASSETS/'probe_assets.py',HERE/'audit_animation.py',
                     ROOT/'tools/inspect_xbe.py')],
                primary_source_review=dict(method='Manual source review; no emulator execution or dependency',
                    xemu_revision=XEMU_REVISION,
                    xemu_sources=[dict(url=f'https://github.com/xemu-project/xemu/blob/{XEMU_REVISION}/{path}',
                                       sha256=digest) for path,digest in PRIMARY_SOURCES.items()],
                    local_sources=[dict(path=str(p),sha256=sha(p.read_bytes())) for p in
                        (ROOT/'vendor/nxdk/lib/pbkit/nv_regs.h',ROOT/'vendor/nxdk/lib/pbkit/pbkit.c',
                         ASSETS/'mesh_parser_focus.c',ASSETS/'pixel_conversion_focus.c')]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-only',action='store_true',help='Read-only original-data audit, no report write')
    args = parser.parse_args()
    summary,pixels,groups = source_reference()
    if args.source_only:
        print(json.dumps(summary,indent=2))
        return
    report = package_reference(summary,pixels,groups)
    (HERE/'texture_audit.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('status','xbe_sha256','xbe_bytes','texture_bytes',
                                          'animation_baseline_preserved','xbox_runtime_tested')},indent=2))


if __name__ == '__main__':
    main()
