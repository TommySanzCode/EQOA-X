from pathlib import Path
import csv,hashlib,json,struct,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus_navigation_contract'))
from source_pin import original,offset
def sha(raw):return hashlib.sha256(raw).hexdigest()
def listing():
    data=original();words={};pins={}
    for folder in sorted(HERE.glob('export_*')):
        if not folder.is_dir():continue
        for name in('instructions.tsv','functions.tsv','decompiled.c'):pins[str((folder/name).relative_to(HERE))]=sha((folder/name).read_bytes())
        for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
            a=int(row['address'],16);raw=bytes.fromhex(row['bytes']);at=offset(data,a,4);assert len(raw)==4 and raw==data[at:at+4]
            w=int.from_bytes(raw,'little');assert a not in words or words[a]==w;words[a]=w
    return words,pins
def pin():
    words,pins=listing();report=dict(original_elf_sha256=sha(original()),words=len(words),exports=pins,scope='Individually verified factory/default/property dispatch and setter addresses. Exact execution ranges and service boundaries are declared by each test.')
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':pin()
