"""Freeze new hit evidence after checking source, metadata and target inputs."""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
from source_pin import elf
HERE=Path(__file__).resolve().parent

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(name):return json.loads((HERE/name).read_text())

def main():
    destination=HERE/'handoff.json'
    if destination.exists():raise FileExistsError('A hit handoff already exists; preserve it')
    native=read('verification.json');tree=read('tree_verification.json');target=read('native/target/verification.json');source=read('source_evidence.json');metadata=read('metadata_evidence.json')
    if native['status']!='passed' or tree['status']!='passed' or target['status']!='compiled':raise ValueError('Required evidence did not pass')
    files={}
    def pin(path,digest):
        path=str(Path(path).resolve())
        if sha(path)!=digest:raise ValueError('Verified input changed: '+path)
        if path in files and files[path]!=digest:raise ValueError('Conflicting input pin: '+path)
        files[path]=digest
    for group in (native['source_pins'],tree['source_pins'],target['source_pins'],target['sdk_libraries'],source['inputs']):
        for path,digest in group.items():pin(path,digest)
    original=elf.original()
    for record in source['ranges']:
        pin(record['binary'],record['sha256']);pin(record['listing'],record['listing_sha256'])
        raw=Path(record['binary']).read_bytes()
        if raw!=elf.raw(original,record['address'],record['bytes']):raise ValueError('Original range differs')
    pin(metadata['elf'],metadata['elf_sha256']);pin(HERE/'pin_metadata.py',metadata['generator_sha256'])
    for record in metadata['data']:
        raw=bytes.fromhex(record['raw_hex'])
        if len(raw)!=record['bytes'] or hashlib.sha256(raw).hexdigest()!=record['sha256'] or raw!=elf.raw(original,record['address'],record['bytes']):raise ValueError('Metadata span differs')
    defaults={}
    for row in metadata['property_rows']:
        words=struct.unpack('<5I',elf.raw(original,row['address'],20))
        if list(words)!=row['words'] or elf.raw(original,words[4],words[1]).hex()!=row['default_hex']:raise ValueError('Original default row differs')
        defaults[words[0]]=(words[3],int.from_bytes(bytes.fromhex(row['default_hex']),'little'))
    if defaults!={0x11:(0x5f8,1),0x1e:(0x5fc,0),0x1f:(0x618,255),0x27:(0x610,0x3ffff)}:raise ValueError('Unexpected default metadata')
    for key,address,value in [('core_event',0x1c28b0+0xbc,0x14e434),('core_hit',0x1c28b0+0xd8,0x14eb40),('composite_parent',0x1c2bb0,0x1c28b0),('composite_event',0x1c2bb0+0xbc,0x150d78),('composite_hit_sentinel',0x1c2bb0+0xd8,0x14b6c8),('button_base_event_sentinel',0x1c42c4,0x14b6c8)]:
        if metadata[key]!=value or struct.unpack('<I',elf.raw(original,address,4))[0]!=value:raise ValueError('Unexpected callback metadata')
    obj=HERE/'native/target/hit.obj';pin(obj,target['object_sha256'])
    if obj.stat().st_size!=target['object_bytes']:raise ValueError('Target object size differs')
    for folder in ('initial_input_contract','cursor_routing_contract'):
        # Cross-reference claims retain their immutable evidence manifest. The
        # source words executed here are also checked directly above.
        for name in ('handoff.json','INPUT_CONTRACT.md','CONTRACT.md','verification.json'):
            path=HERE.parent/folder/name
            if path.is_file():pin(path,sha(path))
    for path in HERE.rglob('*'):
        if path.is_file() and path.name!='handoff.json' and not any(part in ('cache','settings','__pycache__') for part in path.relative_to(HERE).parts):pin(path,sha(path))
    output=dict(status='frozen',files=dict(sorted(files.items())),source_routines=len(source['ranges']),source_bytes=sum(r['bytes'] for r in source['ranges']),native_tests=native['tests'],native_cases=native['native_cases'],native_boundaries=native['native_boundaries'],native_original_calls=native['original_calls'],native_original_instructions=native['original_instructions'],tree_tests=tree['tests'],tree_cases=tree['cases'],tree_original_calls=tree['source_calls'],tree_original_instructions=tree['original_instructions'],xbox_object_sha256=target['object_sha256'],xbox_object_bytes=target['object_bytes'],xbox_maximum_static_frame_bytes=target['maximum_static_frame_bytes'],emulator_executed=False,scope='Source-backed geometry, eligibility and borrowed leaf-route adapter. Original composite-tree instruction traces are evidence; native tree ownership, class resolution, FIFO, timers, core/button callbacks and frame/input integration remain explicit boundaries.')
    with destination.open('x',encoding='utf-8',newline='\n') as file:json.dump(output,file,indent=2);file.write('\n')
    print(json.dumps({k:v for k,v in output.items() if k!='files'},indent=2));print('file_count='+str(len(files)));print('handoff_sha256='+sha(destination))
if __name__=='__main__':main()
