"""Freeze owned cursor source/adapter evidence without editing prior work."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    proof=json.loads((HERE/'verification.json').read_text());native=json.loads((HERE/'native/host/verification.json').read_text());target=json.loads((HERE/'native/target/verification.json').read_text())
    if proof['status']!='passed'or native['status']!='passed'or target['status']!='compiled':raise ValueError('Evidence did not pass')
    files=dict(proof['inputs'])
    for path in HERE.rglob('*'):
        if path.is_file() and path.name!='handoff.json' and not any(part in('cache','settings','__pycache__')for part in path.relative_to(HERE).parts):files[str(path)]=sha(path)
    for path in(HERE.parent/'initial_screen/source/00108dd8.analysis.c',HERE.parent/'initial_input_contract/INPUT_CONTRACT.md'):files[str(path)]=sha(path)
    for group in(native['source_pins'],target['source_pins'],target['sdk_libraries']):
        for p,h in group.items():
            if sha(p)!=h:raise ValueError('A verified input changed: '+p)
            files[p]=h
    if any(sha(p)!=h for p,h in files.items()):raise ValueError('Pinned source changed')
    output=dict(status='frozen',files=files,original_tests=proof['tests'],original_cases=proof['cases'],original_instructions=proof['instructions'],native_tests=native['tests'],native_original_cases=native['original_cases'],native_original_instructions=native['original_instructions'],native_boundary_cases=native['native_boundaries'],xbox_object_sha256=target['object_sha256'],xbox_maximum_static_frame_bytes=target['maximum_static_frame_bytes'],emulator_executed=False,scope='Deferred cursor arithmetic and source event order; full visible cursor and geometric hit dispatch remain explicit integration boundaries.')
    (HERE/'handoff.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps({k:v for k,v in output.items()if k!='files'},indent=2));print('handoff_sha256='+sha(HERE/'handoff.json'))
if __name__=='__main__':main()
