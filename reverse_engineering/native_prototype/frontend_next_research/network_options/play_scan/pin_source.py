"""Pin source words, relocations, original literals and bounded scanner exports."""
from pathlib import Path
import csv,hashlib,json,re,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def bodies(path):
    text=path.read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
    return {int(m[1],16):text[m.start():heads[i+1].start()if i+1<len(heads)else len(text)]for i,m in enumerate(heads)}
def at_va(raw,va,n):
    off=struct.unpack_from('<I',raw,28)[0];size,count=struct.unpack_from('<HH',raw,42)
    for i in range(count):
        typ,fileoff,addr,_,length,*_=struct.unpack_from('<8I',raw,off+i*size)
        if typ==1 and addr<=va and va+n<=addr+length:return raw[fileoff+va-addr:fileoff+va-addr+n]
    raise ValueError(hex(va))
def save(path,data):
    if isinstance(data,str):data=data.encode()
    if path.exists():assert path.read_bytes()==data, f'Preserve existing source evidence: {path}'
    else:path.write_bytes(data)
def main():
    out=HERE/'source';out.mkdir(exist_ok=True);inputs={};functions=[]
    def read(relative):
        p=ROOT/relative;data=p.read_bytes();inputs[relative]=sha(data);return data
    setup=read('module_research/recovered_AUT/SETUP.REL')
    elf=read('native_prototype/front_end_fidelity/source_work/SETUP.analysis.elf')
    ps=json.loads(read('native_prototype/front_end_fidelity/source_work/SETUP.analysis.patches.json'))
    patches={p['source_offset']:p for p in ps if p['module']=='SETUP'}
    old=json.loads(read('native_prototype/frontend_next_research/source_evidence.json'))
    assert sha(setup)==old['original_rel_sha256'] and sha(elf)==old['analysis_elf_sha256']
    for va,size in ((0x4152d8,0x2b4),(0x415590,0x230)):
        original=setup[va-0x400000:va-0x400000+size];norm=at_va(elf,va,size);changes=[]
        for i in range(0,size,4):
            value=struct.unpack_from('<I',original,i)[0];p=patches.get(va-0x400000+i)
            if p:assert p['old_word']==value;value=p['new_word'];changes.append(p)
            assert struct.unpack_from('<I',norm,i)[0]==value
        stem=f'setup_{va:08x}';save(out/(stem+'.original.bin'),original);save(out/(stem+'.analysis.bin'),norm)
        pseudocode=read(f'native_prototype/frontend_next_research/{va:08x}.analysis.c')
        save(out/(stem+'.c'),pseudocode)
        functions.append(dict(module='SETUP',address=va,bytes=size,original_sha256=sha(original),analysis_sha256=sha(norm),relocations=changes))
    boot=read('extracted/SLUS_207.44');assert sha(boot)=='40909bc57f83be237a5dbbaef1ca935c98188fddfa4ffc715039e1d3307fdcd2'
    boot_decomp=ROOT/'decompiled/boot/decompiled.c';read('decompiled/boot/decompiled.c');b=bodies(boot_decomp)
    for va,size in ((0x102620,188),(0x1026e0,104),(0x102748,100)):
        raw=at_va(boot,va,size);stem=f'boot_{va:08x}';save(out/(stem+'.bin'),raw);save(out/(stem+'.c'),b[va])
        functions.append(dict(module='BOOT',address=va,bytes=size,original_sha256=sha(raw)))
    for module,directories,expected in (
        ('EZNETCNF',['eznetcnf_export'],'cc0ae42bcceb602d4195896e17257fa2c4937520546d580e32ce4d9effcef761'),
        ('NETCNF',[f'netcnf_export_0{i}'for i in range(1,5)],'77b1bc3ee298cac40f7db973b19b1e5a995a28bddda0927510152dfbd80e3fc5')):
        raw=read(f'extracted/MODULES/{module}.IRX');assert sha(raw)==expected
        seen=set()
        for directory in directories:
            d=HERE/directory
            for p in d.iterdir():
                if p.is_file():inputs[str(p.relative_to(ROOT))]=sha(p.read_bytes())
            rows=list(csv.DictReader((d/'functions.tsv').open(),delimiter='\t'));c=bodies(d/'decompiled.c')
            instructions=list(csv.DictReader((d/'instructions.tsv').open(),delimiter='\t'))
            for item in instructions:
                a=int(item['address'],16);assert bytes.fromhex(item['bytes'])==raw[0xa0+a:0xa4+a],(module,item)
            for item in rows:
                a=int(item['address'],16);n=int(item['body_bytes'])
                if a in seen or n<=8:continue
                seen.add(a);code=raw[0xa0+a:0xa0+a+n];stem=f'{module.lower()}_{a:08x}'
                save(out/(stem+'.bin'),code);save(out/(stem+'.c'),c[a])
                checked=sum(a<=int(i['address'],16)<a+n for i in instructions)
                functions.append(dict(module=module,address=a,bytes=n,original_sha256=sha(code),listing_words_checked=checked))
        # Import/export header and all original data retain exact file-relative
        # evidence even where Ghidra labels infer a misleading C type.
        save(out/(module.lower()+'.original.irx'),raw)
    words=read('native_prototype/front_end_fidelity/asset_work/WORDS.original.txt').decode('utf-8-sig').splitlines()
    selected={hex(i):words[i-1]for i in (0x2ff,0x30f,0x326,0x3d8,0x6ee)}
    assert setup[0x83820:0x83825]==b'mc0:\0'
    report=dict(inputs=inputs,functions=functions,original_scan_device='mc0:',
                separator_hex=setup[0x837e8:0x837eb].hex(),original_words=selected,
                mismatched_words=0,original_external_service_execution=False,full_ps2_execution=False,
                limit='Original bytes and relocated EE instructions are pinned. Ghidra pseudocode is analysis, not original buildable source; IOP imports remain external.')
    save(HERE/'source_evidence.json',json.dumps(report,indent=2)+'\n')
    print(json.dumps({'functions':len(functions),'source_inputs':len(inputs),'mismatched_words':0}))
if __name__=='__main__':main()
