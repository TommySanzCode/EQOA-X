"""Verify completed evidence and write explicit source/native handoff pins."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'rounded_pointer_contract';ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
source=read(SOURCE/'verification.json');assert source['status']=='passed'
for n,h in {**source['inputs'],**source['source_pins']}.items():assert sha(SOURCE/n)==h,n
for suite in source['suites']:assert sha(SOURCE/suite['report'])==suite['sha256']
for n,h in source['frozen_input_pins'].items():assert sha(HERE.parent/n)==h,n
for filename in('verification.json','paint_verification.json'):
    report=read(HERE/filename);assert report['status']=='passed'
    for n,h in report['inputs'].items():assert sha(HERE/n)==h,n
provenance=read(HERE/'sample_provenance.json')
for n,h in provenance['inputs'].items():assert sha(SOURCE/n)==h,n
assert sha(HERE/'sample_words.hpp')==provenance['output_sha256']
target=read(HERE/'target/verification.json');assert target['status']=='compiled'
for n,h in target['source_pins'].items():assert sha(ROOT/n)==h,n
for unit in target['objects']:assert sha(HERE/f'target/{unit["name"]}.obj')==unit['sha256']
source_names=['CONTRACT.md','verification.json','source_evidence.json','source_words.json']+[s['report']for s in source['suites']]
source_handoff=dict(status='frozen',component='Original initial rounded-pointer source contract',original_instructions=source['original_instructions'],
    original_words=read(SOURCE/'source_evidence.json')['original_words'],files={n:sha(SOURCE/n)for n in source_names},
    limitations='Source instruction, palette, packet and bounded arithmetic proofs only. No original GS pixel capture; no complete widget scheduler or live frontend change.')
(SOURCE/'handoff.json').write_text(json.dumps(source_handoff,indent=2)+'\n')
native_names=['CONTRACT.md','pointer.hpp','pointer.cpp','paint.hpp','paint.cpp','sample_words.hpp','sample_provenance.json',
    'generate_samples.py','verification.json','paint_verification.json','host_test.cpp','paint_test.cpp','test_native.py','test_paint.py',
    'compile_target.py','compile_target.sh','target/verification.json','seal.py','rounded_canvas.rgba','rounded_scissor.rgba']
native_handoff=dict(status='frozen',component='Original initial rounded-pointer bounded native generator/color/raster',
    namespace='eqoa::network_pointer',source_handoff_sha256=sha(SOURCE/'handoff.json'),files={n:sha(HERE/n)for n in native_names},
    objects=target['objects'],geometry_bytes=1764,color_bytes=1512,heap_allocation=False,maximum_new_static_frame_bytes=256,
    maximum_compiled_dependency_frame_bytes=target['maximum_static_frame_bytes'],frozen_pane_inputs=read(HERE/'paint_verification.json')['frozen_inputs'],
    host_geometry_fields=read(HERE/'verification.json')['compared_fields'],host_color_fields=read(HERE/'paint_verification.json')['source_compared_fields'],
    model_boundary_checks=read(HERE/'verification.json')['boundary_checks']+read(HERE/'paint_verification.json')['model_boundary_checks'],
    xbe_linked=False,target_executed=False,
    limitations='Only original margins8/style22/shape1/mode0/all-groups/ABE1 context. Source vertex/color agreement and host/native CPU model checks are distinct from GS pixel equivalence. Caller owns persistent records/context/framebuffer. No live frontend, media or emulator changes.')
(HERE/'handoff.json').write_text(json.dumps(native_handoff,indent=2)+'\n')
print(json.dumps(dict(status='frozen',source_handoff_sha256=sha(SOURCE/'handoff.json'),native_handoff_sha256=sha(HERE/'handoff.json'),native_geometry_fields=native_handoff['host_geometry_fields'],native_color_fields=native_handoff['host_color_fields'])))
