"""Freeze the verified phase/private-child slice; preserve every prior handoff."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;SOURCE=BASE/'factory_lifecycle_contract'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    destination=HERE/'handoff.json'
    if destination.exists():raise FileExistsError('Existing lifecycle handoff must be preserved')
    proof=json.loads((HERE/'host/verification.json').read_text());failure=json.loads((HERE/'host/failure_verification.json').read_text());children=json.loads((HERE/'host/children_verification.json').read_text())
    boundaries=[json.loads((HERE/'host'/name).read_text())for name in('boundaries_verification.json','children_boundaries_verification.json')]
    target=json.loads((HERE/'target/verification.json').read_text());source=json.loads((SOURCE/'source_evidence.json').read_text())
    for r in(proof,failure,children,*boundaries):
        if r['status']!='passed':raise ValueError('Required host verification has not passed')
    if target['status']!='compiled':raise ValueError('Target build not compiled')
    files={}
    def pin(path,digest):
        path=str(Path(path).resolve())
        if sha(path)!=digest:raise ValueError('Verified input changed: '+path)
        if path in files and files[path]!=digest:raise ValueError('Conflicting input pin: '+path)
        files[path]=digest
    frozen_path=BASE/'widget_properties_native/handoff.json'
    if sha(frozen_path)!='94056f120652a5f78f896937475dd491e2a5e2d865e8494c05e9a048b3c56b14':raise ValueError('Unreviewed property engine handoff')
    pin(frozen_path,sha(frozen_path));frozen=json.loads(frozen_path.read_text())
    # The frozen property handoff explicitly anchors its pins at network_options.
    inherited={str(BASE/path):digest for path,digest in frozen['pins'].items()}
    for group in(inherited,source['inputs'],proof['source_pins'],failure['source_pins'],children['source_pins'],*(r['source_pins']for r in boundaries),target['source_pins'],target['sdk_libraries']):
        for path,digest in group.items():pin(path,digest)
    for row in target['objects']:
        pin(row['object'],row['object_sha256'])
        if Path(row['object']).stat().st_size!=row['object_bytes']:raise ValueError('Wrong compiled object size')
    for dep in(HERE/'target').glob('*.d'):
        words=dep.read_text().replace('\\\n',' ').split(': ',1)[1].split()
        for word in words:
            path=Path(word);path=path if path.is_absolute()else HERE/path
            if not path.is_file():raise ValueError('Missing actual compiler input: '+str(path))
            pin(path,sha(path))
    for directory in(HERE,SOURCE):
        for path in directory.rglob('*'):
            if path.is_file()and path.name!='handoff.json'and not any(p in('__pycache__','cache','settings','ghidra_project')for p in path.parts):pin(path,sha(path))
    report=dict(status='frozen',files=dict(sorted(files.items())),generic_source_cases=proof['cases'],generic_compared_bytes=proof['compared_bytes'],failed_prefix_cases=failure['cases'],failed_prefix_compared_bytes=failure['compared_prefix_bytes'],concrete_middle_cases=children['cases'],concrete_middle_compared_bytes=children['compared_bytes'],original_instructions=sum(r['original_instructions']for r in(proof,failure,children)),native_boundary_cases=sum(r['cases']for r in boundaries),native_boundary_checks=sum(r['checks']for r in boundaries),xbox_objects=[{k:v for k,v in row.items()if k!='stack'}for row in target['objects']],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],external_symbols=target['external_symbols'],emulator_executed=False,xbe_created=False,scope='Original generic class/factory phase owner and actual Core/Button middle state/private-child request helpers. Packet/global/font/string/list/remaining hooks are explicit real service boundaries. No complete scene, teardown, render or PS2 framebuffer-parity claim.')
    with destination.open('x',encoding='utf-8',newline='\n')as out:json.dump(report,out,indent=2);out.write('\n')
    print(json.dumps({k:v for k,v in report.items()if k not in('files','xbox_objects')},indent=2));print('file_count='+str(len(files)));print('handoff_sha256='+sha(destination))
if __name__=='__main__':main()
