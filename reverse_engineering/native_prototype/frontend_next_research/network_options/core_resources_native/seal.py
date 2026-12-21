"""Seal this resource checkpoint and its completed, independently verified run."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];NATIVE=ROOT/'native_prototype'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
target=HERE/'handoff.json'
if target.exists():raise FileExistsError(target)
recovery=json.loads((HERE/'recovery_verification.json').read_text())
inputs={str(HERE.parent/name):digest for name,digest in recovery['inputs'].items()}
build=json.loads((HERE/'diagnostic/build_report.json').read_text());inputs.update(build['source_pins'])
pin=json.loads((HERE/'diagnostic/media_a/observer_pin.json').read_text());inputs.update(pin['files'])
assert all(Path(name).is_file() and sha(Path(name))==digest for name,digest in inputs.items())
archive=json.loads((HERE/'diagnostic/media_a/archive_manifest.json').read_text())
assert all(sha(Path(row['source']))==sha(Path(row['archive']))==row['sha256'] for row in archive)
run=NATIVE/'xemu_test/runs/crs1_a_resources_01'
proof=json.loads((run/'component_verification.json').read_text());assert proof['status']=='passed' and proof['unique_output_bytes']==1690676
assert sha(run/'result.json')==proof['result_sha256'] and sha(run/'qmp.jsonl')==proof['qmp_transcript_sha256']
files=set()
for p in HERE.iterdir():
    if p.is_file() and p.suffix in ('.py','.hpp','.cpp','.inc','.bin','.json','.md'):files.add(p)
for folder in ('diagnostic','target'):
    for p in (HERE/folder).iterdir():
        if p.is_file() and p.suffix in ('.py','.hpp','.cpp','.inc','.json','.sh'):files.add(p)
for p in (HERE/'diagnostic/media_a').iterdir():
    if p.is_file():files.add(p)
for name in ('result.json','component_verification.json','qmp.jsonl','observer_pin.json','completed.png','all_outputs_stable.png'):
    files.add(run/name)
for folder in ('all_outputs_first_assert','all_outputs_stable_assert'):
    files.update((run/folder).glob('*.bin'))
rows=[]
for p in sorted(files):
    assert p.is_file(),p
    rows.append(dict(path=str(p.relative_to(ROOT)),sha256=sha(p),bytes=p.stat().st_size))
report=dict(status='sealed',checkpoint='CRS1-20260913-A',files=rows,inputs=inputs,
            retained_files=len(rows),retained_bytes=sum(r['bytes'] for r in rows),original_elf_sha256=recovery['original_elf_sha256'],
            original_initializer_instructions=recovery['original_instructions'],table_words=16385,lookup_cases=135428,
            actual_xemu_unique_bytes=1690676,actual_xemu_compared_bytes=3381352,
            xbe_sha256=build['xbe_sha256'],review='Separate frontend agent reviewed enlarged original dispatcher and guarded resource ownership; no concrete mismatch found.',
            limits='Precomputed original-derived resource changes initialization cost. Finite interpreter scope applies. No original PS2 runtime, full menu or hardware parity claim.')
target.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('files','inputs')}))
