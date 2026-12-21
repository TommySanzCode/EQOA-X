"""Independent static room206 segment integration audit. No Xbox code execution.

Reads prior pinned source evidence, independently expands EQCOLL1, matches final
XBE data and COFF text, and checks only new collision integration/preservation.
Does not run exporters, builds, historical audits or host executables.
"""
from pathlib import Path
from collections import Counter
import hashlib
import json
import struct
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from inspect_xbe import source_definitions, inspect_bytes
from audit_animation import locate_array


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def digest(path):
    return sha(Path(path).read_bytes())


def source_data():
    path = ROOT/'asset_research/world_scene_collision_examples/decoded_collision.json'
    require(digest(path) == '66d5cc5385bf7ef2ed79481b56745b9d4bfa1cbd2db1c71ef223334f932ed958', 'Collision source JSON pin')
    doc = load(path)
    audit_path = ROOT/'asset_research/world_scene_collision_independent_audit.json'
    audit = load(audit_path)
    require(audit['status'] == 'pass' and audit['collision_json_sha256'] == digest(path)
            and audit['collision_payload_sha256'] == doc['collision']['payload_sha256']
            and audit['exact_source_order_triangles'] == 1096 and audit['maximum_plane_component_error'] == 0,
            'Upstream raw-ISO/JSON independent evidence does not match')
    c = doc['collision']; vertices = c['vertices']; strips = c['primitives']; triangles = c['triangles']
    require((len(vertices), len(strips), len(triangles)) == (1588, 246, 1096), 'Source counts')
    input_bytes = bytearray(struct.pack('<8s6I', b'EQCOLL1\0', 1, 206, 1588, 246, 1096, 0))
    for v in vertices:
        require(v['position'] == [v['packed_position'][k]/32 + doc['pretranslations'][v['group']][k]
                                  for k in range(3)], 'Packed/local/world position relationship')
        input_bytes += struct.pack('<3f', *v['position'])
    for strip in strips:
        input_bytes += struct.pack('<3I2i', strip['first'], strip['count'], strip['group_run_index'],
                                   strip['group_key'], strip['hit_tag_runtime_i16'])
    expanded = bytearray()
    for ordinal, t in enumerate(triangles):
        si = t['primitive_index']; s = strips[si]; indices = t['indices']
        require(0 <= si < len(strips) and all(s['first'] <= i < s['first']+s['count'] for i in indices), 'Triangle bounds')
        require(t['hit_tag'] == s['hit_tag_runtime_i16'], 'Source tag differs from strip')
        input_bytes += struct.pack('<4Ii', *indices, si, t['hit_tag'])
        expanded += struct.pack('<9fh2xII', *(x for i in indices for x in vertices[i]['position']), t['hit_tag'], ordinal, si)
    source_input = HERE.parent/'collision_query/inputs/room206.eqc'
    require(bytes(input_bytes) == source_input.read_bytes() == (HERE/'collision_data/room206.eqc').read_bytes(), 'EQCOLL1 differs from source JSON')
    require(sha(input_bytes) == '6d1ed8d1d0afc38d3188f6af75960b8b8f692b9e5492e94ab0f8f7dff71870fe', 'Input pin')
    require(bytes(expanded) == (HERE/'generated_blobs/collision.triangles.bin').read_bytes(), 'Generated triangle record differs')
    helper = HERE.parent/'collision_query/segment.hpp'
    require(helper.read_bytes() == (HERE/'collision_segment.hpp').read_bytes()
            and digest(helper) == 'c3753063874163c490ee4cacdac0712d5b4f4ee54fa2821b8c3a6a78fe8e3f8a', 'Helper is not exact checked version')
    probe_report_path = HERE.parent/'collision_query/room206_probes.json'
    pd = load(probe_report_path); cells = {(p['ix'], p['iz']): p for p in pd['probes']}
    require(pd['grid'] == 21 and pd['provenance']['input_sha256'] == sha(input_bytes), 'Probe grid source identity')
    values = []
    for cell in ((1, 0), (10, 10), (0, 0)):
        p = cells[cell]
        for a, b in ((pd['top'], pd['bottom']), (pd['bottom'], pd['top'])):
            values.append([p['x'], a, p['z'], p['x'], b, p['z']])
    values += [[5434.5, 48, 5294.5]*2, [5600, 100, 5400, 5600, 0, 5400]]
    probes = b''.join(struct.pack('<6f', *v) for v in values)
    require(probes == (HERE/'generated_blobs/collision.probes.bin').read_bytes(), 'Probe bytes differ from independent selection')
    provenance = load(HERE/'collision_data/provenance.json')
    require(probes == b''.join(struct.pack('<6f', *(p['start']+p['end'])) for p in provenance['probes']), 'Probe metadata mismatch')
    return bytes(expanded), probes, {'source_json_sha256': digest(path), 'upstream_raw_audit_sha256': digest(audit_path),
        'raw_payload_sha256': c['payload_sha256'], 'upstream_iso_bytes_read': audit['iso_bytes_read'],
        'iso_bytes_read_this_audit': 0, 'vertices': 1588, 'strips': 246, 'triangles': 1096,
        'independent_eqcoll1_reconstruction_sha256': sha(input_bytes), 'triangle_layout': '9f,h,2 zero padding,I,I = 48 bytes',
        'source_order_preserved': True, 'world_positions_preserved': True,
        'tags': dict(Counter(t['hit_tag'] for t in triangles)), 'source_helper_sha256': digest(helper),
        'source_probe_report_sha256': digest(probe_report_path), 'probe_records': provenance['probes']}


def coff(path):
    data = Path(path).read_bytes()
    machine, count, _, symbols_at, n, opt, _ = struct.unpack_from('<HHIIIHH', data)
    require(machine == 0x14c and opt == 0 and 0 < count < 100, 'COFF profile')
    strings = symbols_at + 18*n; string_bytes = struct.unpack_from('<I', data, strings)[0]
    require(strings+string_bytes <= len(data), 'COFF string bound')
    symbols = {}; i = 0
    while i < n:
        at = symbols_at+18*i; name = data[at:at+8]
        if name[:4] == bytes(4):
            start = strings+struct.unpack('<I', name[4:])[0]
            require(strings+4 <= start < strings+string_bytes, 'COFF name bound')
            name = data[start:data.index(b'\0', start, strings+string_bytes)]
        else:
            name = name.split(b'\0')[0]
        value, section, typ, storage, aux = struct.unpack_from('<IhHBB', data, at+8)
        symbols[i] = {'name': name.decode('ascii'), 'value': value, 'section': section, 'type': typ}
        i += 1+aux
    sections = {}
    for i in range(1, count+1):
        at = 20+40*(i-1); name = data[at:at+8].split(b'\0')[0].decode('ascii')
        _, _, size, raw, reloc, _, nr, _, flags = struct.unpack_from('<IIIIIIHHI', data, at+8)
        require((not raw or raw+size <= len(data)) and (not nr or reloc+10*nr <= len(data)), 'COFF section bound')
        fixups = []
        for j in range(nr):
            pos, sym, typ = struct.unpack_from('<IIH', data, reloc+10*j)
            require(pos+4 <= size and sym in symbols and typ in (6, 20), 'COFF relocation profile')
            fixups.append({'offset': pos, 'symbol': symbols[sym], 'type': typ,
                           'addend': struct.unpack_from('<I', data, raw+pos)[0]})
        sections[i] = {'name': name, 'size': size, 'raw': raw, 'flags': flags, 'fixups': fixups,
                       'body': data[raw:raw+size] if raw else b''}
    return {'path': str(path), 'sha256': sha(data), 'sections': sections, 'symbols': symbols}


def match_text(obj, xbe, mapped):
    found = {}
    for number, section in obj['sections'].items():
        if section['name'] != '.text' or not section['size']:
            continue
        body = section['body']; mask = bytearray(b'\1'*len(body))
        for f in section['fixups']:
            mask[f['offset']:f['offset']+4] = bytes(4)
        runs = []; i = 0
        while i < len(mask):
            if not mask[i]: i += 1; continue
            j = i
            while j < len(mask) and mask[j]: j += 1
            runs.append((i, j)); i = j
        a, b = max(runs, key=lambda r: r[1]-r[0]); at = 0; matches = []
        while True:
            at = xbe.find(body[a:b], at)
            if at < 0: break
            off = at-a; at += 1
            if off >= 0 and off+len(body) <= len(xbe) and all(not mask[k] or body[k] == xbe[off+k] for k in range(len(body))):
                matches.append(off)
        require(len(matches) == 1, f'Unique compiled text match {obj["path"]} section {number}')
        off = matches[0]
        s = next((s for s in mapped if s['executable'] and s['raw_offset'] <= off and off+len(body) <= s['raw_end']), None)
        require(s is not None, 'Compiled text not wholly executable')
        found[number] = {'coff_section': number, 'file_offset': off, 'virtual_address': s['virtual_address']+off-s['raw_offset'],
                         'bytes': len(body), 'nonrelocated_bytes_compared': sum(mask), 'relocation_count': len(section['fixups'])}
    return found


def mapped_raw(xbe, mapped, address, size):
    s = next((s for s in mapped if s['virtual_address'] <= address and address+size <= s['virtual_address']+s['raw_size']), None)
    require(s is not None, 'Address is not file backed')
    at = s['raw_offset']+address-s['virtual_address']
    return xbe[at:at+size]


def linkage(obj, matches, xbe, mapped, known, record_all=False):
    rows = []; targets = {}
    for section_number, located in matches.items():
        for f in obj['sections'][section_number]['fixups']:
            at = located['file_offset']+f['offset']; va = located['virtual_address']+f['offset']
            word = struct.unpack_from('<I', xbe, at)[0]
            base = (word-f['addend']) & 0xffffffff if f['type'] == 6 else (va+4+word-f['addend']) & 0xffffffff
            symbol = f['symbol']; name = symbol['name']; checked = None
            if name in known:
                require(base == known[name], 'Linked symbol differs: '+name); checked = 'known symbol'
            elif symbol['section'] in matches:
                require(base == matches[symbol['section']]['virtual_address']+symbol['value'], 'Internal compiled call differs')
                checked = 'matched compiled section'
            elif name.startswith('__real@'):
                bits = name.split('@')[1]; size = len(bits)//2
                require(size in (4, 8), 'Unexpected scalar constant size')
                expected = int(bits, 16).to_bytes(size, 'little')
                require(mapped_raw(xbe, mapped, base, size) == expected, 'Compiled float constant differs')
                checked = 'exact scalar bits'
            elif f['type'] == 20:
                require(any(s['executable'] and s['virtual_address'] <= base < s['virtual_address']+s['raw_size'] for s in mapped), 'External call not executable')
                checked = 'executable target; library semantics not audited'
            targets.setdefault(name, set()).add(base)
            if record_all or name in known or 'collision' in name:
                rows.append({'coff_section': section_number, 'offset': f['offset'], 'symbol': name, 'type': f['type'],
                             'coff_addend': f['addend'], 'linked_symbol_address': base, 'checked': checked})
    require(all(len(x) == 1 for x in targets.values()), 'Inconsistent linked symbol bases')
    return rows, {k: next(iter(v)) for k, v in targets.items()}


def preservation(xbe, mapped):
    baseline = HERE/'baseline_world'; manifest = load(baseline/'baseline_manifest.json'); cp = load(baseline/'world_checkpoint.json')
    require(len(manifest['files']) == 94 and len(cp['files']) == 93 and manifest['xbe_bytes'] == 1277952
            and manifest['xbe_sha256'] == 'a2445f61ef1d6bc52eb41d022e92aea47b963e64c3f25bbc5007b14eaecb4376', 'World baseline identity')
    for item in manifest['files']:
        p = baseline/item['path']; require(p.resolve().is_relative_to(baseline.resolve()), 'Baseline path escape')
        require(p.stat().st_size == item['bytes'] and digest(p) == item['sha256'], 'Changed snapshot file '+item['path'])
    for item in cp['files']:
        require(digest(baseline/item['path']) == item['sha256'], 'Checkpoint pin differs '+item['path'])
    retained = []
    names = ['meshes.h', 'skin_data.h', 'skin_math.h', 'textures.h', 'world.h', 'texture.h',
             'vs.vs.cg', 'ps.ps.cg', 'base.ps.cg', 'vs.inl', 'ps.inl', 'base.inl']
    for name in names:
        require((HERE/name).read_bytes() == (baseline/name).read_bytes(), 'Changed render/skin input '+name)
    for old in sorted((baseline/'generated_blobs').glob('*.bin')):
        current = HERE/'generated_blobs'/old.name
        require(old.read_bytes() == current.read_bytes(), 'Changed prior generated array '+old.name)
        retained.append(locate_array(xbe, mapped, old.read_bytes(), old.name))
    old_source = (baseline/'main.c').read_text(encoding='utf-8'); source = (HERE/'main.c').read_text(encoding='utf-8')
    reverse = source.replace('#include "collision_bridge.h"\nstatic EqoaCollisionResult collision_results[EQOA_COLLISION_FIXED_PROBES];\nstatic unsigned collision_probe_count;\n', '')
    begin = reverse.index('        if (selected_mesh==2) {\n            pb_print("Palette %08X / fixed segment probes')
    end = reverse.index('        pb_print(selected_mesh!=0', begin)
    reverse = reverse[:begin]+'        if (selected_mesh==2) pb_print("Palette %08X / static room / no collision\\n",EQOA_WORLD_PALETTE_ID);\n'+reverse[end:]
    reverse = reverse.replace('    if (selected_mesh==2 && !collision_probe_count)\n        collision_probe_count=eqoa_collision_run_fixed(collision_results,EQOA_COLLISION_FIXED_PROBES);\n', '')
    require(reverse == old_source, 'Main has changes beyond three reviewed collision additions')
    return {'snapshot_files': 94, 'checkpoint_pins': 93, 'snapshot_file_bytes': sum(x['bytes'] for x in manifest['files']),
            'snapshot_manifest_sha256': digest(baseline/'baseline_manifest.json'), 'old_xbe_sha256': manifest['xbe_sha256'],
            'retained_source_files': names, 'retained_blob_locations': retained, 'main_changes_exactly_three_reviewed_additions': True}


def audit():
    triangles, probes, reference = source_data()
    xbe = (HERE/'bin/default.xbe').read_bytes(); build = load(HERE/'build.json')
    require(build['exit_code'] == 0 and build['xbe']['sha256'] == sha(xbe) and build['xbe']['bytes'] == len(xbe), 'Build/XBE identity')
    for path, value in build['source_sha256'].items(): require(digest(HERE/path) == value, 'Build input changed '+path)
    structure = inspect_bytes(xbe, source_definitions(ROOT/'vendor/nxdk')); mapped = structure['sections']
    tri = locate_array(xbe, mapped, triangles, 'source_order_collision_triangles')
    probe = locate_array(xbe, mapped, probes, 'fixed_probes')
    require(not next(s for s in mapped if s['name'] == tri['section'])['writable'], 'Collision geometry not constant')
    require(probe['virtual_address'] == tri['virtual_address']+52608, 'COFF combined triangle/probe section relation')
    bridge = coff(HERE/'collision_bridge.obj'); main = coff(HERE/'main.obj')
    bt = match_text(bridge, xbe, mapped); mt = match_text(main, xbe, mapped)
    known = {'_eqoa_collision_triangles': tri['virtual_address'], '_eqoa_collision_probes': probe['virtual_address']}
    bridge_rows, bridge_targets = linkage(bridge, bt, xbe, mapped, known, True)
    run_symbol = next(s for s in bridge['symbols'].values() if s['name'] == '_eqoa_collision_run_fixed')
    run = bt[run_symbol['section']]['virtual_address']+run_symbol['value']
    main_rows, main_targets = linkage(main, mt, xbe, mapped, {'_eqoa_collision_run_fixed': run})
    memory = {}
    for name, size in [('_collision_results', 416), ('_collision_probe_count', 4)]:
        address = main_targets[name]
        s = next((s for s in mapped if s['writable'] and s['virtual_address'] <= address and address+size <= s['virtual_end']), None)
        require(s is not None, 'Result/cache extent not writable')
        # These globals are in zero-initialized tail memory, beyond raw .data.
        require(address >= s['virtual_address']+s['raw_size'], 'Expected zero-tail cache allocation')
        memory[name] = {'virtual_address': address, 'bytes': size, 'section': s['name'], 'zero_initialized_virtual_tail': True}
    require(memory['_collision_results']['virtual_address'] == memory['_collision_probe_count']['virtual_address']+4, 'Cache layout mismatch')
    body = bridge['sections'][run_symbol['section']]['body']
    # Pinned instructions from the independently read objdump listing. The text
    # matcher verifies these bytes survive linking, apart from relocation fields.
    checks = {0xdf: '837c246808', 0xf4: 'bf40ffffff', 0x1a3: '83c63483c7180f8551ffffff', 0x1af: 'b808000000',
              0xa7: '0fbf442448', 0xac: '894628', 0xb3: '89462c', 0xba: '894630'}
    for off, hx in checks.items(): require(body[off:off+len(bytes.fromhex(hx))] == bytes.fromhex(hx), 'Compiled ABI/loop opcode changed')
    loop_displacements = sorted(f['coff_addend'] for f in bridge_rows if f['symbol'] == '_eqoa_collision_probes' and f['coff_addend'])
    require(loop_displacements == [192, 196, 200, 204, 208, 212], 'Compiled probe load offsets')
    load_offsets = sorted(i+d for i in range(-192, 0, 24) for d in loop_displacements)
    require(load_offsets == list(range(0, 192, 4)), 'Compiled probe loop does not read exactly all six floats in eight records')
    external = sorted({f['symbol'] for f in bridge_rows if f['checked'] == 'executable target; library semantics not audited'})
    require(external == ['___fpclassifyf', '_fabsf', '_sqrtf'], 'Unexpected bridge/helper runtime dependency')
    preserved = preservation(xbe, mapped)
    report = {'status': 'pass', 'scope': 'Static source/COFF/final-XBE integration only; no target execution',
        'xbe_bytes': len(xbe), 'xbe_sha256': sha(xbe), 'source_reference': reference,
        'triangles': tri, 'probes': probe, 'preservation': preserved, 'structure': structure,
        'compiled_bridge': {'obj_sha256': bridge['sha256'], 'matched_text_sections': list(bt.values()), 'relocations': bridge_rows,
                            'runtime_dependencies': external, 'all_nonrelocated_bytes_match': True},
        'compiled_main': {'obj_sha256': main['sha256'], 'matched_text_sections': list(mt.values()), 'collision_relocations': main_rows},
        'cache_memory': memory, 'compiled_probe_loop': {'initial_index': -192, 'stride': 24, 'iterations': 8,
            'all_load_byte_offsets': load_offsets, 'output_stride': 52, 'output_bytes': 416, 'capacity_gate': 'unsigned capacity >= 8'},
        'source_review': {'geometry_coordinate_space': 'original world; separate from display normalization',
            'new_heap_or_gpu_allocations': 0, 'new_static_result_and_count_bytes': 420,
            'query_invocation': 'once on first scene 2 selection; count zero until bridge returns eight',
            'hud_reads_actual_cached_results': True, 'camera_movement_unchanged': True,
            'result_abi': 'u32 valid/hit; 8 float32 t/distance/point3/normal3; i32 tag; u32 triangle/strip = 52 bytes',
            'tag_sign_extension': 'movswl compiled in both bridge output paths', 'target_library_calls_executed': False},
        'build_record_sha256': digest(HERE/'build.json'), 'target_numerical_flags': build['collision_numerical_flags'],
        'audit_script_sha256': digest(Path(__file__)),
        'limits': ['No Xbox boot, controller behavior, HUD visibility, frame time or target math-library execution established.',
                   'Original source bytes rely on the pinned prior independent raw-ISO audit; this pass reads no ISO data.',
                   'Copied finite segment helper remains a host scalar reconstruction; no sphere/camera/walking integration.',
                   'External math call targets are mapped executable and consistent; their full implementations are not audited here.',
                   'Host bridge reports are separate author evidence; this audit executes no native query or target code.']}
    return report


if __name__ == '__main__':
    report = audit()
    (HERE/'collision_audit.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('status', 'xbe_bytes', 'xbe_sha256')}, indent=2))
