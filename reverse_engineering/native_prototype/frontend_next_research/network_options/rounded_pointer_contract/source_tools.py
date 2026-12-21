"""Pinned rounded-pointer original words, preserving frozen pane sources."""
from pathlib import Path
import csv,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('rounded_pane_sources',HERE.parent/'pane_geometry_contract/source_tools.py')
pane=importlib.util.module_from_spec(spec);spec.loader.exec_module(pane)
original=pane.original;offset=pane.offset;get=pane.get;sha=pane.sha
def listing():
    raw=original();words={};functions={};pins={}
    frozen=HERE.parent/'pane_geometry_contract/source_words.json';content=frozen.read_bytes()
    pins[str(frozen.relative_to(HERE.parent))]=sha(content)
    for a,w in json.loads(content).items():
        address=int(a,16);word=int(w,16);assert int.from_bytes(get(raw,address,4),'little')==word;words[address]=word
    for folder in sorted(HERE.glob('export_*')):
        if not folder.is_dir():continue
        for name in ('functions.tsv','instructions.tsv','decompiled.c'):
            p=folder/name;pins[str(p.relative_to(HERE))]=sha(p.read_bytes())
        for row in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t'):
            functions[row['address']]=dict(name=row['name'],body_bytes_metadata=int(row['body_bytes']))
        for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
            a=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert len(b)==4 and get(raw,a,4)==b
            word=int.from_bytes(b,'little');assert a not in words or words[a]==word;words[a]=word
    return raw,words,pins,functions
def pin():
    raw,words,pins,functions=listing();content=(json.dumps({f'{a:08x}':f'{w:08x}'for a,w in sorted(words.items())},indent=2)+'\n').encode()
    (HERE/'source_words.json').write_bytes(content)
    d=dict(original_elf_sha256=sha(raw),original_words=len(words),new_function_metadata=functions,inputs=pins,source_words_sha256=sha(content),limits='Every exported instruction checked against original ELF. Ghidra body counts are not assumed linear extents.')
    (HERE/'source_evidence.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(dict(words=len(words),functions=len(functions))))
if __name__=='__main__':pin()
