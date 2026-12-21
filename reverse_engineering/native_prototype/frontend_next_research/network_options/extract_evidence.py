"""Pin the disc-backed Network Setup handoff without modifying release inputs."""
from pathlib import Path
import hashlib,json,re,struct
from inspect_source import bodies,BASE,ROOT
HERE=Path(__file__).resolve().parent
def sha(data):return hashlib.sha256(data).hexdigest()
def elf_offset(data,va,size):
    phoff=struct.unpack_from('<I',data,28)[0]
    phsize,count=struct.unpack_from('<HH',data,42)
    for i in range(count):
        typ,off,addr,_,filesz,*_=struct.unpack_from('<8I',data,phoff+i*phsize)
        if typ==1 and addr<=va and va+size<=addr+filesz:return off+va-addr
    raise ValueError(f'Unmapped ELF range {va:x}+{size:x}')
def split_functions(path):
    text=path.read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
    return {m[1]:text[m.start():heads[i+1].start() if i+1<len(heads) else len(text)] for i,m in enumerate(heads)}
def sizes(path):
    return {int(c[0],16):int(c[2]) for line in path.read_text().splitlines()[1:] if len(c:=line.split('\t'))>=3}
def write(path,data):
    if isinstance(data,str):data=data.encode()
    if path.exists() and path.read_bytes()!=data:raise RuntimeError(f'Refusing changed evidence: {path}')
    path.write_bytes(data)
def main():
    out=HERE/'source';out.mkdir(exist_ok=True)
    rel_path=ROOT/'module_research/recovered_AUT/SETUP.REL';rel=rel_path.read_bytes()
    boot_path=ROOT/'extracted/SLUS_207.44';boot=boot_path.read_bytes()
    normalized_path=BASE/'SETUP.analysis.elf';normalized=normalized_path.read_bytes()
    patch_path=BASE/'SETUP.analysis.patches.json';patches=json.loads(patch_path.read_text())
    ps={(p['module'],p['source_offset']):p for p in patches}
    size_map=sizes(BASE/'decompiled/functions.tsv');size_map.update(sizes(BASE/'decompiled_callbacks/functions.tsv'))
    setup_bodies=bodies();boot_bodies=split_functions(ROOT/'decompiled/boot/launcher_focus.c')
    boot_sizes=sizes(ROOT/'decompiled/boot/functions.tsv')
    specs=[('SETUP',v) for v in [0x400100,0x401000,0x4014f0,0x401658,0x4046c0,0x404710,0x406720,0x414e38,0x414fd0,0x4152d8,0x415590]]
    specs += [('BOOT',v) for v in [0x100200,0x1012d0,0x101628,0x101f20]]
    # Include the established UnloadRels function by its name, avoiding guessed size.
    specs=[s for s in specs if s!=('BOOT',0x101f20)]
    unload=next(int(v,16) for v,b in boot_bodies.items() if b.splitlines()[0].endswith('VILauncher::UnloadRels ===== */'))
    specs.append(('BOOT',unload))
    rows=[]
    for module,va in specs:
        size=(size_map if module=='SETUP' else boot_sizes)[va]
        original=rel if module=='SETUP' else boot
        original_off=va-0x400000 if module=='SETUP' else elf_offset(boot,va,size)
        norm_off=elf_offset(normalized,va,size)
        raw=original[original_off:original_off+size];norm=normalized[norm_off:norm_off+size]
        relocations=[]
        for i in range(0,size,4):
            old=struct.unpack_from('<I',raw,i)[0];patch=ps.get((module,original_off+i))
            if patch:
                assert patch['old_word']==old
                relocations.append(patch)
            assert struct.unpack_from('<I',norm,i)[0]==(patch['new_word'] if patch else old)
        stem=f'{module.lower()}_{va:08x}'
        write(out/(stem+'.original_mips.bin'),raw);write(out/(stem+'.analysis_mips.bin'),norm)
        body=(setup_bodies if module=='SETUP' else boot_bodies)[f'{va:08x}']
        write(out/(stem+'.analysis.c'),body)
        rows.append(dict(module=module,va=f'0x{va:08x}',original_offset=original_off,size=size,
                         original_sha256=sha(raw),analysis_sha256=sha(norm),pseudocode_sha256=sha(body.encode()),relocations=relocations))
    def c_string(data,va):
        off=elf_offset(data,va,1);end=data.index(b'\0',off)
        return dict(va=hex(va),file_offset=off,text=data[off:end].decode('ascii'),bytes_sha256=sha(data[off:end+1]))
    nt_path=ROOT/'extracted/NTGUI2.ELF';nt=nt_path.read_bytes()
    assert sha(nt)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    strings=[c_string(boot,va) for va in [0x15a530,0x15a548,0x15a560]]
    nt_strings=[c_string(nt,va) for va in [0x4c7180,0x4c8140,0x4c8158,0x4c8168,0x4c8178,0x4c8188]]
    inputs=[rel_path,boot_path,normalized_path,patch_path,nt_path,ROOT/'iso_inventory.tsv',
            ROOT/'decompiled/boot/launcher_focus.c',ROOT/'decompiled/boot/functions.tsv',
            BASE/'decompiled/decompiled.c',BASE/'decompiled/functions.tsv',BASE/'decompiled_callbacks/decompiled.c',
            BASE/'decompiled_callbacks/functions.tsv',BASE/'frontend_focus.c',
            ROOT/'native_prototype/front_end_fidelity/native/title_input.hpp',
            ROOT/'vendor/nxdk/lib/xboxkrnl/xboxkrnl.h',ROOT/'vendor/nxdk/lib/net/nvnetdrv/nvnetdrv.c']
    report=dict(inputs=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in inputs],
                functions=rows,words_verified=sum(r['size']//4 for r in rows),mismatches=0,
                boot_literals=strings,ntgui_label_literals=nt_strings,original_execution=False,
                disclaimer='Pseudocode plus relocation-checked original words; external NTGUI control graph is not yet recovered.')
    write(HERE/'source_evidence.json',json.dumps(report,indent=2)+'\n')
    inventory=[]
    iso=ROOT.parent/'EverQuest - Online Adventures - Frontiers.iso'
    with iso.open('rb') as disc:
        for line in (ROOT/'iso_inventory.tsv').read_text().splitlines()[1:]:
            path,size,sector,magic=line.split('\t');size=int(size);sector=int(sector)
            if not (path=='/NTGUI2.ELF' or path.startswith('/NETGUI/')):continue
            disc.seek(sector*2048);raw=disc.read(size)
            assert len(raw)==size and raw[:len(bytes.fromhex(magic))].hex()==magic
            inventory.append(dict(disc_path=path,bytes=size,sector=sector,sha256=sha(raw)))
    assert next(r['sha256'] for r in inventory if r['disc_path']=='/NTGUI2.ELF')==sha(nt)
    write(HERE/'disc_inventory.json',json.dumps(dict(iso_path=str(iso),method='Read-only sector ranges from pinned inventory; NTGUI2 also matches extracted ELF.',files=inventory),indent=2)+'\n')
    print(json.dumps(dict(functions=len(rows),words_verified=report['words_verified'],mismatches=0,disc_files=len(inventory))))
if __name__=='__main__':main()
