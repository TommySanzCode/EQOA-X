"""Source-based allocation worksheet for the current bounded diagnostic.

These are requested payload sizes, not observed allocations or performance.
No Xbox or emulator program is executed.
"""
from pathlib import Path
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
PROJECT = HERE / 'xbox_viewer'
ROOT = HERE.parent
PINNED_SOURCE_HASHES = {
    'vendor/nxdk/lib/pbkit/pbkit.c': '07323e1b5e7c3f3206868ed0b6b91ed3afe445bfc571d628fbd3bceedbba3e2a',
    'vendor/nxdk/lib/pbkit/pbkit_pushbuffer.h': 'ca366befbab08e8ad6bec6a4d595583a84aaeb9e1a9de0d01e9becdfe19ec5e3',
    'vendor/nxdk/lib/hal/video.c': '3441a2d933b475a05d4edb1ff02bcdbc160f76b970d847169c0c4ca7d261dc2f',
}
REVIEWED_VIEWER_HASHES = {
    'main.c': '03b54ae8c07fa3bd8f6c2f11c3a79f017d46e2fe5333404a9453a8f6cb25c3f4',
    'world.h': '3495a03dedd2f2fb6b99d3da5174a3b5d0319a1152b616852de13ecec4cb8f31',
    'collision_bridge.cpp': '3585269de3a075d3d9fbea1365493af93fcd2beb947ec9a4bf7de0e3f02f924d',
    'collision_bridge.h': '35865bb3edbaa058150a6a8c90b460e79e794622e2a8b8d58c600c1f93d4714f',
    'collision_data.h': '6e43c4ca113c4a70ed230950ef6f8cbd00b5b446365a8faf4caca523302fa66c',
    'collision_segment.hpp': 'c3753063874163c490ee4cacdac0712d5b4f4ee54fa2821b8c3a6a78fe8e3f8a',
    'sphere_bridge.cpp': 'd35296f1545e96fc3cf9419fd525646c58232bbe6cd72be28478edfc155072e3',
    'sphere_bridge.h': '10b0148556a205133bb4150e2ca8e32dd0325ecd89099f3e84b1e04c4d650da9',
    'sphere_data.h': '1a1dba334856614ae76790360b946027a25c021b546d036de0931c97cb86450f',
    'sphere_helper.hpp': 'fdddc661053984da998a1d8f7f2a69f0c1d1d8cc93622b7de629a13d84d1a090',
}


def main():
    build = json.loads((PROJECT / 'build.json').read_text())
    xbe = (PROJECT / 'bin/default.xbe').read_bytes()
    digest = hashlib.sha256(xbe).hexdigest()
    assert digest == build['xbe']['sha256']
    for name, expected in build['source_sha256'].items():
        assert hashlib.sha256((PROJECT / name).read_bytes()).hexdigest() == expected
    for name, expected in PINNED_SOURCE_HASHES.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected
    for name, expected in REVIEWED_VIEWER_HASHES.items():
        assert hashlib.sha256((PROJECT / name).read_bytes()).hexdigest() == expected, 'Re-review changed allocation source'
    base, headers, image = struct.unpack_from('<3I', xbe, 0x104)
    textures = json.loads((PROJECT / 'texture_provenance.json').read_text())['textures']
    texture_bytes = sum(t['bytes'] for t in textures)
    assert texture_bytes == 163840
    world_provenance = json.loads((PROJECT / 'world_provenance.json').read_text())
    assert world_provenance['vertices'] == 1670
    assert world_provenance['texture_payload_bytes'] == 278528
    # Reviewed pinned pbkit defaults and the current main's requested video mode.
    width, height, bytes_per_pixel = 640, 480, 4
    pitch = width * bytes_per_pixel  # 0xA00 is an exact supported tile pitch.
    align16k = lambda n: (n + 16383) & ~16383
    allocations = {
        'hal_debug_framebuffer': pitch * height,
        'pbkit_three_color_buffers': align16k(pitch * height * 3),
        'pbkit_one_depth_stencil': align16k(pitch * height),
        'pbkit_pushbuffer_plus_slack': 512 * 1024 + 8 * 1024,
        'pbkit_three_dma_records': 3 * 32,
        'viewer_gpu_vertices': 1670 * 32,
        'viewer_checker': 16 * 16 * 4,
        'viewer_four_base_textures': texture_bytes,
        'viewer_five_world_base_textures': world_provenance['texture_payload_bytes'],
    }
    world = json.loads((ROOT / 'asset_research/world_scene_examples/decoded_world_scene.json').read_text())
    used = {(m['material_palette_id'], t['material']) for m in world['meshes'] for t in m['triangles']}
    palette = {p['dictionary_id']: p['materials'] for p in world['material_palettes']}
    ids = {(p, palette[p][i]['layers'][0]['surface_id']) for p, i in used}
    surfaces = [s for s in world['surfaces'] if (s['palette_id'], s['resource_id']) in ids]
    vertices = sum(m['vertex_count'] for m in world['meshes'])
    triangles = sum(len(m['triangles']) for m in world['meshes'])
    world_vertices = b''.join(struct.pack('<8f', *v['position'], *v['normal'], *v['uv'])
                              for mesh in world['meshes'] for v in mesh['vertices'])
    assert xbe.count(world_vertices) == 1, 'World data not present uniquely in this XBE'
    world_bytes = {'float32_position_normal_uv': vertices * 32,
                   'u16_triangle_indices': triangles * 3 * 2,
                   'rgba8_base_mip0': sum(s['width'] * s['height'] * 4 for s in surfaces)}
    collision = json.loads((ROOT/'asset_research/world_scene_collision_examples/decoded_collision.json').read_text(encoding='utf-8'))['collision']
    collision_vertices = collision['vertices']
    collision_blob = b''.join(struct.pack('<9fh2xII',
        *[x for index in triangle['indices'] for x in collision_vertices[index]['position']],
        triangle['hit_tag'], ordinal, triangle['primitive_index'])
        for ordinal, triangle in enumerate(collision['triangles']))
    assert len(collision_blob) == 52608 and xbe.count(collision_blob) == 1
    collision_source = json.loads((PROJECT/'collision_data/provenance.json').read_text(encoding='utf-8'))
    assert collision_source['production_probe_bytes'] == 192
    probe_blob = b''.join(struct.pack('<6f', *(p['start']+p['end'])) for p in collision_source['probes'])
    assert len(probe_blob) == 192 and xbe.count(probe_blob) == 1
    sphere_source = json.loads((PROJECT/'sphere_data/provenance.json').read_text(encoding='utf-8'))
    sphere_probes = b''.join(struct.pack('<7f', *(p['start']+p['end']+[p['radius']])) for p in sphere_source['probes'])
    assert len(sphere_probes) == 224 and xbe.count(sphere_probes) == 1
    sphere_audit_path = PROJECT/'sphere_audit.json'
    sphere_audit = json.loads(sphere_audit_path.read_text(encoding='utf-8'))
    assert sphere_audit['status'] == 'pass' and sphere_audit['xbe_sha256'] == digest
    assert sphere_audit['build_record_sha256'] == hashlib.sha256((PROJECT/'build.json').read_bytes()).hexdigest()
    memory = sphere_audit['memory_accounting']
    assert memory['compiled_ready_flag_bytes'] == 1 and memory['compiled_page_flag_bytes'] == 4
    assert memory['compiled_named_new_storage_bytes_excluding_padding'] == 53193
    result = {
        'scope': 'Reviewed source allocation requests at requested 640x480x32 mode, not runtime telemetry',
        'xbe_sha256': digest, 'xbe_file_bytes': len(xbe),
        'xbe_base_address': base, 'xbe_header_bytes': headers, 'xbe_virtual_extent_bytes': image,
        'known_explicit_allocation_requests': allocations,
        'known_allocation_request_subtotal': sum(allocations.values()),
        'virtual_extent_added_to_allocation_subtotal': False,
        'source_texture_copy_also_in_xbe': True,
        'world_room206_source_asset_payload': world_bytes,
        'world_asset_payload_subtotal': sum(world_bytes.values()),
        'world_data_currently_in_xbe': True,
        'source_sha256': PINNED_SOURCE_HASHES,
        'reviewed_viewer_sha256': REVIEWED_VIEWER_HASHES,
        'cpu_working_vertex_buffer_static_storage_bytes': 1670 * 32,
        'collision_constant_triangle_storage_bytes': len(collision_blob),
        'collision_constant_fixed_probe_storage_bytes': len(probe_blob),
        'collision_cached_results_static_storage_bytes': 8 * 52,
        'collision_probe_count_static_storage_bytes': 4,
        'collision_query_explicit_heap_allocations': 0,
        'collision_static_storage_included_in_allocation_subtotal': False,
        'sphere_constant_fixed_probe_storage_bytes': len(sphere_probes),
        'sphere_typed_triangle_cache_static_storage_bytes': 52608,
        'sphere_triangle_cache_ready_source_declared_bytes': 4,
        'sphere_triangle_cache_ready_compiled_storage_bytes': 1,
        'sphere_cached_results_static_storage_bytes': 8 * 72,
        'sphere_probe_count_and_page_static_storage_bytes': 8,
        'sphere_source_declared_writable_static_bytes': 52608 + 4 + 8 * 72 + 8,
        'sphere_compiled_named_writable_static_bytes_excluding_padding': 52608 + 1 + 8 * 72 + 8,
        'sphere_query_explicit_heap_allocations': 0,
        'sphere_static_storage_included_in_allocation_subtotal': False,
        'compiled_sphere_storage_audit_sha256': hashlib.sha256(sphere_audit_path.read_bytes()).hexdigest(),
        'not_counted': ['linked program image including static CPU vertex buffer',
                        'kernel and loader residency', 'allocation/page rounding and fragmentation',
                        'thread stacks and heaps', 'SDL/controller and runtime allocations',
                        'other library allocations and temporary buffers'],
        'memory_measured': False, 'frame_time_measured': False,
    }
    (HERE / 'resource_budget.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
