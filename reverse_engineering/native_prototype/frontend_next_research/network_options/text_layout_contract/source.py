"""Individually verified instruction addresses for original text measurement."""
from pathlib import Path
import csv,hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus_navigation_contract'))
from source_pin import original,offset
def sha(raw):return hashlib.sha256(raw).hexdigest()
def listing():
    data=original();words={};assembly={};pins={};functions={}
    for folder in sorted(HERE.glob('export_*')):
        if not folder.is_dir():continue
        for name in ('functions.tsv','instructions.tsv','decompiled.c'):
            p=folder/name;pins[str(p.relative_to(HERE))]=sha(p.read_bytes())
        for row in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t'):
            functions[row['address']]=row
        for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
            a=int(row['address'],16);raw=bytes.fromhex(row['bytes']);assert len(raw)==4
            at=offset(data,a,4);assert data[at:at+4]==raw,hex(a)
            w=int.from_bytes(raw,'little');assert a not in words or words[a]==w
            words[a]=w;assembly[w]=row['assembly'].lstrip('_')
    return data,words,assembly,pins,functions
def pin():
    data,words,assembly,pins,functions=listing()
    payload=(json.dumps({f'{a:08x}':f'{w:08x}'for a,w in sorted(words.items())},indent=2)+'\n').encode()
    (HERE/'source_words.json').write_bytes(payload)
    report=dict(original_elf_sha256=sha(data),unique_original_words=len(words),exports=pins,
        functions=functions,source_words_sha256=sha(payload),scope='Only separately exported and byte-verified instruction addresses execute. Body byte counts do not define contiguous function extents.')
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(words=len(words),functions=len(functions))))
if __name__=='__main__':pin()
