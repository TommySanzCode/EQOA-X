"""Read-only union of already reviewed original startup and scheduler words."""
from pathlib import Path
import csv,hashlib,json,struct,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ANIMATION=BASE/'animation_contract'
sys.path.insert(0,str(ANIMATION))
from original_integer import Machine,signed
from source_pin import program,RANGES,raw,ELF,IDENTITY
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    assert sha(ELF)==IDENTITY;data=ELF.read_bytes();words=program(RANGES);pins={}
    selected={0x104dd8:0x14,0x11cc38:0xb30,0x1373b0:0xd8,0x14cf88:0x30}
    evidence=BASE/'initial_input_contract/source_evidence.json';proof=json.loads(evidence.read_text());pins[str(evidence)]=sha(evidence)
    for address,count in selected.items():
        binpath=BASE/'initial_input_contract/source_v2'/f'{address:08x}.code.bin'
        listing=BASE/'initial_input_contract/source_v2'/f'{address:08x}.instructions.tsv'
        entry=next(r for r in proof['ranges'] if r['kind']=='code' and r['address']==address)
        assert sha(binpath)==entry['sha256'] and sha(listing)==entry['instructions_sha256']
        assert binpath.read_bytes()==raw(data,address,count)
        for row in csv.DictReader(listing.read_text().splitlines(),delimiter='\t'):
            pc=int(row['address'],16);assert bytes.fromhex(row['bytes'])==raw(data,pc,4)
            value=struct.unpack('<I',bytes.fromhex(row['bytes']))[0]
            if pc in words:assert words[pc]==value
            words[pc]=value
        pins[str(binpath)]=sha(binpath);pins[str(listing)]=sha(listing)
    for address,count,folder in ((0x137108,0x218,'export_10'),(0x137358,0x54,'export_07')):
        listing=BASE/'initial_screen'/folder/'instructions.tsv';pins[str(listing)]=sha(listing)
        for row in csv.DictReader(listing.read_text().splitlines(),delimiter='\t'):
            pc=int(row['address'],16)
            if address<=pc<address+count:
                assert bytes.fromhex(row['bytes'])==raw(data,pc,4)
                words[pc]=struct.unpack('<I',bytes.fromhex(row['bytes']))[0]
        assert all(pc in words for pc in range(address,address+count,4))
    datas={}
    for address,count in ((0x4fa8c0,56),(0x1c0888,56)):
        datas[address]=raw(data,address,count)
    return words,datas,pins
