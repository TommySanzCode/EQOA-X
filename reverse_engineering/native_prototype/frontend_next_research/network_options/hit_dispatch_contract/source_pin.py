"""Pin exact original hit-dispatch routines and bounded event helpers read-only."""
from pathlib import Path
import csv,hashlib,importlib.util,json,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('cursor_original_elf',BASE/'initial_input_contract/source_pin.py')
elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf)
ADDRESSES=(1370884, 1370944, 1370596, 1379704, 1380228, 1380296, 1380488, 1380624, 1381068, 1381120, 1383660, 1372472, 1372512, 1369140, 1452384, 1381668, 1384348, 1384552, 1384812, 1385064, 1385312, 1372372, 1373800, 1374124, 1382724, 1382820, 1384168, 1383580, 1381808, 1382140, 1382368, 1382060, 1356132, 1363940)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def export_groups(folder):
    entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')}
    groups={};key=None
    for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
        address=int(row['address'],16)
        if address in entries:key=address;groups[key]=[]
        if key is not None:groups[key].append(row)
    return groups
def build():
    data=elf.original();groups={};inputs={}
    folders=[*sorted((BASE/'initial_input_contract').glob('export_[0-9][0-9]')),*sorted((BASE/'cursor_routing_contract').glob('export_[0-9][0-9]')),*sorted(HERE.glob('export_[0-9][0-9]'))]
    for folder in folders:
        if not (folder/'functions.tsv').is_file():continue
        found=export_groups(folder)
        for address,rows in found.items():
            if address in ADDRESSES:groups[address]=rows;inputs[str(folder/'instructions.tsv')]=sha(folder/'instructions.tsv');inputs[str(folder/'functions.tsv')]=sha(folder/'functions.tsv')
    source=HERE/'source';source.mkdir(exist_ok=False);records=[]
    for address in ADDRESSES:
        rows=groups[address];end=max(int(row['address'],16)+len(bytes.fromhex(row['bytes']))for row in rows)
        payload=elf.raw(data,address,end-address)
        for row in rows:
            if elf.raw(data,int(row['address'],16),len(bytes.fromhex(row['bytes'])))!=bytes.fromhex(row['bytes']):raise ValueError('Original disassembly differs')
        binary=source/f'{address:08x}.bin';listing=source/f'{address:08x}.tsv'
        binary.write_bytes(payload);listing.write_text('address\tbytes\tassembly\n'+''.join('\t'.join(row[k]for k in('address','bytes','assembly'))+'\n'for row in rows))
        records.append(dict(address=address,bytes=len(payload),binary=str(binary),sha256=sha(binary),listing=str(listing),listing_sha256=sha(listing),exported_addresses=[int(row['address'],16) for row in rows],unexported_addresses=sorted(set(range(address,end,4))-{int(row['address'],16) for row in rows})))
    inputs.update({str(elf.ELF):sha(elf.ELF),str(BASE/'initial_input_contract/source_pin.py'):sha(BASE/'initial_input_contract/source_pin.py'),str(BASE/'initial_input_contract/original_integer.py'):sha(BASE/'initial_input_contract/original_integer.py')})
    report=dict(schema=1,elf_sha256=elf.ELF_SHA,ranges=records,inputs=inputs,scope='Original bytes with exact word execution and explicit external service boundaries; no original hardware or whole widget-engine claim.')
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(routines=len(records),original_bytes=sum(r['bytes']for r in records))))
def program(addresses):
    evidence=json.loads((HERE/'source_evidence.json').read_text());data=elf.original();words={}
    for address in addresses:
        record=next(r for r in evidence['ranges']if r['address']==address);raw=Path(record['binary']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=record['sha256']or raw!=elf.raw(data,address,record['bytes']):raise ValueError('Pinned original code changed')
        words.update(zip(range(address,address+len(raw),4),struct.unpack('<'+'I'*(len(raw)//4),raw)))
    return data,words
if __name__=='__main__':build()
