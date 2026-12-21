"""Original bitmap origin + initial viewport + container packets, not raster proof."""
from pathlib import Path
import csv,hashlib,json,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
FROZEN=HERE.parent/'background_widget_contract'
sys.path.insert(0,str(FROZEN))
from source_tools import original,offset,sha,program as frozen_program
from test_contract import Machine,OBJ,GP,setup_bitmap
REQUIRED={
    'CONTRACT.md':'e5b196452b9a4d83296c3a03f20993f08ffd019f57c42fb5cbcd5aefb2361a8a',
    'source_evidence.json':'bc1255bad21120e7b120b32eee01940b56bb508f647494cabe1723609f758faa',
    'verification.json':'fef9f85a916928e4ce1124dee9c7f1cb04d52e6b853af453f9215b8c124e2524'}
def source():
    assert all(sha((FROZEN/name).read_bytes())==s for name,s in REQUIRED.items())
    raw=original();words={};assembly={};exports={}
    for index in (1,2,3):
        folder=HERE/f'export_{index:02d}';exports[str(folder.relative_to(HERE))]={name:sha((folder/name).read_bytes())for name in('instructions.tsv','functions.tsv','decompiled.c')}
        for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
            a=int(row['address'],16);b=bytes.fromhex(row['bytes']);pos=offset(raw,a,len(b));assert raw[pos:pos+len(b)]==b and len(b)==4
            w=int.from_bytes(b,'little');assert a not in words or words[a]==w;words[a]=w;assembly[w]=row['assembly'].lstrip('_')
    # Early exploratory exports selected store-site addresses inside routines.
    # Their auto-created names are not true entries. Only actual metadata-
    # backed entries in the explicit ranges below are executed.
    ranges=((0x14d3a4,0x14d5bc),(0x171d00,0x171e00),(0x15065c,0x1506bc),(0x1507ec,0x150930))
    p={a:w for a,w in words.items()if any(lo<=a<hi for lo,hi in ranges)}
    more,ma=frozen_program((0x15e884,0x15ec5c));p.update(more);assembly.update(ma)
    return p,assembly,exports,len(words)
def main():
    p,a,exports,wordcount=source();cases=steps=0;results=[]
    root=0x60000
    for bank in (0,1):
        for phase_storage in (0,1):
            m=Machine(p,a);setup_bitmap(m,bank=bank);m.store(GP-0x78e0,4,640);m.store(GP-0x78dc,4,448);calls=[]
            def api(t):
                assert t in(0x16f838,0x14d998),hex(t);calls.append(t)
            m.api=api;_,n=m.invoke(0x14d3a4,OBJ);steps+=n
            assert calls==[0x16f838,0x16f838,0x14d998]
            assert(m.load(OBJ+0x4dc,4),m.load(OBJ+0x4e0,4))==(0x6c00,0x7200)
            for addr,v in((0x1cb6a8,0),(0x1cb6c0,640),(0x1cb6c4,448),(0x1cb6c8,2048),(0x1cb6cc,2048),(0x1cb6d0,phase_storage)):m.store(addr,4,v)
            _,n=m.invoke(0x171d00,0x502f18,0x502f1c,0x502f00);steps+=n
            assert[m.load(x,4)for x in(0x502f18,0x502f1c,0x502f00)]==[0x6c00,0x7200,0]
            for addr,v in((root+0x4ec,bank),(root+0x828,0),(root+0x82c,0),(root+0x834,0),(root+0x83c,448*16),(0x502f28,0)):m.store(addr,4,v)
            _,n=m.invoke(0x15065c,root);steps+=n;_,n=m.invoke(0x1507ec,root);steps+=n
            packet=root+bank*0xa0+0x690
            origin=(m.load(packet+0x10,2),m.load(packet+0x14,2));assert origin==(0x6c00,0x7200)
            for strip in range(9):
                m.store(OBJ+0x5a4,4,strip*56*16);_,n=m.invoke(0x15e884,OBJ);steps+=n
                actual=[(m.load(OBJ+bank*0x170+0xc50+i*0x30,2)-origin[0],m.load(OBJ+bank*0x170+0xc52+i*0x30,2)-origin[1])for i in range(4)]
                assert actual==[(0,strip*896),(0,(strip+1)*896),(10240,strip*896),(10240,(strip+1)*896)]
                cases+=1
            results.append(dict(bank=bank,stored_phase=phase_storage,effective_field=0,xyoffset=list(origin),bitmap_base=[m.load(OBJ+0x4dc,4),m.load(OBJ+0x4e0,4)]))
    raw=original();literal_rows=[]
    for address,size,label in((0x1c290c,4,'stCore final initializer pointer'),(0x1c2944,4,'stCore origin setter pointer')):
        pos=offset(raw,address,size);b=raw[pos:pos+size];literal_rows.append(dict(address=address,label=label,hex=b.hex(),sha256=sha(b)))
    pins={str(path.relative_to(ROOT)):sha(path.read_bytes())for path in(Path(__file__),FROZEN/'source_tools.py',FROZEN/'test_contract.py',FROZEN/'source_evidence.json',FROZEN/'verification.json',HERE.parent/'font_render_contract/source_evidence.json',HERE.parent/'font_render_contract/verification.json')}
    report=dict(status='passed',original_elf_sha256=sha(raw),checked_original_words=wordcount,original_cases=cases,original_instructions=steps,mismatches=0,results=results,literals=literal_rows,exports=exports,source_pins=pins,
        limits='Original constructor origin assignment, viewport, untranslated container offset and bitmap geometry execute. Constructor interpolation/packet initializers observed; container translation0 and mode2 alternate-field flag0 follow pinned initial context. No complete widget tree, display scanout, GS gradients, texture filtering or raster proof. Exploratory mid-function export names are not claimed entries.')
    (HERE/'context_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','exports','results','literals')},indent=2))
if __name__=='__main__':main()
