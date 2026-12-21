"""Pin only reviewed original scheduler ranges, with exact instruction addresses."""
from pathlib import Path
import csv,hashlib,json,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];ELF=ROOT/'extracted/NTGUI2.ELF'
IDENTITY='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
# Explicit adjacent-function/last-delay-slot bounds; never body_bytes as a span.
RANGES={0x104c38:0x40,0x104cd8:0xe8,0x104df0:0x9c,0x104e90:0x48,0x104ed8:0x2b0,
    0x105188:0x98,0x105220:0x330,0x105550:0x58,0x109dc0:0x3c,
    0x11a950:0x38,0x11a988:0x70,0x11a9f8:0x58,0x11aa50:0x60,0x11aab0:0x18,
    0x11aac8:0x10,0x11aad8:0x58,0x11c788:0x40,0x11c7c8:0xd0,
    0x136fe0:0x50,0x137030:0x40,0x137070:0x98,0x1386d8:0x10}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def raw(data,address,count):
    table=struct.unpack_from('<I',data,28)[0];stride,entries=struct.unpack_from('<HH',data,42)
    for i in range(entries):
        kind,pos,base,_,size,_,_,_=struct.unpack_from('<8I',data,table+i*stride)
        if kind==1 and base<=address and address+count<=base+size:return data[pos+address-base:pos+address-base+count]
    raise ValueError('Unbacked ELF range')
def build():
    assert sha(ELF)==IDENTITY;data=ELF.read_bytes();rows={}
    for listing in HERE.glob('export_*/instructions.tsv'):
        for row in csv.DictReader(listing.read_text().splitlines(),delimiter='\t'):
            address=int(row['address'],16)
            assert bytes.fromhex(row['bytes'])==raw(data,address,4)
            if address in rows:assert rows[address]['bytes']==row['bytes']
            rows[address]=row
    out=HERE/'source';out.mkdir(exist_ok=False);ranges=[]
    for address,count in RANGES.items():
        content=raw(data,address,count);path=out/f'{address:08x}.bin';path.write_bytes(content)
        selected=[a for a in range(address,address+count,4) if a in rows]
        listing=out/f'{address:08x}.tsv';listing.write_text('address\tbytes\tassembly\n'+''.join(f'{a:08x}\t{rows[a]["bytes"]}\t{rows[a]["assembly"]}\n' for a in selected))
        ranges.append(dict(address=address,bytes=count,sha256=sha(path),listing_sha256=sha(listing),verified_addresses=selected))
    report=dict(elf_sha256=IDENTITY,ranges=ranges,verified_words=sum(len(r['verified_addresses']) for r in ranges),
        export_pins={str(p):sha(p) for p in HERE.glob('export_*/**/*') if p.is_file()},
        scope='Exact original bytes/disassembly for scheduler and callbacks; no timing or GS emulation claim.')
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(report['verified_words'],'verified original words')
def program(addresses):
    proof=json.loads((HERE/'source_evidence.json').read_text());assert sha(ELF)==proof['elf_sha256'];data=ELF.read_bytes();result={}
    for a in addresses:
        row=next(r for r in proof['ranges'] if r['address']==a);p=HERE/'source'/f'{a:08x}.bin'
        assert sha(p)==row['sha256'] and p.read_bytes()==raw(data,a,row['bytes'])
        assert sha(HERE/'source'/f'{a:08x}.tsv')==row['listing_sha256']
        for pc in row['verified_addresses']:result[pc]=struct.unpack_from('<I',p.read_bytes(),pc-a)[0]
    return result
if __name__=='__main__':build()
