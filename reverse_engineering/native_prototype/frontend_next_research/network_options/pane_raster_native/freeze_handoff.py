"""Validate existing passing artifacts and pin both isolated pane handoffs."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'pane_geometry_contract'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
native=read(HERE/'verification.json');target=read(HERE/'target/verification.json')
source=read(SOURCE/'verification.json');evidence=read(SOURCE/'source_evidence.json')
assert native['status']==source['status']=='passed'and target['status']=='compiled'
for name,digest in source['frozen_input_pins'].items():assert sha(HERE.parent/name)==digest,name
for name,digest in native['inputs'].items():assert sha(HERE/name)==digest,name
for name,digest in native['source_contract_pins'].items():assert sha(SOURCE/name)==digest,name
for name,digest in native['canvas_pins'].items():assert sha(HERE/name)==digest,name
assert sha(Path(native['test_register_decode']['reference']))==native['test_register_decode']['sha256']
for name,digest in target['source_pins'].items():assert sha(HERE.parents[3]/name)==digest,name
assert sha(HERE/'target/pane.obj')==target['object_sha256']
source_names=['CONTRACT.md','verification.json','source_evidence.json','source_words.json',
              'source_tools.py','original_runner.py','center_model.py','verify_all.py']
source_names += [p.name for p in sorted(SOURCE.glob('test_*.py'))]
source_names += [p.name for p in sorted(SOURCE.glob('*_verification.json'))]
source_handoff=dict(status='frozen',cases=source['cases'],original_instructions=source['original_instructions'],
    original_words=evidence['original_words'],new_functions=len(evidence['new_function_metadata']),
    frozen_files_unchanged=source['frozen_files_unchanged'],
    files={n:sha(SOURCE/n)for n in source_names},
    interpretation_erratum='TEST0x0d is GREATER zero/KEEP, not the earlier GEQUAL prose. Original register words are unchanged.',
    remaining=['rounded-pointer and arbitrary nonzero-border geometry/colors','inherited widget/material/bank scheduling','original GS pixel coverage'])
(SOURCE/'handoff.json').write_text(json.dumps(source_handoff,indent=2)+'\n')
native_names=['NATIVE_CONTRACT.md','pane.hpp','pane.cpp','host_test.cpp','test_native.py','verification.json',
              'compile_target.py','compile_target.sh','target/verification.json','target/pane.obj','freeze_handoff.py']
native_handoff=dict(status='frozen',source_cases=native['original_geometry_color_cases'],
    source_compared_fields=native['source_compared_fields'],original_instructions=native['original_instructions'],
    model_raster_checks=native['model_raster_checks'],gradient_bytes=native['independently_compared_gradient_bytes'],
    source_handoff_sha256=sha(SOURCE/'handoff.json'),
    files={n:sha(HERE/n)for n in native_names},maximum_individual_frame_bytes=target['maximum_static_frame_bytes'],
    linked=False,target_executed=False,
    scope='Original zero-border center geometry and vertex bytes; CPU coverage and Gouraud interpolation remain an explicit model. Rounded cursor unsupported. TEST0x0d alpha rejection corrected after independent review.')
(HERE/'handoff.json').write_text(json.dumps(native_handoff,indent=2)+'\n')
print(json.dumps(dict(source_handoff=sha(SOURCE/'handoff.json'),native_handoff=sha(HERE/'handoff.json'),object=target['object_sha256'])))
