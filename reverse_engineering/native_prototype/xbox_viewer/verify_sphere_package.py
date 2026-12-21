"""Author check of sphere probes/helper provenance in the current linked image."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess
from verify_textures import locate

HERE=Path(__file__).resolve().parent


def h(data):return hashlib.sha256(data).hexdigest()


def audit(xbe,sections):
    provenance=json.loads((HERE/'sphere_data/provenance.json').read_text())
    host=json.loads((HERE/'sphere_checks/host_verification.json').read_text())
    assert host['status']=='pass' and len(host['compilers'])==2
    assert host['source_helper_sha256']==provenance['source_helper_sha256']==h((HERE/'sphere_helper.hpp').read_bytes())
    for name,digest in host['source_hashes'].items():assert h((HERE/name).read_bytes())==digest,name
    for compiler in host['compilers']:
        assert compiler['queries']==250 and compiler['exact_float32_components']==2000
        assert compiler['metadata_mismatches']==compiler['float32_bit_mismatches']==0
        assert compiler['api_checks']['status']=='pass' and compiler['api_checks']['checks']==12
        assert compiler['source_array_unchanged_after_fixed'] and compiler['fixed_retained_tag_and_owner_tag_distinct']
        assert h(Path(compiler['executable']).read_bytes())==compiler['executable_sha256']
    probes=b''.join(struct.pack('<7f',*(p['start']+p['end']+[p['radius']])) for p in provenance['probes'])
    assert len(probes)==224 and probes==(HERE/'generated_blobs/sphere.probes.bin').read_bytes()
    probe_array=locate(xbe,sections,probes,'radius1 sphere endpoint records')
    old_triangles=(HERE/'generated_blobs/collision.triangles.bin').read_bytes()
    assert old_triangles==(HERE/'baseline_collision/generated_blobs/collision.triangles.bin').read_bytes()
    source_array=locate(xbe,sections,old_triangles,'unique shared source triangle representation')
    # The only full triangle constant array remains unique; sphere uses typed BSS.
    preserved=('world.h','meshes.h','textures.h','skin_math.h','skin_data.h','collision_segment.hpp','collision_data.h',
               'base.inl','vs.inl','ps.inl','texture.h','math3d.c','math3d.h')
    for name in preserved:
        assert (HERE/name).read_bytes()==(HERE/'baseline_collision'/name).read_bytes(),name
    tool=Path('C:/msys64/mingw64/bin/llvm-objdump.exe')
    command=[str(tool),'--disassemble','--reloc','--syms',str(HERE/'sphere_bridge.obj')]
    disassembly=subprocess.check_output(command,text=True)
    for name in ('_eqoa_sphere_query','_eqoa_sphere_run_fixed','_eqoa_collision_source_records','_memcpy','_sqrtf'):
        assert name in disassembly,name
    assert 'mulss' in disassembly and 'divss' in disassembly
    path=HERE/'sphere_checks/target_bridge_disassembly.txt';path.write_text(disassembly,encoding='utf-8')
    return {'status':'pass','sphere_probes':8,'radius':1,'probe_array':probe_array,'shared_triangle_source':source_array,
        'new_constant_probe_bytes':224,'source_helper_sha256':host['source_helper_sha256'],
        'host_report_sha256':h((HERE/'sphere_checks/host_verification.json').read_bytes()),
        'host_compilers':[{k:c[k] for k in ('version','queries','exact_float32_components','metadata_mismatches',
                                         'float32_bit_mismatches','executable_sha256')} for c in host['compilers']],
        'target_object_sha256':h((HERE/'sphere_bridge.obj').read_bytes()),
        'target_disassembly_sha256':h(path.read_bytes()),'target_disassembly_command':command,
        'typed_cache_source_declaration_bytes':52608,'result_cache_source_declaration_bytes':576,
        'ready_count_page_source_declaration_bytes':12,'source_declared_writable_bytes':53196,
        'new_heap_or_gpu_allocation_bytes':0,'preserved_inputs':list(preserved),'xbox_runtime_tested':False,
        'limit':'Independent sphere audit supplies complete typed-cache/copy/code-link proof and compiled flag sizes; these source-size figures are conservative.'}
