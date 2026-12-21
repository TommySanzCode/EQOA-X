"""Verify selected SETUP startup code against original REL plus known relocations."""
from pathlib import Path
import hashlib,importlib.util,json,re,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent.parent
ROOT=NATIVE.parent
BASE=NATIVE/'front_end_fidelity/source_work'
ADDRESSES={0x40e800,0x40e838,0x40e860,0x40e868,0x40e870,0x40e9e0,0x40ea48,
           0x40bc68,0x40bd10,0x40c028,0x40c060,0x40c368,0x40c6c0,0x40c790,0x40ca68,0x40cac0}
def sha(b):return hashlib.sha256(b).hexdigest()
spec=importlib.util.spec_from_file_location('sealed_defaults',NATIVE/'frontend_runtime/options_source/recover_defaults.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
elf=(BASE/'SETUP.analysis.elf').read_bytes();raw=(ROOT/'module_research/recovered_AUT/SETUP.REL').read_bytes()
segments=old.loads(elf)
patches={(p['module'],p['source_offset']):p for p in json.loads((BASE/'SETUP.analysis.patches.json').read_text())}
source=(BASE/'decompiled_callbacks/decompiled.c').read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',source))
bodies={int(m[1],16):source[m.start():heads[i+1].start() if i+1<len(heads) else len(source)] for i,m in enumerate(heads)}
records=[]
rows=(BASE/'decompiled_callbacks/functions.tsv').read_text().splitlines()[1:]
# Leaf callback was not given a Ghidra function in the sealed decompile set.
ADDRESSES.add(0x40c360)
rows.append('0040c360\tEulaKeyUp\t8')
bodies[0x40c360]='/* Original words03e00008 ac80263c: jr ra; sw zero,0x263c(a0). */\nvoid EulaKeyUp(void* self){ /* repeat_count=0; */ }\n'
for row in rows:
    c=row.split('\t');va=int(c[0],16);n=int(c[2])
    if va not in ADDRESSES:continue
    offset=va-0x400000;original=raw[offset:offset+n];assert len(original)==n
    _,normalized=old.at_va(elf,segments,va,n);relocations=[]
    for i in range(0,n,4):
        word=struct.unpack_from('<I',original,i)[0];p=patches.get(('SETUP',offset+i))
        if p:assert p['old_word']==word;word=p['new_word'];relocations.append(p)
        assert struct.unpack_from('<I',normalized,i)[0]==word
    (HERE/f'{va:08x}.analysis.c').write_text(bodies[va],encoding='utf-8')
    (HERE/f'{va:08x}.original_mips.bin').write_bytes(original)
    records.append({'va':hex(va),'bytes':n,'original_sha256':sha(original),'relocations':relocations})
assert {int(r['va'],16) for r in records}==ADDRESSES
instructions=[]
for row in (BASE/'decompiled_callbacks/instructions.tsv').read_text().splitlines():
    c=row.split('\t')
    try:va=int(c[0],16)
    except ValueError:continue
    if any(int(r['va'],16)<=va<int(r['va'],16)+r['bytes'] for r in records):instructions.append(row)
(HERE/'startup_instructions.tsv').write_text('\n'.join(instructions)+'\n',encoding='utf-8')
report={'original_rel_sha256':sha(raw),'analysis_elf_sha256':sha(elf),'functions':records,
        'words_checked':sum(r['bytes']//4 for r in records),'relocations_checked':sum(len(r['relocations']) for r in records),
        'mismatches':0,'original_execution':False,'target_execution':False}
(HERE/'startup_source_proof.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='functions'}))
