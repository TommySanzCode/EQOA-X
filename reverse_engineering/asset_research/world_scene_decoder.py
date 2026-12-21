"""Export one coherent LAVASTM room through bounded sparse, read-only ISO access.

The deterministic room is the nearest populated cell directly below baseline
room 199 with the same X/Z bounds. Original code is never executed. Existing
baseline fixtures and shared decoders are not modified.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
from asset_archive import Cursor, open_asset
import mesh_decoder as meshlib
import world_fixture_decoder as baseline
from character_texture_decoder import verify_png

HERE = Path(__file__).resolve().parent
READ_CAP = 2 * 1024 * 1024
VERTEX_CAP = 4000
TEXTURE_CAP = 16
OUTPUT_CAP = 6 * 1024 * 1024
require = baseline.require


class BudgetReader:
    def __init__(self, reader, maximum=READ_CAP):
        self.reader, self.maximum = reader, maximum

    @property
    def size(self):
        return self.reader.size

    @property
    def bytes_read(self):
        return self.reader.bytes_read

    def read(self, offset, count):
        require(count >= 0 and self.bytes_read + count <= self.maximum,
                'Sparse ISO read budget exceeded')
        return self.reader.read(offset, count)


class PayloadReader:
    """Bound a helper to a single already-read payload, without additional I/O."""
    def __init__(self, node, data):
        self.offset, self.data = node.payload_offset, data

    def read(self, offset, count):
        start = offset - self.offset
        require(start >= 0 and count >= 0 and start + count <= len(self.data),
                'Read outside captured payload')
        return self.data[start:start + count]


def only(node, kind):
    children = [n for n in node.children if n.kind == kind]
    require(len(children) == 1, f'Expected unique {kind:#x} child at {node.offset:#x}')
    return children[0]


def room_header(node, data, index):
    require(node.kind == 0x3240 and node.version == 2 and len(data) >= 44,
            'Unsupported room header')
    sid, pid, flags, *fields = struct.unpack_from('<3I6f2i', data)
    box = fields[:6]
    require(all(math.isfinite(x) for x in box) and all(box[k] <= box[k+3] for k in range(3)),
            'Nonfinite or inverted room bounds')
    require(fields[6] >= 0 and fields[7] >= 0, 'Negative portal counts')
    return {'index': index, 'object_offset': node.offset, 'sprite_id': sid,
            'material_palette_id': pid, 'flags': flags, 'bounds_min': box[:3],
            'bounds_max': box[3:], 'portal_count': fields[6], 'portal_vertex_count': fields[7]}


def positioned_mesh(node, data, translations, sprite_box, room, palette_size):
    """Decode, cross-check raw packed fields, and apply the proven translation."""
    require(node.kind == 0x1200 and node.version == 2, 'Unsupported selected primitive')
    mesh = meshlib.decode_mesh(node, PayloadReader(node, data))
    require(mesh['format'] == 4 and mesh['packing'] == [5, 10, 7],
            'Selected scene requires format4 packing [5,10,7]')
    require(mesh['vertex_count'] <= VERTEX_CAP, 'Selected scene exceeded vertex cap')
    require(all(math.isfinite(x) for row in translations for x in row), 'Nonfinite pretranslation')
    require(all(0 <= s['material'] < palette_size for s in mesh['strips']),
            'Strip material outside referenced palette')
    c = Cursor(data)
    c.read('I7i')
    vertex_index = 0
    for strip in mesh['strips']:
        require(c.read('2i') == (strip['count'], strip['material']), 'Strip raw-field mismatch')
        for _ in range(strip['count']):
            packed, normal, color, group = c.read('5h'), c.read('3b'), c.read('4B'), c.read('h')
            v = mesh['vertices'][vertex_index]
            require(tuple(v['position']) == tuple(x / 32 for x in packed[:3]) and
                    tuple(v['uv']) == tuple(x / 1024 for x in packed[3:]) and
                    tuple(v['color']) == color and v['group'] == group and
                    tuple(round(x * 127) for x in v['normal']) == normal,
                    'Packed field differs from shared mesh decoder')
            require(0 <= group < len(translations), 'Vertex group outside pretranslations')
            v.update({'packed_position': packed[:3], 'packed_uv': packed[3:],
                      'local_position': v['position'], 'normal_raw': normal,
                      'normal': tuple(x / 128 for x in normal),
                      'position': tuple(packed[k] / 32 + translations[group][k] for k in range(3))})
            vertex_index += 1
    c.finish()
    points = [v['position'] for v in mesh['vertices']]
    require(baseline.within(points, sprite_box[:3], sprite_box[3:]),
            'World vertex outside declared sprite bounds')
    require(baseline.within(points, room['bounds_min'], room['bounds_max']),
            'World vertex outside declared room bounds')
    # The shared helper expands strips before translation. With one group its
    # degeneracy/orientation decisions remain unchanged in world coordinates.
    require(len({v['group'] for v in mesh['vertices']}) == 1,
            'Multiple groups require world-space strip degeneracy review')
    mesh.update({'local_bounds_min': mesh['bounds_min'], 'local_bounds_max': mesh['bounds_max'],
                 'bounds_min': [min(p[k] for p in points) for k in range(3)],
                 'bounds_max': [max(p[k] for p in points) for k in range(3)],
                 'declared_bounds_min': sprite_box[:3], 'declared_bounds_max': sprite_box[3:],
                 'position_space': 'world', 'position_formula': 'packed_position / 32 + pretranslations[group]',
                 'normal_formula': 'normal_raw * 2^-7; no unit-length normalization',
                 'color_note': 'Original four unsigned packed color bytes; no lighting or GS color shift applied.',
                 'within_declared_bounds': True, 'room_index': room['index'],
                 'subsprite_id': room['sprite_id'], 'material_palette_id': room['material_palette_id'],
                 'material_indices': list(range(palette_size)),
                 'surface_ids': [], 'obj': f"lavastm_room{room['index']}.obj"})
    return mesh


def topology(mesh):
    """Measure exact-position adjacency; do not weld or alter exported geometry."""
    points = [tuple(v['position']) for v in mesh['vertices']]
    parents = list(range(len(mesh['triangles'])))
    edges = defaultdict(list)
    areas = []
    upward = downward = vertical = uv_degenerate = 0
    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    for i, t in enumerate(mesh['triangles']):
        p, q, r = [points[j] for j in t['indices']]
        a, b = [q[k]-p[k] for k in range(3)], [r[k]-p[k] for k in range(3)]
        cross = [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
        require(sum(x*x for x in cross) > 0, 'Exported triangle degenerated after placement')
        areas.append(math.sqrt(sum(x*x for x in cross))/2)
        upward += cross[1] > 1e-7
        downward += cross[1] < -1e-7
        vertical += abs(cross[1]) <= 1e-7
        u, v, w = [mesh['vertices'][j]['uv'] for j in t['indices']]
        uv_degenerate += abs((v[0]-u[0])*(w[1]-u[1])-(v[1]-u[1])*(w[0]-u[0])) < 1e-12
        for a, b in ((p,q),(q,r),(r,p)):
            key = tuple(sorted((a,b)))
            for other in edges[key]:
                parents[find(i)] = find(other)
            edges[key].append(i)
    sizes = Counter(find(i) for i in range(len(parents)))
    return {'unique_world_positions': len(set(points)), 'unique_heights': len({p[1] for p in points}),
            'height_relief': mesh['bounds_max'][1]-mesh['bounds_min'][1],
            'exact_edge_components': len(sizes), 'component_triangle_counts': sorted(sizes.values(), reverse=True),
            'edge_incidence_histogram': dict(sorted(Counter(map(len,edges.values())).items())),
            'diagnostic_winding_upward': upward, 'diagnostic_winding_downward': downward,
            'diagnostic_winding_vertical': vertical, 'uv_degenerate_triangles': uv_degenerate,
            'triangle_area_sum': sum(areas),
            'interpretation': 'Adjacency uses exact equal positions, ignoring UV/material splits; no topology repair, collision or walkability claim.'}


def read_scene(raw_reader, roots, source):
    require(raw_reader.size == baseline.SIZE and source['iso_byte_offset'] == baseline.ISO_OFFSET,
            'Unexpected LAVASTM extent')
    require(source['esf']['objects'] == 17769 and len(roots) == 1, 'Unexpected LAVASTM tree')
    reader = BudgetReader(raw_reader)
    nodes = {n.offset:n for root in roots for n in root.walk()}
    payload_records = []
    def payload(node, cap=256*1024):
        data = node.payload(reader, maximum=cap)
        payload_records.append({'object_offset': node.offset, 'payload_offset': node.payload_offset,
                                'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        return data
    proxy_node = nodes[0x1043b47]
    require(proxy_node.kind == 0x8210 and proxy_node.version == 2, 'Wrong proxy object')
    proxy_data = payload(proxy_node)
    require(hashlib.sha256(proxy_data).hexdigest() == baseline.HASHES[proxy_node.offset], 'Baseline proxy hash changed')
    c = Cursor(proxy_data)
    require(c.read('i') == 2, 'Unexpected zone proxy count')
    proxies = []
    for _ in range(2):
        z, b, size = c.read('2QI')
        values = c.read('9f')
        require(all(math.isfinite(v) for v in values), 'Nonfinite zone proxy')
        require(nodes[z].kind == 0x3000 and nodes[b].kind == 0x3200 and
                nodes[b].parent is nodes[z] and nodes[b].end - b == size, 'Invalid zone proxy link')
        proxies.append({'zone_offset':z, 'base_offset':b, 'base_size':size,
                        'position_metadata':values[:3], 'bounds_min':values[3:6], 'bounds_max':values[6:]})
    c.finish()
    zone, zone_base = nodes[proxies[0]['zone_offset']], nodes[proxies[0]['base_offset']]
    resources, room_array = only(zone,0x3100), only(zone_base,0x3230)
    translations_node = only(zone_base,0x3250)
    trans_data = payload(translations_node)
    require(hashlib.sha256(trans_data).hexdigest() == baseline.HASHES[translations_node.offset], 'Baseline translations changed')
    c = Cursor(trans_data)
    count = c.read('i')
    require(0 < count <= 64 and len(trans_data) == 4+12*count, 'Invalid translation count')
    translations = [c.read('3f') for _ in range(count)]
    c.finish()
    anchor_node = room_array.children[199]
    anchor_data = payload(anchor_node)
    require(hashlib.sha256(anchor_data).hexdigest() == baseline.HASHES[anchor_node.offset], 'Baseline room changed')
    anchor = room_header(anchor_node,anchor_data,199)
    simple = defaultdict(list)
    for sub in resources.children:
        if sub.kind != 0x2310:
            continue
        headers = [n for n in sub.children if n.kind == 0x2311]
        prims = [n for n in sub.children if n.kind == 0x1200]
        if len(headers) != 1 or len(prims) != 1 or headers[0].version != 0 or headers[0].payload_size != 32:
            continue
        hd = headers[0].payload(reader)
        ident,pid,*box = struct.unpack('<2I6f',hd)
        p = prims[0]
        if p.version == 2 and p.payload_size >= 32:
            ph = struct.unpack('<I7i',reader.read(p.payload_offset,32))
            simple[ident].append((sub,headers[0],p,pid,box,ph))
    candidates = []
    for index, node in enumerate(room_array.children):
        if node.kind != 0x3240 or node.version != 2 or node.payload_size != 44:
            continue
        room = room_header(node,reader.read(node.payload_offset,44),index)
        if room['portal_count'] or room['portal_vertex_count'] or room['flags'] != 1:
            continue
        same_xz = all(room[key][k] == anchor[key][k] for key in ('bounds_min','bounds_max') for k in (0,2))
        if not same_xz or room['bounds_max'][1] > anchor['bounds_min'][1]:
            continue
        matches = simple[room['sprite_id']]
        if len(matches) != 1:
            continue
        sub, header, prim, pid, box, ph = matches[0]
        if pid != room['material_palette_id'] or ph[1] != 4 or not 100 <= ph[4] <= VERTEX_CAP:
            continue
        candidates.append({'room':room,'sub':sub,'header':header,'primitive':prim,'sprite_box':box,
                           'vertical_gap':anchor['bounds_min'][1]-room['bounds_max'][1], 'vertices':ph[4]})
    require(candidates, 'No bounded populated room directly below baseline')
    candidates.sort(key=lambda x:(x['vertical_gap'],x['room']['index']))
    selected = candidates[0]
    room = selected['room']
    require(room['index'] == 206 and selected['primitive'].offset == 0x1f1935,
            'Deterministic fixture selection changed')
    selected_room_data = payload(room_array.children[room['index']])
    require(len(selected_room_data) == 44, 'Expected complete zero-portal room payload')
    payload(selected['header'])
    pal_matches = []
    for p in resources.children:
        if p.kind != 0x1110:
            continue
        h = only(p,0x1111)
        require(h.payload_size == 4, 'Unsupported palette header')
        if struct.unpack('<I',h.payload(reader))[0] == room['material_palette_id']:
            pal_matches.append(p)
    require(len(pal_matches) == 1, 'Palette definition is not unique inside selected zone resources')
    palette = pal_matches[0]
    payload(only(palette,0x1111))
    materials = []
    for i,n in enumerate(only(palette,0x1101).children):
        require(n.kind == 0x1100 and n.version == 3, 'Unsupported material object')
        data = payload(n,4096)
        material = meshlib.decode_material(n,PayloadReader(n,data))
        material.update({'palette_id':room['material_palette_id'],'palette_index':i})
        materials.append(material)
    primitive_data = payload(selected['primitive'])
    mesh = positioned_mesh(selected['primitive'],primitive_data,translations,selected['sprite_box'],room,len(materials))
    mesh.update({'owner_offset':zone.offset,'archive':baseline.ASSET,'subsprite_object_offset':selected['sub'].offset})
    used = sorted({t['material'] for t in mesh['triangles']})
    ids = {l['surface_id'] for i in used for l in materials[i]['layers'] if l['surface_id']}
    require(len(ids) <= TEXTURE_CAP, 'Texture count exceeded cap')
    mesh['surface_ids'] = sorted(ids)
    surfaces, images = [], []
    surface_nodes = defaultdict(list)
    for n in only(palette,0x1001).children:
        require(n.kind == 0x1000 and n.payload_size >= 24, 'Unexpected surface object')
        surface_nodes[struct.unpack('<I',reader.read(n.payload_offset,4))[0]].append(n)
    for ident in sorted(ids):
        require(len(surface_nodes[ident]) == 1, 'Used surface not uniquely defined in referenced palette')
        n = surface_nodes[ident][0]
        require(n.version == 0, 'Unsupported source surface version')
        data = payload(n,256*1024)
        _, w, h, fmt, count = struct.unpack_from('<I4i',data)
        require(fmt == 1 and 0 < w <= 512 and 0 < h <= 512 and 0 < count <= 10, 'Surface exceeded indexed8 fixture scope')
        captured = []
        original_png = meshlib.png
        try:
            meshlib.png = lambda path,w,h,rgba: captured.append((path.name,w,h,rgba))
            surface = meshlib.decode_surface(n,PayloadReader(n,data),Path('.'))
        finally:
            meshlib.png = original_png
        require(len(captured) == count, 'Decoded mip count differs')
        filename,w,h,rgba = captured[0]
        images.append((filename,w,h,rgba))
        for level in surface['mipmaps']:
            level['exported'] = level['level'] == 0
            if not level['exported']:
                level.pop('png')
        surface.update({'palette_id':room['material_palette_id'],'archive':baseline.ASSET,
                        'source_mip_count':count,'payload_sha256':hashlib.sha256(data).hexdigest()})
        surfaces.append(surface)
    base_scope = all(len(materials[i]['layers']) >= 1 and materials[i]['layers'][0]['wrap_mode'] == 0 and
                     materials[i]['layers'][0]['uv_rate'] == (0.0,0.0) for i in used)
    require(base_scope, 'Selected base layers exceed static repeat scope')
    data = {'schema':'eqoa-world-scene-1','source':source,'source_payloads':payload_records,
            'selection':{'algorithm':'Nearest populated zero-portal format4 room below baseline room199 with identical X/Z bounds; sort by vertical gap then room index.',
                         'anchor_room':anchor,'candidates':[{'room_index':x['room']['index'],'vertices':x['vertices'],
                                                          'vertical_gap':x['vertical_gap']} for x in candidates],
                         'selected_room_indices':[room['index']], 'vertex_cap':VERTEX_CAP,'texture_cap':TEXTURE_CAP},
            'world_zone_proxies':proxies,'selected_zone':0,'rooms':[room],
            'pretranslations':translations,'pretranslations_object_offset':translations_node.offset,
            'meshes':[mesh],'material_palettes':[{'dictionary_id':room['material_palette_id'],
                                                 'object_offset':palette.offset,'materials':materials}],
            'materials':materials,'used_palette_indices':used,'surfaces':surfaces,
            'read_budget':{'maximum_bytes':READ_CAP,'bytes_read':reader.bytes_read,'archive_extracted':False,
                           'source_read_errors':0},
            'validation_errors':[],
            'topology':topology(mesh),
            'proof':{'exact_tree_eof':True,'baseline_anchor_payload_hashes_match':True,
                     'zone_and_resource_links_match':True,'packed_fields_cross_checked':True,
                     'world_bounds_match_sprite_and_room':True,'all_decoded_payloads_end_exactly':True,
                     'used_surfaces_unique_inside_palette':True,'first_layers_static_repeat':base_scope},
            'source_functions':{'ParseZoneRoom':'0x00854ff8','ParseZonePreTranslations':'0x00854df8',
                                'ParsePrimBuffer':'0x0084e3b8','PickPrimBufferPackVUNCG':'0x00829720',
                                'SetPacking':'0x00819f90','UploadMatrices':'0x00824740',
                                'ParseMaterialPalObj':'0x00851598','ParseMaterial':'0x00851810','ParseSurfaceObj':'0x00851178'},
            'limits':['One complete source room primitive, not a full zone or identified landmark.',
                      'No actors, animation, collision, portal visibility, streaming or walkability reconstruction.',
                      'Source colors, material flags/emissive and all used layers are preserved as data; GS lighting/combiner/alpha are not emulated.',
                      'Six referenced indexed8 surfaces are decoded through exact payload ends; only mip0 PNGs are exported.',
                      'The one secondary blend-mode4 layer remains metadata and pixels; a first-layer preview omits it.',
                      'Unused palette members remain in their original order; their unneeded textures are not exported.',
                      'Triangle-strip orientation is diagnostic; no original culling or runtime rendered comparison.',
                      'Per-axis source quantization and raw normal/color fields are retained; no axis flip or guessed transforms.'],
            'decoder_hashes':{p:hashlib.sha256((HERE/p).read_bytes()).hexdigest() for p in
                              ('world_scene_decoder.py','world_fixture_decoder.py','mesh_decoder.py','asset_archive.py')}}
    return data,images,(selected['primitive'],primitive_data,translations,selected['sprite_box'],room,len(materials))


def export_obj(mesh,path):
    lines = ['# EQOA LAVASTM source room 206; original world positions, signed UVs and packed normals.',
             '# Material groups retain original palette indices; colors/layers/provenance are in JSON.',
             '# Diagnostic triangle winding; no original culling or material-rendering claim.']
    for key,prefix in (('position','v'),('uv','vt'),('normal','vn')):
        lines += [prefix+' '+' '.join(map(str,v[key])) for v in mesh['vertices']]
    previous = None
    for t in mesh['triangles']:
        if t['material'] != previous:
            lines.append(f"g room_206_palette_{mesh['material_palette_id']:08x}_material_{t['material']}")
            previous = t['material']
        lines.append('f '+' '.join(f'{i+1}/{i+1}/{i+1}' for i in t['indices']))
    path.write_text('\n'.join(lines)+'\n',encoding='utf-8')


def self_test(context):
    node,data,translations,box,room,palette_size = context
    tests = [('group index',32+8+17,struct.pack('<h',len(translations)),'Vertex group outside'),
             ('vertex count',16,struct.pack('<i',1671),'layout/declared counts mismatch'),
             ('material reference',32+4,struct.pack('<i',99),'Strip material outside')]
    results = []
    for name,offset,replacement,expected in tests:
        mutated = bytearray(data)
        mutated[offset:offset+len(replacement)] = replacement
        if name == 'material reference':
            # Replace a whole material value, preserving the authored run count
            # so the independent palette-range gate is the rejected condition.
            c = Cursor(data)
            _,_,_,strip_count,*_ = c.read('I7i')
            first_material = struct.unpack_from('<i',data,32+4)[0]
            for _ in range(strip_count):
                header_offset = c.pos
                count,material = c.read('2i')
                if material == first_material:
                    struct.pack_into('<i',mutated,header_offset+4,99)
                c.bytes(count*19)
            c.finish()
        try:
            positioned_mesh(node,bytes(mutated),translations,box,room,palette_size)
        except ValueError as e:
            require(expected in str(e),f'Wrong failure for {name}: {e}')
            results.append(name)
        else:
            raise ValueError(f'Malformed {name} accepted')
    bad = [list(x) for x in translations]
    bad[0][0] = float('nan')
    try:
        positioned_mesh(node,data,bad,box,room,palette_size)
    except ValueError as e:
        require('Nonfinite pretranslation' in str(e),'Wrong nonfinite failure')
        results.append('nonfinite translation')
    else:
        raise ValueError('Nonfinite translation accepted')
    shifted = [list(x) for x in translations]
    shifted[0][0] += 10000
    try:
        positioned_mesh(node,data,shifted,box,room,palette_size)
    except ValueError as e:
        require('outside declared sprite bounds' in str(e),'Wrong placement failure')
        results.append('incorrect placement')
    else:
        raise ValueError('Incorrect placement accepted')
    return {'status':'pass','rejected_in_memory_mutations':results,'original_files_modified':False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test',action='store_true',help='Read/validate fixture and test malformed captured payloads without writing files')
    args = parser.parse_args()
    with open_asset(baseline.ASSET) as (reader,roots,source):
        data,images,context = read_scene(reader,roots,source)
    checks = self_test(context)
    if args.self_test:
        print(json.dumps({'checks':checks,'read_budget':data['read_budget'],'vertices':data['meshes'][0]['vertex_count'],
                          'triangles':len(data['meshes'][0]['triangles']),'files_written':0}))
        return
    out = HERE/'world_scene_examples'
    out.mkdir(exist_ok=True)
    files = []
    surfaces = {s['resource_id']:s for s in data['surfaces']}
    for name,w,h,rgba in images:
        p = out/name
        meshlib.png(p,w,h,rgba)
        validation = verify_png(p,w,h)
        surface = next(s for s in surfaces.values() if s['mipmaps'][0]['png'] == name)
        surface['mipmaps'][0].update(validation)
        require(validation['rgba_sha256'] == hashlib.sha256(rgba).hexdigest(),'PNG pixels differ from captured source expansion')
        files.append(p)
    for mesh in data['meshes']:
        p = out/mesh['obj']
        export_obj(mesh,p)
        files.append(p)
    data['validation'] = checks
    path = out/'decoded_world_scene.json'
    path.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n',encoding='utf-8')
    files.append(path)
    outputs = [{'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
    require(sum(p['bytes'] for p in outputs) <= OUTPUT_CAP,'Output budget exceeded')
    report = {k:v for k,v in data.items() if k not in ('meshes','materials','material_palettes','surfaces')}
    report.update({'vertices':sum(m['vertex_count'] for m in data['meshes']),
                   'triangles':sum(len(m['triangles']) for m in data['meshes']),
                   'strips':sum(m['primitive_count'] for m in data['meshes']),
                   'texture_count':len(data['surfaces']),'palette_id':data['material_palettes'][0]['dictionary_id'],
                   'bounds_min':data['meshes'][0]['bounds_min'],'bounds_max':data['meshes'][0]['bounds_max'],
                   'outputs':outputs,'output_bytes':sum(p['bytes'] for p in outputs)})
    (HERE/'world_scene_report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('vertices','triangles','strips','texture_count','read_budget','output_bytes','topology')}))


if __name__ == '__main__':
    main()
