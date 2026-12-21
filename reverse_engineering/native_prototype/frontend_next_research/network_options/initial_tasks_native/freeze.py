"""Pin the reviewed component and evidence; no runnable media or IO claims."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=HERE.parents[3]
CONTRACT=BASE/'initial_tasks_contract'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    output=HERE/'handoff.json';assert not output.exists(),'Refuse to replace a frozen handoff'
    host=json.loads((HERE/'host/verification.json').read_text());target=json.loads((HERE/'target/verification.json').read_text())
    boundary=json.loads((CONTRACT/'boundary_verification.json').read_text())
    assert host['status']=='passed' and boundary['status']=='passed' and target['status']=='compiled'
    for report in (host,boundary):
        for p,digest in report['source_pins'].items():assert sha(p)==digest,(p,'changed since tests')
    for p,digest in target['source_pins'].items():assert sha(ROOT/p)==digest,(p,'changed since compile')
    assert sha(HERE/'target/tasks.obj')==target['object_sha256']
    proof=json.loads((CONTRACT/'source_evidence_v2.json').read_text())
    assert sha(proof['elf'])==proof['elf_sha256']
    for p,digest in proof['export_pins'].items():assert sha(p)==digest
    files=set()
    for folder in (HERE,CONTRACT):
        files.update(p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='handoff.json')
    for name in ('original_integer.py','source_pin.py','source_evidence.json'):
        files.add(BASE/'animation_contract'/name)
    files.update(p for p in (BASE/'animation_contract/source').glob('*') if p.is_file())
    files.add(BASE/'animation_native/animation.hpp')
    files.add(Path(boundary['frame_source']['path']))
    pins=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(files)]
    report=dict(schema=1,identity='NTGUI initial task scheduler source-backed component',files=pins,
        host_verification=host,boundary_verification=boundary,target_verification=target,
        external_original_elf=dict(path=proof['elf'],sha256=proof['elf_sha256']),
        external_build_context=dict(sdk_revision=target['sdk_revision'],compiler='Installed nxdk toolchain and MSYS2 MinGW host compiler; dependencies remain external. This handoff is not a standalone compiler/SDK archive.'),
        review='Independent read-only review found a post-root-hook queue-capacity risk. Fixed with post-acquire capacity/serial checks; regression verifies successful nested enqueue, sticky QueueFull at capacity-1 and unchanged canary beyond borrowed capacity.',
        runtime_integrated=False,target_executed=False,io_services_implemented=False,
        scope='Allocation-free borrowed parallel/queue-0 scheduler with shared animation lock state. Native bounded/error domains explicit. No emulator launch or modification of frozen frontends/diagnostics.')
    output.write_text(json.dumps(report,indent=2)+'\n');print(len(pins),'pinned files',sha(output))
if __name__=='__main__':main()
