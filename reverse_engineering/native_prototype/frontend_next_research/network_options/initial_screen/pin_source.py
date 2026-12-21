"""Pin bounded NTGUI source and original initial-menu data; no game execution."""
from pathlib import Path
import bisect,hashlib,json,re,struct
from analyze_initial import HERE,ROOT,sha

ADDRESSES=[0x102fd0,0x104168,0x1023f0,0x11b810,0x11ba68,0x108dd8,0x11c490,0x11d768,
           0x136458,0x136d68,0x136d30,0x136e68,0x136bd8,0x136b78,0x110410,0x110468,
           0x1102f8,0x10f140,0x10f878,0x11b760,0x137108,
           0x10f808,0x108af0,0x14c93c,0x14ca54,0x17f250,0x18c640,0x18c650,
           0x18c720,0x18c760,0x18c9f8,0x1528b8]

def main():
    elf=ROOT/'extracted/NTGUI2.ELF';data=elf.read_bytes()
    assert sha(elf)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    phoff=struct.unpack_from('<I',data,28)[0];phsize,phcount=struct.unpack_from('<HH',data,42)
    segments=[struct.unpack_from('<8I',data,phoff+i*phsize)for i in range(phcount)]
    def read(a,n):
        for typ,off,start,_,size,*rest in segments:
            if typ==1 and start<=a and a+n<=start+size:return data[off+a-start:off+a-start+n]
        raise ValueError(hex(a))
    def text(a):return read(a,512).split(b'\0')[0].decode('ascii')
    functions={};inputs={};instruction_map={};function_starts=set()
    for folder in sorted(HERE.glob('export_*')):
        if not folder.is_dir():continue
        cp=folder/'decompiled.c';fp=folder/'functions.tsv';ip=folder/'instructions.tsv'
        for p in [cp,fp,ip]:inputs[str(p.relative_to(HERE))]=sha(p)
        code=cp.read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) .*? ===== \*/',code))
        bodies={int(h[1],16):code[h.start():heads[i+1].start()if i+1<len(heads)else len(code)]for i,h in enumerate(heads)}
        for line in ip.read_text().splitlines()[1:]:
            a,raw,*_=line.split('\t');a=int(a,16);b=bytes.fromhex(raw)
            assert read(a,len(b))==b,('Instruction differs from original ELF',hex(a))
            instruction_map[a]=b
        for line in fp.read_text().splitlines()[1:]:
            c=line.split('\t');a=int(c[0],16)
            function_starts.add(a)
            if a in ADDRESSES and a in bodies:functions[a]=(int(c[2]),bodies[a],str(folder.relative_to(HERE)))
    all_functions=sorted(function_starts|{int(line.split('\t')[0],16)for line in(HERE/'export_01/all_functions.tsv').read_text().splitlines()[1:]})
    source=HERE/'source';source.mkdir(exist_ok=True);rows=[]
    for a in ADDRESSES:
        size,body,origin=functions[a]
        # Preserve original bytes up to the next discovered function. Some
        # dispatcher jump-table arms are not reached by Ghidra's analysis; mark
        # every unanalysed address instead of calling it padding or source code.
        end=all_functions[bisect.bisect_right(all_functions,a)]
        assert size<=end-a<0x8000,(hex(a),size,end-a)
        raw=read(a,end-a);verified=0;gaps=[]
        for i in range(0,len(raw),4):
            if a+i in instruction_map:
                assert instruction_map[a+i]==raw[i:i+4];verified+=1
            else:gaps.append(hex(a+i))
        assert verified*4==size,(hex(a),verified*4,size)
        binary=source/f'{a:08x}.original_mips.bin';cp=source/f'{a:08x}.analysis.c'
        binary.write_bytes(raw);cp.write_bytes(body.encode())
        rows.append(dict(address=hex(a),bytes=len(raw),instruction_bytes=size,not_disassembled_addresses=gaps,
                         original_sha256=sha(binary),pseudocode_sha256=sha(cp),export=origin))
    labels=[]
    for id in range(0x8e,0x9b):
        slot=0x4c6aa0+id*4;pointer=struct.unpack('<I',read(slot,4))[0];s=text(pointer)
        labels.append(dict(id=id,table_slot=hex(slot),address=hex(pointer),text=s,
                           bytes_sha256=hashlib.sha256(s.encode()+b'\0').hexdigest()))
    ranges=[]
    for a,n,label in [(0x1b6000,36,'language_table_pointers'),(0x1c0888,56,'initial_menu_state_callbacks'),
                      (0x4fc6c0,32,'transparent_row_colors'),(0x4fc700,16,'unfocused_label_color')]:
        raw=read(a,n);p=source/f'{a:08x}.data.bin';p.write_bytes(raw)
        ranges.append(dict(address=hex(a),bytes=n,meaning=label,sha256=sha(p),hex=raw.hex()))
    report=dict(elf_sha256=sha(elf),functions=rows,source_words_verified=sum(r['instruction_bytes']//4 for r in rows),
                mismatches=0,english_labels=labels,data_ranges=ranges,analysis_inputs=inputs,
                source_scope='Original disc ELF bytes and bounded Ghidra interpretation. No NTGUI execution, network service or native display claimed.')
    report['generator_sha256']=sha(Path(__file__))
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(functions=len(rows),words=report['source_words_verified'],mismatches=0)))
if __name__=='__main__':main()
