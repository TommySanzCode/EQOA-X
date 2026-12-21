"""Pin font routines against the original NTGUI ELF and each exported instruction."""
from pathlib import Path
import json,re,struct
from extract_assets import HERE,ROOT,sha,save,elf_offset
def main():
    original=(ROOT/'extracted/NTGUI2.ELF').read_bytes();assert sha(original)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    out=HERE/'source';out.mkdir(exist_ok=True);functions={};verified=set();exports=[]
    # Two interior addresses were exploratory probes, not proven function
    # entries. Preserve their raw export but exclude them from source contracts.
    excluded={0x17f700,0x17f800}
    for folder in sorted(HERE.glob('export_[0-9][0-9]')):
        if not folder.is_dir():continue
        text=(folder/'decompiled.c').read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) .*? ===== \*/',text))
        bodies={int(m[1],16):text[m.start():heads[i+1].start()if i+1<len(heads)else len(text)]for i,m in enumerate(heads)}
        for line in (folder/'instructions.tsv').read_text().splitlines()[1:]:
            address,data,*_=line.split('\t');address=int(address,16);raw=bytes.fromhex(data);pos=elf_offset(original,address,len(raw));assert raw==original[pos:pos+len(raw)];verified.add(address)
        for line in (folder/'functions.tsv').read_text().splitlines()[1:]:
            address,name,size,*_=line.split('\t');address=int(address,16);size=int(size)
            if address in excluded or address in functions:continue
            pos=elf_offset(original,address,size);raw=original[pos:pos+size];stem=f'{address:08x}'
            save(out/(stem+'.bin'),raw)
            if address in bodies:save(out/(stem+'.analysis.c'),bodies[address].encode())
            functions[address]=dict(address=address,bytes=size,original_offset=pos,sha256=sha(raw),export=folder.name,pseudocode_sha256=sha(bodies[address].encode())if address in bodies else None)
        exports.append(dict(folder=folder.name,pins={p.name:sha(p.read_bytes())for p in(folder/'decompiled.c',folder/'functions.tsv',folder/'instructions.tsv')}))
    static=[]
    for address,size in[(0x35e008,12),(0x4ffdd0,0x50),(0x4f8e50,16),(0x4fc700,16)]:
        pos=elf_offset(original,address,size);raw=original[pos:pos+size];save(out/(f'{address:08x}.data.bin'),raw);static.append(dict(address=address,bytes=size,original_offset=pos,sha256=sha(raw)))
    record=dict(original_sha256=sha(original),functions=list(functions.values()),static=static,exports=exports,instructions_compared=len(verified),mismatches=0,
        excluded_interior_probes=[hex(v)for v in sorted(excluded)],limits='Pseudocode is analysis, not buildable original source. Binary extents follow exported body size; execution tests reject any path leaving their explicitly selected instruction map.')
    save(HERE/'source_evidence.json',(json.dumps(record,indent=2)+'\n').encode());print(json.dumps(dict(functions=len(functions),instructions_compared=len(verified),mismatches=0)))
if __name__=='__main__':main()
