"""Verify every exported instruction against the user's original executable."""
import json,re,struct
from source_tools import HERE,ROOT,original,offset,sha
def main():
    data=original();out=HERE/'source';out.mkdir(exist_ok=True);functions={};words={};exports=[]
    for folder in sorted(HERE.glob('export_[0-9][0-9]')):
        text=(folder/'decompiled.c').read_text();heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) .*? ===== \*/',text))
        bodies={int(m[1],16):text[m.start():heads[i+1].start()if i+1<len(heads)else len(text)]for i,m in enumerate(heads)}
        starts={int(line.split('\t')[0],16)for line in(folder/'functions.tsv').read_text().splitlines()[1:]};grouped={};current=None
        for line in(folder/'instructions.tsv').read_text().splitlines()[1:]:
            address,raw,*_=line.split('\t');address=int(address,16);raw=bytes.fromhex(raw);pos=offset(data,address,len(raw))
            assert raw==data[pos:pos+len(raw)],hex(address);words[address]=raw
            if address in starts:current=address
            assert current is not None;grouped.setdefault(current,[]).append(line)
        for line in(folder/'functions.tsv').read_text().splitlines()[1:]:
            address,name,size,*_=line.split('\t');address=int(address,16);size=int(size)
            if address in functions:continue
            pos=offset(data,address,size);raw=data[pos:pos+size];stem=f'{address:08x}'
            (out/(stem+'.bin')).write_bytes(raw)
            if address in bodies:(out/(stem+'.analysis.c')).write_text(bodies[address])
            listing=('address\tbytes\tassembly\n'+'\n'.join(grouped[address])+'\n').encode()
            (out/(stem+'.instructions.tsv')).write_bytes(listing)
            functions[address]=dict(address=address,bytes=size,original_offset=pos,sha256=sha(raw),export=folder.name,instructions=len(grouped[address]),instructions_sha256=sha(listing))
        exports.append(dict(folder=folder.name,pins={p.name:sha(p.read_bytes())for p in(folder/'decompiled.c',folder/'functions.tsv',folder/'instructions.tsv')}))
    static=[]
    for address,size in[(0x35e050,16),(0x4fee40,16),(0x4fd920,0xf0),(0x4fda10,32),(0x1cb6a0,0x50)]:
        pos=offset(data,address,size);raw=data[pos:pos+size];(out/(f'{address:08x}.data.bin')).write_bytes(raw)
        static.append(dict(address=address,bytes=size,original_offset=pos,sha256=sha(raw)))
    refs=[];reference_dir=ROOT/'native_prototype/frontend_iteration5/gs_source/references'
    manifest=json.loads((reference_dir/'manifest.json').read_text())
    for row in manifest['files']:
        if row['file']in('GSRegs.h','GSDrawScanline.cpp','GSRasterizer.cpp','GSRendererSW.cpp','GSVector4i.h'):
            assert sha((reference_dir/row['file']).read_bytes())==row['sha256'];refs.append(row)
    inherited=[]
    for folder,addresses,suffix in[('initial_screen',(0x102fd0,0x1023f0,0x11b810),'.original_mips.bin'),('font_recovery',(0x17f250,),'.bin')]:
        for address in addresses:
            base=HERE.parent/folder/'source';p=base/(f'{address:08x}'+suffix);raw=p.read_bytes();pos=offset(data,address,len(raw));assert raw==data[pos:pos+len(raw)]
            pseudo=base/f'{address:08x}.analysis.c'
            inherited.append(dict(address=hex(address),bytes=len(raw),original_offset=pos,source=str(p.relative_to(ROOT)),sha256=sha(raw),analysis=str(pseudo.relative_to(ROOT)),analysis_sha256=sha(pseudo.read_bytes())))
    report=dict(original_sha256=sha(data),functions=list(functions.values()),static=static,exports=exports,exported_instructions_compared=len(words),mismatches=0,references=refs,inherited_original_sources=inherited,
        limits='Exported function body extents may omit jump-table arms. Every exported instruction is checked separately; execution tests accept only explicitly included pinned words. Pseudocode is analysis, not original source.')
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(functions=len(functions),instructions=len(words),mismatches=0)))
if __name__=='__main__':main()
