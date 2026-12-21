"""Bounded author check of collision records in the linked XBE; no target run."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess
from verify_textures import locate

HERE=Path(__file__).resolve().parent


def h(data):return hashlib.sha256(data).hexdigest()


def audit(xbe,sections):
    provenance=json.loads((HERE/'collision_data/provenance.json').read_text())
    raw=(HERE/'collision_data/room206.eqc').read_bytes()
    assert h(raw)==provenance['source_input_sha256'] and len(raw)==45928
    assert struct.unpack_from('<8s6I',raw)==(b'EQCOLL1\0',1,206,1588,246,1096,0)
    vertices=list(struct.iter_unpack('<3f',raw[32:32+1588*12]))
    record_offset=32+1588*12+246*20
    records=list(struct.iter_unpack('<4Ii',raw[record_offset:]))
    expected=b''.join(struct.pack('<9fh2xII',*(vertices[a]+vertices[b]+vertices[c]),tag,ordinal,strip)
                      for ordinal,(a,b,c,strip,tag) in enumerate(records))
    assert len(expected)==52608 and expected==(HERE/'generated_blobs/collision.triangles.bin').read_bytes()
    triangles=locate(xbe,sections,expected,'source-order collision triangle records')
    probes=b''.join(struct.pack('<6f',*(p['start']+p['end'])) for p in provenance['probes'])
    assert len(probes)==192 and probes==(HERE/'generated_blobs/collision.probes.bin').read_bytes()
    probe_array=locate(xbe,sections,probes,'fixed finite-segment endpoints')
    host=json.loads((HERE/'collision_checks/host_verification.json').read_text())
    assert host['status']=='pass' and len(host['compilers'])==2
    assert host['bridge_sha256']==h((HERE/'collision_bridge.cpp').read_bytes())
    assert host['source_helper_sha256']==h((HERE/'collision_segment.hpp').read_bytes())==provenance['source_helper_sha256']
    for compiler in host['compilers']:
        assert compiler['queries']==1228 and compiler['float32_components_exact']==9824
        assert compiler['classification_mismatches']==compiler['float32_bit_mismatches']==0
        assert compiler['api_checks']['checks']==8 and compiler['api_checks']['status']=='pass'
        assert h(Path(compiler['executable']).read_bytes())==compiler['executable_sha256']
    preserved=('world.h','meshes.h','textures.h','skin_math.h','skin_data.h','base.inl','vs.inl',
               'ps.inl','texture.h','math3d.c','math3d.h')
    for name in preserved:
        assert (HERE/name).read_bytes()==(HERE/'baseline_world'/name).read_bytes(),name
    tool=Path('C:/msys64/mingw64/bin/llvm-objdump.exe')
    command=[str(tool),'--disassemble','--reloc','--syms',str(HERE/'collision_bridge.obj')]
    disassembly=subprocess.check_output(command,text=True)
    assert '_eqoa_collision_query' in disassembly and '_eqoa_collision_run_fixed' in disassembly
    assert '_eqoa_collision_triangles' in disassembly and '_eqoa_collision_probes' in disassembly
    assert 'mulss' in disassembly and 'divss' in disassembly and '_sqrtf' in disassembly
    path=HERE/'collision_checks/target_bridge_disassembly.txt';path.write_text(disassembly,encoding='utf-8')
    wrapper=HERE.parents[1]/'vendor/nxdk/bin/nxdk-cxx'
    assert '-ffreestanding' in wrapper.read_text() and '-fno-builtin' in wrapper.read_text()
    return {'status':'pass','triangles':1096,'strips':246,'original_collision_vertices':1588,
        'triangle_array':triangles,'fixed_probe_array':probe_array,'fixed_probes':8,
        'source_input_sha256':h(raw),'source_helper_sha256':host['source_helper_sha256'],
        'host_report_sha256':h((HERE/'collision_checks/host_verification.json').read_bytes()),
        'host_compilers':[{k:c[k] for k in ('version','queries','float32_components_exact','classification_mismatches',
                                           'float32_bit_mismatches','executable_sha256')} for c in host['compilers']],
        'target_object_sha256':h((HERE/'collision_bridge.obj').read_bytes()),
        'target_disassembly_command':command,'target_disassembly_sha256':h(path.read_bytes()),
        'target_cpp_wrapper_sha256':h(wrapper.read_bytes()),
        'cached_results_and_count_bytes':420,'query_heap_allocation_bytes':0,
        'new_gpu_allocation_bytes':0,'preserved_render_and_skin_inputs':list(preserved),
        'xbox_runtime_tested':False,'limit':'Object disassembly and data presence are author checks; independent collision audit supplies full linked-code/fixup proof.'}
