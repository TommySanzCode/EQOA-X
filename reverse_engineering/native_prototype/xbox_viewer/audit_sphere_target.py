"""Independent static audit of the Xbox sphere adapter and final linked package.

Never executes target/host query code, builds, exporters or historical audits.
Only writes sphere_audit.json from the main entry point.
"""
from pathlib import Path
from collections import Counter
import json
import re
import struct
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
from audit_collision import require, sha, load, digest, coff, match_text, linkage, mapped_raw, source_data
from audit_animation import locate_array
from inspect_xbe import inspect_bytes, source_definitions


def preserved_checkpoint(xbe, mapped):
    baseline = HERE/'baseline_collision'
    manifest = load(baseline/'baseline_manifest.json')
    checkpoint = load(baseline/'collision_checkpoint.json')
    require(len(checkpoint['files']) == 124 and len(manifest['files']) == 125, 'Collision checkpoint file count')
    require(checkpoint['xbe_bytes'] == 1335296 and checkpoint['xbe_sha256'] ==
            'da9a798f9cd1de5bec3f2584e456856bd5c37017cbb04a848649b9dee2e6524f', 'Collision checkpoint XBE identity')
    for row in manifest['files']:
        path = baseline/row['path']
        require(path.resolve().is_relative_to(baseline.resolve()), 'Snapshot path escaped baseline')
        require(path.stat().st_size == row['bytes'] and digest(path) == row['sha256'], 'Snapshot differs '+row['path'])
    for row in checkpoint['files']:
        path = baseline/row['path']
        require(path.stat().st_size == row['bytes'] and digest(path) == row['sha256'], 'Checkpoint pin differs '+row['path'])
    retained = []
    names = ['meshes.h', 'skin_data.h', 'skin_math.h', 'textures.h', 'world.h', 'texture.h',
             'vs.vs.cg', 'ps.ps.cg', 'base.ps.cg', 'vs.inl', 'ps.inl', 'base.inl',
             'collision_data.h', 'collision_segment.hpp', 'audit_collision.py', 'collision_audit.json', 'COLLISION_AUDIT.md']
    for name in names:
        require((HERE/name).read_bytes() == (baseline/name).read_bytes(), 'Retained source/audit changed '+name)
    for old in sorted((baseline/'generated_blobs').glob('*.bin')):
        require(old.read_bytes() == (HERE/'generated_blobs'/old.name).read_bytes(), 'Prior generated blob changed '+old.name)
        retained.append(locate_array(xbe, mapped, old.read_bytes(), old.name))
    return {'snapshot_files': len(manifest['files']), 'checkpoint_pins': len(checkpoint['files']),
            'snapshot_file_bytes': sum(row['bytes'] for row in manifest['files']),
            'manifest_sha256': digest(baseline/'baseline_manifest.json'),
            'checkpoint_sha256': digest(baseline/'collision_checkpoint.json'),
            'old_xbe_sha256': checkpoint['xbe_sha256'], 'retained_files': names,
            'retained_blob_locations': retained}


def writable_extent(mapped, address, size, name):
    section = next((s for s in mapped if s['writable'] and s['virtual_address'] <= address
                    and address+size <= s['virtual_end']), None)
    require(section is not None, 'Writable allocation bounds '+name)
    require(address >= section['virtual_address']+section['raw_size'], 'Expected zero-filled allocation '+name)
    return {'name': name, 'virtual_address': address, 'bytes': size,
            'section': section['name'], 'zero_filled_tail': True}


def text_exports(obj, text):
    return {s['name']: text[s['section']]['virtual_address']+s['value']
            for s in obj['symbols'].values() if s['section'] in text and s['type'] == 0x20}


def sphere_probes():
    original = HERE.parent/'sphere_query/sphere.hpp'
    require(digest(original) == 'fdddc661053984da998a1d8f7f2a69f0c1d1d8cc93622b7de629a13d84d1a090'
            and original.read_bytes() == (HERE/'sphere_helper.hpp').read_bytes(), 'Sphere helper copy changed')
    source = HERE.parent/'sphere_query/room206_probes.json'; data = load(source)
    require(data['grid'] == 21 and data['radius'] == 1 and data['provenance']['header_sha256'] == digest(original), 'Source sphere probe identity')
    require((HERE.parent/'sphere_query/inputs/room206.eqc').read_bytes() == (HERE/'collision_data/room206.eqc').read_bytes(), 'Sphere/segment source geometry differs')
    chosen = []; blob = bytearray()
    for direction in ('down', 'up'):
        for feature in ('face', 'edge', 'vertex', 'none'):
            p = next(p for p in data['probes'] if p[direction]['feature'] == feature)
            y0, y1 = (data['top'], data['bottom']) if direction == 'down' else (data['bottom'], data['top'])
            raw = struct.pack('<7f', p['x'], y0, p['z'], p['x'], y1, p['z'], 1)
            values = struct.unpack('<7f', raw); blob += raw
            chosen.append({'name': direction+' '+feature, 'source_cell': [p['ix'], p['iz']],
                           'start': list(values[:3]), 'end': list(values[3:6]), 'radius': values[6],
                           'selection_feature': feature})
    meta = load(HERE/'sphere_data/provenance.json')
    require(bytes(blob) == (HERE/'generated_blobs/sphere.probes.bin').read_bytes() and len(blob) == 224, 'Sphere probe blob differs')
    require(meta['source_probe_report_sha256'] == digest(source) and meta['generated_header_sha256'] == digest(HERE/'sphere_data.h'), 'Sphere provenance changed')
    require(chosen == [{k: p[k] for k in chosen[0]} for p in meta['probes']], 'Independent feature/cell selection differs')
    return bytes(blob), {'source_helper_sha256': digest(original), 'source_probe_report_sha256': digest(source),
                        'source_input_sha256': digest(HERE/'collision_data/room206.eqc'), 'records': chosen,
                        'selection_uses_prior_host_results_only': True, 'expected_hits_not_stored_in_probe_records': True}


def compare_previous_segment(old, new):
    comparisons = []
    for i, oldsec in old['sections'].items():
        if oldsec['name'] != '.text' or not oldsec['size']: continue
        candidates = [(j, s) for j, s in new['sections'].items() if s['name'] == '.text' and s['size'] >= oldsec['size']]
        found = []
        for j, newsec in candidates:
            mask = bytearray(b'\1'*oldsec['size'])
            for f in oldsec['fixups']: mask[f['offset']:f['offset']+4] = bytes(4)
            if all(not mask[k] or oldsec['body'][k] == newsec['body'][k] for k in range(len(mask))):
                oldfix = [(f['offset'], f['type'], f['symbol']['name'], f['addend']) for f in oldsec['fixups']]
                newfix = [(f['offset'], f['type'], f['symbol']['name'], f['addend']) for f in newsec['fixups'] if f['offset'] < len(mask)]
                require(oldfix == newfix, 'Prior segment relocation semantics changed')
                found.append({'previous_section': i, 'current_section': j, 'bytes': len(mask), 'nonrelocated_bytes': sum(mask)})
        require(len(found) == 1, 'Prior segment compiled body not retained uniquely')
        comparisons += found
    require(len(comparisons) == 2, 'Expected prior bridge and scalar segment helper')
    return comparisons


def control_review():
    baseline = HERE/'baseline_collision'
    current = (HERE/'main.c').read_text(encoding='utf-8'); old = (baseline/'main.c').read_text(encoding='utf-8')
    reverse = current.replace('#include "sphere_bridge.h"\n', '')
    reverse = reverse.replace('static EqoaSphereResult sphere_results[EQOA_SPHERE_FIXED_PROBES];\nstatic unsigned sphere_probe_count;\nstatic unsigned sphere_probe_page;\n', '')
    start = '        if (selected_mesh==2) {\n'
    end = '        pb_print(selected_mesh!=0 && base_texture_mode?'
    a, b = reverse.index(start), reverse.index(end)
    oa, ob = old.index(start), old.index(end)
    reverse = reverse[:a]+old[oa:ob]+reverse[b:]
    reverse = reverse.replace('    if (selected_mesh==2 && !sphere_probe_count)\n        sphere_probe_count=eqoa_sphere_run_fixed(sphere_results,EQOA_SPHERE_FIXED_PROBES);\n', '')
    reverse = reverse.replace('            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_RIGHTSTICK) sphere_probe_page=!sphere_probe_page;\n', '')
    require(reverse == old, 'Unexpected changes to viewer/segment/animation flow')
    snippets = ['if (selected_mesh==2 && !sphere_probe_count)',
                'sphere_probe_count=eqoa_sphere_run_fixed(sphere_results,EQOA_SPHERE_FIXED_PROBES);',
                'if (!sphere_probe_page) for (unsigned i=0;i<collision_probe_count;i++)',
                'else for (unsigned i=0;i<sphere_probe_count;i++)',
                'const EqoaSphereResult *r=&sphere_results[i];',
                'r->t,(int)r->retained_tag,r->accepted_this_call?(int)r->owner_tag:-1,',
                'r->accepted_this_call?(int)r->triangle:-1);']
    for snippet in snippets: require(snippet in current, 'Reviewed display/cache invariant changed')
    bridge = (HERE/'sphere_bridge.cpp').read_text(encoding='utf-8')
    require('reinterpret_cast' not in re.sub(r'//[^\n]*', '', bridge), 'Cross-type cast in sphere adapter')
    for snippet in ['static eqoa_sphere::Triangle sphere_triangle_cache[1096];',
                    'if(sphere_cache_ready)return 1;',
                    'const void* source=eqoa_collision_source_records(&bytes);',
                    'if(!source || bytes!=sizeof(sphere_triangle_cache))return 0;',
                    'std::memcpy(sphere_triangle_cache,source,sizeof(sphere_triangle_cache));',
                    'sphere_cache_ready=1;',
                    'out->retained_tag=r.retained_tag;out->owner_tag=r.owner_tag;out->feature=unsigned(r.feature);']:
        require(snippet in bridge, 'Typed copy/result invariant changed')
    require(bridge.index('std::memcpy(') < bridge.index('sphere_cache_ready=1;'), 'Ready flag precedes copy')
    for text in (bridge, (HERE/'sphere_helper.hpp').read_text(encoding='utf-8')):
        require(re.search(r'\b(new|malloc|calloc|realloc|MmAllocateContiguousMemoryEx)\b', re.sub(r'//[^\n]*', '', text)) is None, 'Unexpected query allocation')
    return {'main_changed_regions': ['include/static sphere state', 'world-only segment/sphere HUD page',
                                    'first-world-selection sphere fixed queries', 'R3 page toggle'],
            'other_main_source_byte_equivalent_after_exact_removal': True,
            'retained_tag_display_separate_from_owner_tag': True, 'feature_is_diagnostic_not_retained_tag': True,
            'owner_and_triangle_display_guard': 'accepted_this_call', 'hit_point_display_semantics': 'sphere center stored by adapter',
            'query_heap_allocations': 0, 'new_gpu_allocations': 0, 'movement_response_added': False,
            'typed_object_copy': 'size-checked memcpy between layout-asserted records; no alternate-type lvalue access'}


def audit():
    triangle_blob, segment_probe_blob, collision_ref = source_data()
    probe_blob, probe_ref = sphere_probes()
    xbe = (HERE/'bin/default.xbe').read_bytes(); build = load(HERE/'build.json')
    require(build['exit_code'] == 0 and build['xbe']['bytes'] == len(xbe) and build['xbe']['sha256'] == sha(xbe), 'Build/XBE identity')
    for path, value in build['source_sha256'].items(): require(digest(HERE/path) == value, 'Changed built source '+path)
    structure = inspect_bytes(xbe, source_definitions(ROOT/'vendor/nxdk')); mapped = structure['sections']
    tri = locate_array(xbe, mapped, triangle_blob, 'unique_original_collision_triangles')
    sp = locate_array(xbe, mapped, segment_probe_blob, 'retained_segment_probes')
    pp = locate_array(xbe, mapped, probe_blob, 'sphere_probes')
    require(not next(s for s in mapped if s['name'] == tri['section'])['writable'], 'Original triangle array writable')
    objects = {name: coff(HERE/(name+'.obj')) for name in ('main', 'collision_bridge', 'sphere_bridge')}
    texts = {name: match_text(obj, xbe, mapped) for name, obj in objects.items()}
    exports = {name: text_exports(objects[name], texts[name]) for name in objects}
    segment_rows, segment_targets = linkage(objects['collision_bridge'], texts['collision_bridge'], xbe, mapped,
        {'_eqoa_collision_triangles': tri['virtual_address'], '_eqoa_collision_probes': sp['virtual_address']}, True)
    accessor = exports['collision_bridge']['_eqoa_collision_source_records']
    sphere_rows, sphere_targets = linkage(objects['sphere_bridge'], texts['sphere_bridge'], xbe, mapped,
        {'_eqoa_sphere_probes': pp['virtual_address'], '_eqoa_collision_source_records': accessor}, True)
    main_rows, main_targets = linkage(objects['main'], texts['main'], xbe, mapped,
        {'_eqoa_collision_run_fixed': exports['collision_bridge']['_eqoa_collision_run_fixed'],
         '_eqoa_sphere_run_fixed': exports['sphere_bridge']['_eqoa_sphere_run_fixed']}, True)
    main_rows = [r for r in main_rows if 'sphere' in r['symbol'] or 'collision' in r['symbol']]
    require(all(len([s for s in objects['sphere_bridge']['symbols'].values() if s['name'] == name]) == 1
                for name in ('_sphere_triangle_cache', '_sphere_cache_ready')), 'Typed-cache symbols missing')
    memory = []
    for name, size, targets in [('_sphere_triangle_cache', 52608, sphere_targets), ('_sphere_cache_ready', 1, sphere_targets),
                                ('_sphere_results', 576, main_targets), ('_sphere_probe_count', 4, main_targets),
                                ('_sphere_probe_page', 4, main_targets), ('_collision_results', 416, main_targets),
                                ('_collision_probe_count', 4, main_targets)]:
        memory.append(writable_extent(mapped, targets[name], size, name))
    require(sphere_targets['_sphere_cache_ready'] == sphere_targets['_sphere_triangle_cache']+52608, 'Cache flag offset')
    for i, a in enumerate(memory):
        for b in memory[i+1:]:
            require(a['virtual_address']+a['bytes'] <= b['virtual_address'] or b['virtual_address']+b['bytes'] <= a['virtual_address'], 'Overlapping caches')
    ss = next(s for s in objects['sphere_bridge']['symbols'].values() if s['name'] == '_sphere_triangle_cache')
    require(objects['sphere_bridge']['sections'][ss['section']]['size'] == 52609, 'Compiled cache-plus-ready extent changed')
    # Internal linkage lets the compiler narrow the ready flag. Page storage
    # stays 32-bit; both concrete access widths are checked below.
    obj = objects['sphere_bridge']; bridge_body = obj['sections'][1]['body']
    byte_checks = {0x2c: '803d', 0x33: '7541', 0x4f: '813c2480cd0000', 0x5c: '6880cd0000',
                   0x6f: 'c605', 0x75: '01', 0xcc: 'c744242cffffffff', 0xd4: 'c74424280000803f',
                   0xdc: 'c744242448040000', 0x124: '0fbf442424894630', 0x12c: '0fbf442426894634',
                   0x134: '8b442428894638', 0x13b: '8b44242c89463c', 0x142: '8b442430894640',
                   0x149: '8b442434894644', 0x16b: '837c241008', 0x2a6: '83f808'}
    for at, hx in byte_checks.items(): require(bridge_body[at:at+len(bytes.fromhex(hx))] == bytes.fromhex(hx), 'Compiled bridge guard/ABI instruction differs')
    main_body = objects['main']['sections'][1]['body']
    require(main_body[0x7c7:0x7c9] == bytes.fromhex('833d') and main_body[0x7d1] == 0xa3,
            'Page state must use reviewed 32-bit compare/store')
    for r in sphere_rows:
        if r['symbol'].startswith('__xmm@'):
            expected = int(r['symbol'].split('@')[1], 16).to_bytes(16, 'little')
            require(mapped_raw(xbe, mapped, r['linked_symbol_address'], 16) == expected,
                    'Compiled SIMD sign mask differs')
            r['checked'] = 'exact 128-bit SIMD sign mask'
        elif r['symbol'] in ('_sphere_triangle_cache', '_sphere_cache_ready'):
            r['checked'] = 'consistent typed-cache symbol and writable extent'
    require(all(r['checked'] is not None for r in sphere_rows), 'Unreviewed sphere relocation')
    run_begin = next(s['value'] for s in obj['symbols'].values() if s['name'] == '_eqoa_sphere_run_fixed')
    run_end = next(s['value'] for s in obj['symbols'].values() if s['name'] == '_eqoa_sphere_fixed_probe')
    fixed_rows = [r for r in sphere_rows if r['coff_section'] == 1 and run_begin <= r['offset'] < run_end]
    radius_instruction = b'\x68'+struct.pack('<f', 1)
    require(bridge_body[run_begin:run_end].count(radius_instruction) == 8, 'Expected eight compiled radius-one arguments')
    pair_offsets = [r['coff_addend'] for r in fixed_rows if r['symbol'] == '_eqoa_sphere_probes']
    require(pair_offsets == [x for i in range(8) for x in (28*i+12, 28*i)], 'Unrolled sphere start/end pointer order')
    require(len([r for r in fixed_rows if r['symbol'] == '_eqoa_sphere_query']) == 8, 'Expected eight actual query calls')
    for at, hx in {0x19d: '8d4748', 0x1c0: '8d8790000000', 0x1e6: '8d87d8000000',
                   0x20c: '8d8720010000', 0x22e: '8d8768010000', 0x250: '8d87b0010000',
                   0x272: '81c7f8010000'}.items():
        require(bridge_body[at:at+len(bytes.fromhex(hx))] == bytes.fromhex(hx), 'Unrolled result pointer differs')
    accessor_body = objects['collision_bridge']['sections'][1]['body']
    require(accessor_body[0x1e8:0x1ee] == bytes.fromhex('c70080cd0000'), 'Accessor byte count differs')
    require(any(r['offset'] == 0x1ef and r['symbol'] == '_eqoa_collision_triangles' for r in segment_rows), 'Accessor return does not link to original records')
    existing = compare_previous_segment(coff(HERE/'baseline_collision/collision_bridge.obj'), objects['collision_bridge'])
    external = sorted({r['symbol'] for r in sphere_rows if r['checked'] == 'executable target; library semantics not audited'})
    require(external == ['___fpclassifyf', '_fabsf', '_memcpy', '_sqrtf'], 'Unexpected sphere runtime dependency')
    preserved = preserved_checkpoint(xbe, mapped); control = control_review()
    return {'status': 'pass', 'scope': 'Independent source/COFF/final-XBE static proof; no runtime execution',
        'xbe_bytes': len(xbe), 'xbe_sha256': sha(xbe), 'source_collision': collision_ref, 'source_sphere_probes': probe_ref,
        'original_const_triangles': tri, 'retained_segment_probes': sp, 'sphere_probes': pp,
        'typed_copy': {'accessor_address': accessor, 'source_address': tri['virtual_address'],
            'destination_address': sphere_targets['_sphere_triangle_cache'], 'copy_bytes': 52608,
            'compiled_memcpy_target': sphere_targets['_memcpy'], 'ready_address': sphere_targets['_sphere_cache_ready'],
            'size_gate_before_copy': True, 'ready_store_after_copy': True, 'executed': False},
        'writable_memory': memory, 'memory_accounting': {'source_declared_new_storage_bytes': 52608+576+12,
            'compiled_named_new_storage_bytes_excluding_padding': 52608+576+4+1+4,
            'compiled_ready_flag_bytes': 1, 'compiled_page_flag_bytes': 4,
            'alignment_and_section_rounding_not_in_named_storage_sum': True},
        'compiled_objects': {name: {'obj_sha256': obj['sha256'], 'text_sections': list(texts[name].values()),
                                      'exports': exports[name]} for name, obj in objects.items()},
        'sphere_relocations': sphere_rows, 'segment_relocations': segment_rows, 'main_new_relocations': main_rows,
        'prior_segment_compiled_text_preserved': existing,
        'fixed_call_proof': {'calls': 8, 'probe_record_bytes': 28, 'radius_immediate_float32': '0x3f800000',
            'endpoint_pointer_addends_in_call_order': pair_offsets, 'result_offsets': [72*i for i in range(8)],
            'capacity_gate': 'unsigned capacity >= 8', 'last_result_extent': [504, 576]},
        'result_abi': {'bytes': 72, 'flags': [0,4,8,12], 't_distance_center_normal_floats': list(range(16,48,4)),
            'retained_tag': 48, 'owner_tag': 52, 'feature': 56, 'triangle': 60, 'strip': 64, 'feature_index': 68,
            'both_tags_sign_extended': True, 'feature_enum': {'none': 0, 'face': 1, 'edge': 2, 'vertex': 3}},
        'control_review': control, 'preservation': preserved, 'structure': structure,
        'build_record_sha256': digest(HERE/'build.json'), 'audit_script_sha256': digest(Path(__file__)),
        'limitations': ['No Xbox boot, target memcpy/math behavior, HUD visibility, frame time or controller operation demonstrated.',
            'Typed triangle cache is zero-filled on disk and populated by reviewed code; runtime copy completion is not claimed.',
            'Host results select examples only; fixed target expected answers are not embedded.',
            'Copied source helper remains a finite scalar reconstruction, not R5900 emulation or original recovered source.',
            'No walking, player movement, camera response, sphere/actor world lifecycle or new GPU allocation.']}


if __name__ == '__main__':
    report = audit()
    (HERE/'sphere_audit.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('status', 'xbe_bytes', 'xbe_sha256')}, indent=2))
