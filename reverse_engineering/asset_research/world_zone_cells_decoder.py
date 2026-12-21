"""Export several LAVASTM zone-0 cells (render mesh, materials, surfaces and collision) through bounded, read-only ISO access.

Generalizes the sealed single-room decoders without modifying them: the same
ParseZoneRoom header rule (extended with the version-2 portal records read by
0x00854ff8), the same simple sub-sprite link rule, the same shared mesh,
material, surface and collision decoders, and the same pretranslation placement.
Cells are chosen by explicit room index; the default set is room 206 and its
populated horizontal grid neighbours. Original code is never executed.

Two explicitly opt-in flags (both default off; an export without them is unchanged):
  --allow-empty-collision  accept a version-2 format-3 collision buffer that is exactly its 20-byte header with
                           group/primitive/vertex counts 0 (an original empty buffer, see empty_collision); no EQCOLL1
                           file is written for such a cell.
  --allow-solid-fill       accept a used material whose first layer has surface id 0 and a clear wireframe bit as the
                           original untextured solid-fill material (see base_layer_kind) instead of requiring a surface.
Every other header or layer keeps the unchanged sealed-decoder rejection. --self-test runs the mutation checks.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from asset_archive import Cursor, open_asset
import mesh_decoder as meshlib
import world_fixture_decoder as baseline
import world_scene_decoder as scene
import world_collision_decoder as coll
from character_texture_decoder import verify_png

require = baseline.require
READ_CAP = 8 * 1024 * 1024
SKIP_UNSUPPORTED = False
VERTEX_CAP = 8000
DEFAULT_ROOMS = [206, 204, 220, 234, 232, 248]
# Opt-in acceptances (command-line flags); both default off so an export without the flags is unchanged.
ALLOW_EMPTY_COLLISION = False
ALLOW_SOLID_FILL = False
DEFAULT_FLAGS = (ALLOW_EMPTY_COLLISION, ALLOW_SOLID_FILL)
EMPTY_COLLISION_HEADER_SIZE = 20  # five i32: fmt, group_count, primitive_count, vertex_count, packing (ParseCollBuffer 0x008506d8, version 2)


def room_record(node, data, index):
    """Header (ParseZoneRoom 0x00854ff8) plus version-2 portal records; exact payload end required."""
    require(node.kind == 0x3240 and node.version == 2 and len(data) >= 44, 'Unsupported room record')
    sid, pid, flags, *fields = struct.unpack_from('<3I6f2i', data)
    box = fields[:6]
    require(all(math.isfinite(x) for x in box) and all(box[k] <= box[k + 3] for k in range(3)), 'Nonfinite or inverted room bounds')
    portal_count, portal_vertex_count = fields[6], fields[7]
    require(portal_count >= 0 and portal_vertex_count >= 0, 'Negative portal counts')
    offset = 44
    portals = []
    for _ in range(portal_count):
        count, destination = struct.unpack_from('<2i', data, offset)
        offset += 8
        require(0 <= count <= 64, 'Portal vertex count outside scope')
        vertices = [struct.unpack_from('<3f', data, offset + 12 * k) for k in range(count)]
        offset += 12 * count
        portals.append({'destination_room': destination, 'vertices': vertices})
    require(offset == len(data), 'Room payload does not end after the portal records')
    require(sum(len(p['vertices']) for p in portals) == portal_vertex_count, 'Portal vertex total differs from header')
    return {'index': index, 'object_offset': node.offset, 'sprite_id': sid, 'material_palette_id': pid, 'flags': flags,
            'bounds_min': list(box[:3]), 'bounds_max': list(box[3:]), 'portal_count': portal_count,
            'portal_vertex_count': portal_vertex_count, 'portals': portals}


def world_mesh(node, data, translations, sprite_box, room, palette_size):
    """Shared decoder plus placement; triangles are re-derived in world space so multi-group cells stay exact."""
    require(node.kind == 0x1200 and node.version == 2, 'Unsupported primitive')
    mesh = meshlib.decode_mesh(node, scene.PayloadReader(node, data))
    require(mesh['format'] == 4 and mesh['packing'] == [5, 10, 7], 'Cell requires format4 packing [5,10,7]')
    require(mesh['vertex_count'] <= VERTEX_CAP, 'Cell exceeded vertex cap')
    require(all(0 <= s['material'] < palette_size for s in mesh['strips']), 'Strip material outside referenced palette')
    c = Cursor(data)
    c.read('I7i')
    index = 0
    for strip in mesh['strips']:
        require(c.read('2i') == (strip['count'], strip['material']), 'Strip raw-field mismatch')
        for _ in range(strip['count']):
            packed, normal, color, group = c.read('5h'), c.read('3b'), c.read('4B'), c.read('h')
            v = mesh['vertices'][index]
            require(tuple(v['position']) == tuple(x / 32 for x in packed[:3]) and tuple(v['uv']) == tuple(x / 1024 for x in packed[3:])
                    and tuple(v['color']) == color and v['group'] == group and tuple(round(x * 127) for x in v['normal']) == normal,
                    'Packed field differs from shared mesh decoder')
            require(0 <= group < len(translations), 'Vertex group outside pretranslations')
            v.update({'packed_position': packed[:3], 'normal_raw': normal, 'normal': tuple(x / 128 for x in normal),
                      'position': tuple(packed[k] / 32 + translations[group][k] for k in range(3))})
            index += 1
    c.finish()
    points = [v['position'] for v in mesh['vertices']]
    require(baseline.within(points, sprite_box[:3], sprite_box[3:]), 'World vertex outside declared sprite bounds')
    # Some cells' sub-sprite geometry reaches past the room partition cell (the declared sprite box is the placement
    # authority); the excursion is recorded per cell rather than rejected, unlike the single-room fixture rule.
    outside_room = sum(1 for p in points if any(p[k] < room['bounds_min'][k] or p[k] > room['bounds_max'][k] for k in range(3)))
    triangles, degenerate = [], 0
    for strip in mesh['strips']:
        first, count = strip['first'], strip['count']
        for j in range(count - 2):
            face = (first + j + 1 - (j & 1), first + j + (j & 1), first + j + 2)
            p, q, r = (points[i] for i in face)
            u, v = [q[i] - p[i] for i in range(3)], [r[i] - p[i] for i in range(3)]
            cross = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
            if sum(x * x for x in cross) < 1e-16:
                degenerate += 1
                continue
            triangles.append({'indices': list(face), 'material': strip['material']})
    groups = sorted({v['group'] for v in mesh['vertices']})
    if len(groups) == 1:
        require([t['indices'] for t in triangles] == [list(t['indices']) for t in mesh['triangles']], 'Single-group triangles differ from shared decoder')
    mesh.update({'triangles': triangles, 'world_degenerate_triangles_skipped': degenerate, 'groups_used': groups, 'vertices_outside_room_bounds': outside_room,
                 'bounds_min': [min(p[k] for p in points) for k in range(3)], 'bounds_max': [max(p[k] for p in points) for k in range(3)],
                 'position_space': 'world', 'position_formula': 'packed_position / 32 + pretranslations[group]',
                 'normal_formula': 'normal_raw * 2^-7; no unit-length normalization', 'room_index': room['index'],
                 'subsprite_id': room['sprite_id'], 'material_palette_id': room['material_palette_id']})
    return mesh


def collision_records(collision, room):
    """EQCOLL1 records in original vertex/strip order (the sealed sphere_query reader layout)."""
    for v in collision['vertices']:
        require(all(math.isfinite(x) for x in v['position']), 'Nonfinite collision vertex')
    low, high = room['bounds_min'], room['bounds_max']
    outside = sum(1 for v in collision['vertices'] if any(v['position'][k] < low[k] - 0.5 or v['position'][k] > high[k] + 0.5 for k in range(3)))
    strips, triangles = [], []
    for p in collision['primitives']:
        strips.append((p['first'], p['count'], p['group_run_index'], p['group_key'], p['hit_tag_runtime_i16']))
    for si, p in enumerate(collision['primitives']):
        for j in range(p['count'] - 2):
            first = p['first']
            triangles.append((first + j + (j & 1), first + j + 1 - (j & 1), first + j + 2, si, p['hit_tag_runtime_i16']))
    require(len(triangles) == len(collision['triangles']), 'Triangle count differs from shared collision decoder')
    return strips, triangles, outside


def encode_eqc(room_index, collision, strips, triangles):
    out = bytearray(struct.pack('<8s6I', b'EQCOLL1\0', 1, room_index, len(collision['vertices']), len(strips), len(triangles), 0))
    for v in collision['vertices']:
        out += struct.pack('<3f', *v['position'])
    for s in strips:
        out += struct.pack('<3I2i', *s)
    for t in triangles:
        out += struct.pack('<4Ii', *t)
    return bytes(out)


def empty_collision(data):
    """Opt-in (ALLOW_EMPTY_COLLISION) acceptance of an EMPTY version-2 format-3 collision buffer: exactly the 20-byte
    header with group/primitive/vertex counts 0 and a packing exponent the sealed decoder would accept (0..30).
    Returns the collision record, or None so the caller falls through to the sealed decoder unchanged.

    Original acceptance path (decompiled SUPPORT instructions, synthetic base 0x00800000; decompiled/client_engine/decompiled.c):
      VIESFParse::ParseCollBuffer 0x008506d8 reads fmt (version > 1), group_count, primitive_count, vertex_count and
      packing (version >= 2), calls VICollBuffer::Init/Lock/SetPacking, enters the primitive loop only `if (0 < prims)`
      (line 331513) and branches `if (group_count == 0)` past EndPrimGroup (line 331678); no count is compared with a bound.
      VICollBuffer::Init 0x008a4bb0 stores the counts and calls CalcDataSize 0x008a5438, which for format 3 only computes
      groups*0x20 + prims*0x1c + verts*8 (lines 399959-399965; -1 only for an unknown format); Allocate 0x008a5508 returns 0
      (success) without allocating when that size is 0 (line 399996). CalcBVolumes 0x008a5038 (line 399839) and
      VICollide::CollideBufferPackVGF 0x008a6588 (line 401264) run their group loops only `if (0 < groups)`, so an empty
      buffer is a designed original case that collides with nothing.
    The sealed world_collision_decoder.decode_collision (line 57: 0 < group_count and 3 <= vertex_count) never modelled
    it and is not modified. The sealed EQCOLL1 reader (native_prototype/sphere_query/eqcoll_reader.hpp) requires
    nv >= 3, ns >= 1, nt >= 1, so no .eqc file is written for an empty cell.
    """
    if not ALLOW_EMPTY_COLLISION or len(data) != EMPTY_COLLISION_HEADER_SIZE:
        return None
    fmt, group_count, primitive_count, vertex_count, packing = struct.unpack('<5i', data)
    if (fmt, group_count, primitive_count, vertex_count) != (3, 0, 0, 0) or not 0 <= packing <= 30:
        return None
    return {'empty': True, 'input_format': 3, 'primitive_group_count': 0, 'primitive_count': 0, 'vertex_count': 0, 'triangle_count': 0,
            'position_packing_exponent': packing, 'payload_size': EMPTY_COLLISION_HEADER_SIZE, 'payload_sha256': hashlib.sha256(data).hexdigest(),
            'acceptance': 'opt-in --allow-empty-collision: ParseCollBuffer 0x008506d8 / VICollBuffer::CalcDataSize 0x008a5438 / Allocate 0x008a5508 accept 0/0/0'}


def decode_cell_collision(data, translations):
    """(empty_record, None) for an accepted empty buffer, else (None, sealed decode_collision result); rejections propagate."""
    record = empty_collision(data)
    if record is not None:
        return record, None
    return None, coll.decode_collision(data, translations)


def base_layer_kind(layer, label):
    """'textured' (a nonzero surface id that surface_for must resolve uniquely) or, opt-in (ALLOW_SOLID_FILL), 'solid_fill'.

    VIESFParse::ParseMaterial 0x00851810 (decompiled.c lines 332542-332553): a stored texture id of 0 skips
    VIDictionary::FindTyped and SetLayerTexture without failing; a nonzero id that is not found fails (LAB_00851b88),
    mirrored here by surface_for's unique-definition requirement. VIMaterial::Init 0x00818560 leaves the layer texture
    slot -1 (line 288646). Stored layer flags bit0 -> SetLayerFillType(layer, 1) 0x008189e0, which sets runtime layer bit
    0x20 (wireframe; line 288891). VIMaterial::ConstructDMAPacket 0x008190b8 (lines 289280-289289): runtime bit 0x20 clear
    and texture == -1 -> ConstructSolidFillPass 0x00819680 (untextured GS pass with the layer colour byte/255*255, alpha
    halved when blend != 0, the blend-mode ALPHA table; lines 289454-289509); bit 0x20 set -> ConstructWirePass.
    A zero-surface non-wireframe layer is therefore an original untextured solid-fill material; a zero-surface
    wireframe layer stays outside this decoder's scope.
    """
    if layer['surface_id']:
        return 'textured'
    require(ALLOW_SOLID_FILL, f'{label}: base layer without a surface')
    require(layer['flags'] & 1 == 0, f'{label}: wireframe fill layer without a surface is outside scope')
    return 'solid_fill'


def _set_flags(empty, solid):
    global ALLOW_EMPTY_COLLISION, ALLOW_SOLID_FILL
    ALLOW_EMPTY_COLLISION, ALLOW_SOLID_FILL = empty, solid


def self_test():
    """Mutation checks for the two opt-in branches (synthetic headers/layers plus the sealed room-199 fixture); restores the flags."""
    saved = (ALLOW_EMPTY_COLLISION, ALLOW_SOLID_FILL)
    require(DEFAULT_FLAGS == (False, False), 'Opt-in flags must default off')
    translations = [(0.0, 0.0, 0.0)]
    empty = struct.pack('<5i', 3, 0, 0, 0, 5)
    rejected = accepted = 0

    def must_fail(name, expected, call):
        nonlocal rejected
        try:
            call()
        except ValueError as error:
            require(any(x in str(error) for x in expected), f'Unexpected failure for {name}: {error}')
            rejected += 1
        else:
            raise ValueError(f'Malformed {name} accepted')
    try:
        _set_flags(False, False)
        must_fail('empty header with the flag off', ['Invalid collision group'], lambda: decode_cell_collision(empty, translations))
        must_fail('zero surface with the flag off', ['base layer without a surface'], lambda: base_layer_kind({'surface_id': 0, 'flags': 0}, 'test'))
        _set_flags(True, True)
        record, collision = decode_cell_collision(empty, translations)
        require(collision is None and record['empty'] and record['position_packing_exponent'] == 5 and record['triangle_count'] == 0
                and record['payload_sha256'] == hashlib.sha256(empty).hexdigest() and 'eqc' not in record, 'Empty header record differs')
        accepted += 1
        for name, header in [('groups only', (3, 1, 0, 0, 5)), ('primitives only', (3, 0, 1, 0, 5)), ('vertices only', (3, 0, 0, 3, 5)),
                             ('consistent nonzero counts', (3, 1, 1, 3, 5)), ('negative counts', (3, -1, -1, -3, 5))]:
            must_fail(f'20-byte payload with {name}', ['Collision layout', 'Invalid collision group'],
                      lambda h=header: decode_cell_collision(struct.pack('<5i', *h), translations))
        must_fail('empty header with packing 31', ['Invalid collision group'], lambda: decode_cell_collision(struct.pack('<5i', 3, 0, 0, 0, 31), translations))
        must_fail('empty header with packing -1', ['Invalid collision group'], lambda: decode_cell_collision(struct.pack('<5i', 3, 0, 0, 0, -1), translations))
        must_fail('empty header with format 2', ['Only collision input format'], lambda: decode_cell_collision(struct.pack('<5i', 2, 0, 0, 0, 5), translations))
        must_fail('empty header plus a trailing byte', ['Invalid collision group'], lambda: decode_cell_collision(empty + b'\0', translations))
        must_fail('truncated empty header', ['Truncated object'], lambda: decode_cell_collision(empty[:-1], translations))
        require(base_layer_kind({'surface_id': 0, 'flags': 0}, 'test') == 'solid_fill', 'Solid-fill layer rejected')
        require(base_layer_kind({'surface_id': 0, 'flags': 2}, 'test') == 'solid_fill', 'Solid-fill layer with the UV-set bit rejected')
        require(base_layer_kind({'surface_id': 0x0c3e3d52, 'flags': 0}, 'test') == 'textured', 'Textured layer misclassified')
        accepted += 3
        must_fail('zero surface with the wireframe bit', ['wireframe'], lambda: base_layer_kind({'surface_id': 0, 'flags': 1}, 'test'))
        must_fail('zero surface with wireframe and UV-set bits', ['wireframe'], lambda: base_layer_kind({'surface_id': 0, 'flags': 3}, 'test'))
        # The sealed room-199 fixture must still take the unchanged sealed path while the flag is on.
        report, raw = coll.read_fixture()
        record, collision = decode_cell_collision(raw, report['pretranslations'])
        require(record is None and collision['payload_sha256'] == report['collision']['payload_sha256'] and collision['vertex_count'] == 4
                and len(collision['triangles']) == 2, 'Sealed fixture path changed')
        accepted += 1
    finally:
        _set_flags(*saved)
    return {'passed': True, 'rejected_mutations': rejected, 'accepted_cases': accepted, 'flags_default_off': True, 'original_modified': False}


def read_cells(raw_reader, roots, source, rooms_wanted):
    require(raw_reader.size == baseline.SIZE and source['iso_byte_offset'] == baseline.ISO_OFFSET, 'Unexpected LAVASTM extent')
    reader = scene.BudgetReader(raw_reader, READ_CAP)
    nodes = {n.offset: n for root in roots for n in root.walk()}
    payload_records = []
    def payload(node, cap=256 * 1024):
        data = node.payload(reader, maximum=cap)
        payload_records.append({'object_offset': node.offset, 'payload_offset': node.payload_offset, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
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
        require(nodes[z].kind == 0x3000 and nodes[b].kind == 0x3200 and nodes[b].parent is nodes[z] and nodes[b].end - b == size, 'Invalid zone proxy link')
        proxies.append({'zone_offset': z, 'base_offset': b, 'base_size': size, 'position_metadata': values[:3], 'bounds_min': values[3:6], 'bounds_max': values[6:]})
    c.finish()
    zone, zone_base = nodes[proxies[0]['zone_offset']], nodes[proxies[0]['base_offset']]
    resources, room_array = scene.only(zone, 0x3100), scene.only(zone_base, 0x3230)
    translations_node = scene.only(zone_base, 0x3250)
    trans_data = payload(translations_node)
    require(hashlib.sha256(trans_data).hexdigest() == baseline.HASHES[translations_node.offset], 'Baseline translations changed')
    c = Cursor(trans_data)
    count = c.read('i')
    require(0 < count <= 64 and len(trans_data) == 4 + 12 * count, 'Invalid translation count')
    translations = [c.read('3f') for _ in range(count)]
    c.finish()
    simple = defaultdict(list)
    for sub in resources.children:
        if sub.kind != 0x2310:
            continue
        headers = [n for n in sub.children if n.kind == 0x2311]
        prims = [n for n in sub.children if n.kind == 0x1200]
        colls = [n for n in sub.children if n.kind == 0x4200]
        if len(headers) != 1 or len(prims) != 1 or headers[0].version != 0 or headers[0].payload_size != 32:
            continue
        hd = headers[0].payload(reader)
        ident, pid, *box = struct.unpack('<2I6f', hd)
        p = prims[0]
        if p.version == 2 and p.payload_size >= 32:
            ph = struct.unpack('<I7i', reader.read(p.payload_offset, 32))
            simple[ident].append((sub, headers[0], p, colls, pid, box, ph))
    palettes, surfaces_by_palette, images = {}, {}, []
    def palette_for(pid):
        if pid in palettes:
            return palettes[pid]
        matches = []
        for p in resources.children:
            if p.kind != 0x1110:
                continue
            h = scene.only(p, 0x1111)
            require(h.payload_size == 4, 'Unsupported palette header')
            if struct.unpack('<I', h.payload(reader))[0] == pid:
                matches.append(p)
        require(len(matches) == 1, 'Palette definition is not unique inside zone resources')
        palette = matches[0]
        payload(scene.only(palette, 0x1111))
        materials = []
        for i, n in enumerate(scene.only(palette, 0x1101).children):
            require(n.kind == 0x1100 and n.version == 3, 'Unsupported material object')
            data = payload(n, 4096)
            material = meshlib.decode_material(n, scene.PayloadReader(n, data))
            material.update({'palette_id': pid, 'palette_index': i})
            materials.append(material)
        surface_nodes = defaultdict(list)
        for n in scene.only(palette, 0x1001).children:
            require(n.kind == 0x1000 and n.payload_size >= 24, 'Unexpected surface object')
            surface_nodes[struct.unpack('<I', reader.read(n.payload_offset, 4))[0]].append(n)
        palettes[pid] = {'dictionary_id': pid, 'object_offset': palette.offset, 'materials': materials, 'surface_nodes': surface_nodes}
        surfaces_by_palette[pid] = {}
        return palettes[pid]
    def surface_for(pid, ident):
        store = surfaces_by_palette[pid]
        if ident in store:
            return store[ident]
        nodes_for = palettes[pid]['surface_nodes'][ident]
        require(len(nodes_for) == 1, 'Used surface not uniquely defined in referenced palette')
        n = nodes_for[0]
        require(n.version == 0, 'Unsupported source surface version')
        data = payload(n, 256 * 1024)
        _, w, h, fmt, count = struct.unpack_from('<I4i', data)
        require(fmt == 1 and 0 < w <= 512 and 0 < h <= 512 and 0 < count <= 10, 'Surface exceeded indexed8 scope')
        captured = []
        original_png = meshlib.png
        try:
            meshlib.png = lambda path, w, h, rgba: captured.append((path.name, w, h, rgba))
            surface = meshlib.decode_surface(n, scene.PayloadReader(n, data), Path('.'))
        finally:
            meshlib.png = original_png
        require(len(captured) == count, 'Decoded mip count differs')
        filename, w, h, rgba = captured[0]
        filename = f'cell_texture_{pid:08x}_{ident:08x}_mip0.png'
        images.append((filename, w, h, rgba))
        for level in surface['mipmaps']:
            level['exported'] = level['level'] == 0
            if level['exported']:
                level['png'] = filename
            else:
                level.pop('png', None)
        surface.update({'palette_id': pid, 'source_mip_count': count, 'payload_sha256': hashlib.sha256(data).hexdigest()})
        store[ident] = surface
        return surface
    cells, excluded = [], []
    for index in rooms_wanted:
      try:
        node = room_array.children[index]
        room = room_record(node, payload(node, 65536), index)
        matches = simple.get(room['sprite_id'], [])
        require(len(matches) == 1, f'Room {index}: sub-sprite link is not a unique simple link')
        sub, header, prim, colls, pid, box, ph = matches[0]
        require(pid == room['material_palette_id'] and ph[1] == 4 and 3 <= ph[4] <= VERTEX_CAP, f'Room {index}: primitive outside scope')
        require(len(colls) == 1 and colls[0].version == 2, f'Room {index}: collision sibling is not unique')
        require(sub.children == [header, prim, colls[0]] and colls[0].end == sub.end, f'Room {index}: sub-sprite children layout differs')
        palette = palette_for(pid)
        payload(header)
        mesh = world_mesh(prim, payload(prim, 1024 * 1024), translations, box, room, len(palette['materials']))
        used = sorted({t['material'] for t in mesh['triangles']})
        surface_ids, solid_fill, cell_limits = [], [], []
        for i in used:
            material = palette['materials'][i]
            layer = material['layers'][0]
            kind = base_layer_kind(layer, f'Room {index}')
            # Static repeat scope is recorded per material, not required: scrolling or non-repeat base layers are exported with their rates/modes so a renderer can label what it omits.
            material['static_repeat_scope'] = layer['wrap_mode'] == 0 and tuple(layer['uv_rate']) == (0.0, 0.0)
            if kind == 'solid_fill':
                # Colour, blend, wrap and emissive stay as decoded; there is no surface to export (the stored id 0 is kept in surface_ids).
                material['solid_fill'] = True
                material['solid_fill_source'] = ('ParseMaterial 0x00851810 skips SetLayerTexture for id 0; VIMaterial::Init 0x00818560 texture -1; '
                                                 'ConstructDMAPacket 0x008190b8 routes texture -1 with runtime bit 0x20 clear to ConstructSolidFillPass 0x00819680 '
                                                 '(colour byte/255*255, alpha halved when blend != 0)')
                solid_fill.append(i)
                surface_ids.append(0)
            else:
                material['solid_fill'] = False
                surface_for(pid, layer['surface_id'])
                surface_ids.append(layer['surface_id'])
        if solid_fill:
            cell_limits.append(f'Solid-fill base layer on material index(es) {solid_fill} accepted by --allow-solid-fill: untextured colour pass '
                               '(ConstructSolidFillPass 0x00819680); no surface exported for it.')
        coll_node = colls[0]
        coll_data = payload(coll_node, 65536)
        # Every cell pins its collision payload (object/payload offsets, size, sha256) whether or not the buffer is empty.
        collision_record = {'object_offset': coll_node.offset, 'payload_offset': coll_node.payload_offset, 'payload_size': len(coll_data),
                            'payload_sha256': hashlib.sha256(coll_data).hexdigest()}
        empty, collision = decode_cell_collision(coll_data, translations)
        if empty is not None:
            collision_record.update(empty)  # no eqc: the sealed EQCOLL1 reader requires nv >= 3, ns >= 1, nt >= 1
            eqc = None
            cell_limits.append('Empty collision buffer (0 groups/0 primitives/0 vertices) accepted by --allow-empty-collision; no EQCOLL1 written, '
                               'the cell has no collision triangles (original: CollideBufferPackVGF 0x008a6588 iterates no groups).')
        else:
            strips, triangles, outside = collision_records(collision, room)
            require(outside == 0, f'Room {index}: collision vertices outside room bounds')
            eqc = encode_eqc(index, collision, strips, triangles)
            collision_record.update({'empty': False, 'input_format': collision['input_format'], 'primitive_group_count': collision['primitive_group_count'],
                                     'vertex_count': collision['vertex_count'], 'primitive_count': collision['primitive_count'], 'triangle_count': len(triangles),
                                     'position_packing_exponent': collision['position_packing_exponent'],
                                     'eqc': f'lavastm_room{index}.eqc', 'eqc_sha256': hashlib.sha256(eqc).hexdigest(), 'eqc_bytes': len(eqc)})
        cells.append({'room': room, 'subsprite_object_offset': sub.offset, 'sprite_bounds': list(box), 'mesh': mesh, 'used_material_indices': used,
                      'surface_ids': surface_ids, 'solid_fill_material_indices': solid_fill, 'limits': cell_limits, 'collision': collision_record, 'eqc_bytes': eqc})
      except ValueError as error:
        # With --skip-unsupported a cell outside the shared decoders' bounded scope is recorded and left out (never partially packaged).
        if not SKIP_UNSUPPORTED:
            raise
        excluded.append({'room_index': index, 'reason': str(error)})
    empty_cells = [c['room']['index'] for c in cells if c['collision']['empty']]
    solid_cells = [c['room']['index'] for c in cells if c['solid_fill_material_indices']]
    limits = ['Explicitly selected zone-0 cells; not a full zone, streaming, portal visibility, actors, lighting or GS material emulation.',
              'Multi-group cells re-derive strip triangles in world space (degenerate triangles skipped after placement).',
              'Collision records keep original vertex/strip order and runtime i16 tags; no hit-tag semantics are asserted.']
    if ALLOW_EMPTY_COLLISION:
        limits.append(f'--allow-empty-collision: {len(empty_cells)} cell(s) {empty_cells} carry an original empty collision buffer '
                      '(collision.empty true, no EQCOLL1 file, zero collision triangles); consumers must not expect an eqc for them.')
    if ALLOW_SOLID_FILL:
        limits.append(f'--allow-solid-fill: {len(solid_cells)} cell(s) {solid_cells} use an untextured solid-fill base layer (surface id 0, material '
                      'solid_fill true); a renderer must draw it as a colour pass (ConstructSolidFillPass 0x00819680 colour byte/255*255), not a texture.')
    data = {'schema': 'eqoa-world-zone-cells-1', 'source': source,
            'opt_in': {'allow_empty_collision': ALLOW_EMPTY_COLLISION, 'allow_solid_fill': ALLOW_SOLID_FILL,
                       'empty_collision_cells': empty_cells, 'solid_fill_cells': solid_cells},
            'source_payloads': payload_records, 'selected_zone': 0, 'excluded_cells': excluded,
            'world_zone_proxies': proxies, 'pretranslations': translations, 'rooms': [c['room'] for c in cells],
            'cells': [{k: v for k, v in c.items() if k not in ('mesh', 'eqc_bytes')} for c in cells],
            'meshes': [c['mesh'] for c in cells],
            'material_palettes': [{'dictionary_id': p['dictionary_id'], 'object_offset': p['object_offset'], 'materials': p['materials']} for p in palettes.values()],
            'surfaces': [s for pid in surfaces_by_palette for s in surfaces_by_palette[pid].values()],
            'read_budget': {'maximum_bytes': READ_CAP, 'bytes_read': reader.bytes_read, 'archive_extracted': False},
            'source_functions': {'ParseZoneRoom': '0x00854ff8', 'ParseZonePreTranslations': '0x00854df8', 'ParsePrimBuffer': '0x0084e3b8',
                                 'ParseSimpleSubSpriteObj': '0x00859880', 'ParseCollBuffer': '0x008506d8', 'ParseMaterialPalObj': '0x00851598',
                                 'ParseMaterial': '0x00851810', 'ParseSurfaceObj': '0x00851178',
                                 'VICollBuffer_Init': '0x008a4bb0', 'VICollBuffer_CalcDataSize': '0x008a5438', 'VICollBuffer_Allocate': '0x008a5508',
                                 'VICollBuffer_CalcBVolumes': '0x008a5038', 'CollideBufferPackVGF_sphere': '0x008a6588',
                                 'VIMaterial_Init': '0x00818560', 'SetLayerFillType': '0x008189e0', 'VIMaterial_ConstructDMAPacket': '0x008190b8',
                                 'ConstructSolidFillPass': '0x00819680'},
            'limits': limits,
            'decoder_hashes': {p: hashlib.sha256((HERE / p).read_bytes()).hexdigest() for p in
                               ('world_zone_cells_decoder.py', 'world_scene_decoder.py', 'world_collision_decoder.py', 'mesh_decoder.py', 'asset_archive.py')}}
    return data, images, [(c['collision']['eqc'], c['eqc_bytes']) for c in cells if c['eqc_bytes'] is not None]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rooms', type=int, nargs='+', default=DEFAULT_ROOMS)
    parser.add_argument('--out', type=Path, default=HERE / 'world_zone_cells_examples')
    parser.add_argument('--read-cap-mib', type=int, default=8, help='sparse read budget for larger cell sets')
    parser.add_argument('--skip-unsupported', action='store_true', help='record and leave out cells outside the bounded decoder scope instead of failing')
    parser.add_argument('--allow-empty-collision', action='store_true',
                        help='opt in: accept original empty (0 groups/0 primitives/0 vertices) version-2 format-3 collision buffers; no EQCOLL1 is written for them')
    parser.add_argument('--allow-solid-fill', action='store_true',
                        help='opt in: accept used materials whose first layer has surface id 0 and a clear wireframe bit as original solid-fill materials')
    parser.add_argument('--self-test', action='store_true', help='run the opt-in mutation checks and exit without exporting')
    args = parser.parse_args()
    global READ_CAP, SKIP_UNSUPPORTED
    require(1 <= args.read_cap_mib <= 64, 'Read cap outside scope')
    READ_CAP = args.read_cap_mib * 1024 * 1024
    SKIP_UNSUPPORTED = args.skip_unsupported
    _set_flags(args.allow_empty_collision, args.allow_solid_fill)
    if args.self_test:
        print(json.dumps(self_test()))
        return
    self_test_result = self_test()
    with open_asset(baseline.ASSET) as (reader, roots, source):
        data, images, eqcs = read_cells(reader, roots, source, args.rooms)
    out = args.out
    try:
        out_display = out.resolve().relative_to(HERE).as_posix()
    except ValueError:
        out_display = str(out)
    command = (f'python world_zone_cells_decoder.py --rooms {" ".join(map(str, args.rooms))} --out {out_display} --read-cap-mib {args.read_cap_mib}'
               + (' --skip-unsupported' if args.skip_unsupported else '') + (' --allow-empty-collision' if args.allow_empty_collision else '')
               + (' --allow-solid-fill' if args.allow_solid_fill else ''))
    arguments = {'rooms': args.rooms, 'out': out_display, 'read_cap_mib': args.read_cap_mib, 'skip_unsupported': args.skip_unsupported,
                 'allow_empty_collision': args.allow_empty_collision, 'allow_solid_fill': args.allow_solid_fill, 'command': command}
    data = {'schema': data['schema'], 'arguments': arguments, 'validation': self_test_result, **{k: v for k, v in data.items() if k != 'schema'}}
    out.mkdir(exist_ok=True)
    files = []
    for name, w, h, rgba in images:
        p = out / name
        meshlib.png(p, w, h, rgba)
        validation = verify_png(p, w, h)
        files.append({'file': name, 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'png_validation': validation})
    for name, blob in eqcs:
        (out / name).write_bytes(blob)
        files.append({'file': name, 'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest()})
    data['files'] = files
    doc = out / 'decoded_zone_cells.json'
    doc.write_text(json.dumps(data, indent=1, allow_nan=False), encoding='utf-8')
    summary = {'rooms': args.rooms, 'vertices': [m['vertex_count'] for m in data['meshes']], 'triangles': [len(m['triangles']) for m in data['meshes']],
               'collision_triangles': [c['collision']['triangle_count'] for c in data['cells']], 'surfaces': len(data['surfaces']),
               'palettes': [p['dictionary_id'] for p in data['material_palettes']], 'bytes_read': data['read_budget']['bytes_read'],
               'cells': len(data['cells']), 'excluded_cells': [e['room_index'] for e in data['excluded_cells']],
               'render_triangles_total': sum(len(m['triangles']) for m in data['meshes']),
               'collision_triangles_total': sum(c['collision']['triangle_count'] for c in data['cells']),
               'empty_collision_cells': data['opt_in']['empty_collision_cells'], 'solid_fill_cells': data['opt_in']['solid_fill_cells'],
               'validation': self_test_result, 'json_bytes': doc.stat().st_size, 'json_sha256': hashlib.sha256(doc.read_bytes()).hexdigest()}
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
