"""Exact-address task words, independently checked against the original ELF."""
from pathlib import Path
import csv,hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'animation_contract'))
from original_integer import Machine,signed,MASK
from source_pin import raw,ELF,IDENTITY,program

# Explicit final JR delay-slot/adjacent-function bounds. Ghidra's body_bytes is
# not used as a linear span; exported address holes remain separately recorded.
RANGES={0x117478:0x48,0x117590:0xa0,0x117758:0x68,0x117838:0x44,
 0x117de0:0x88,0x117e68:0x20,0x117e88:0x1c,0x117ea8:0x118,
 0x117fc0:0xc8,0x118088:0x80,0x118108:0x78,0x118180:0x70,
 0x1181f0:0xd0,0x1182c0:0x6c,0x137530:0xf4,0x140218:0x1c}
SHARED=[0x11aa50,0x11aab0,0x11a988,0x11a9f8,0x11aad8,0x109dc0]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def export():
    assert sha(ELF)==IDENTITY;data=ELF.read_bytes();rows={};pins={}
    for p in (HERE/'export_01/instructions.tsv',HERE/'export_02/instructions.tsv'):
        pins[str(p)]=sha(p)
        for row in csv.DictReader(p.read_text().splitlines(),delimiter='\t'):
            a=int(row['address'],16);assert bytes.fromhex(row['bytes'])==raw(data,a,4)
            if a in rows:assert rows[a]['bytes']==row['bytes']
            rows[a]=row
    folder=HERE/'source_v2';folder.mkdir(exist_ok=False);entries=[]
    for address,count in RANGES.items():
        payload=raw(data,address,count);p=folder/f'{address:08x}.bin';p.write_bytes(payload)
        covered=[a for a in range(address,address+count,4) if a in rows]
        missing=[a for a in range(address,address+count,4) if a not in rows]
        listing=folder/f'{address:08x}.tsv'
        listing.write_text('address\tbytes\tassembly\n'+''.join(f'{a:08x}\t{rows[a]["bytes"]}\t{rows[a]["assembly"]}\n' for a in covered))
        entries.append(dict(address=address,bytes=count,sha256=sha(p),listing_sha256=sha(listing),
                            exported_addresses=covered,unexported_addresses=missing))
    proof=dict(elf=str(ELF),elf_sha256=IDENTITY,ranges=entries,export_pins=pins,
       scope='Exported words verified against ELF. Missing words are exact ELF bytes within explicit adjacent-function/delay-slot spans, listed separately; no decompiler source or body-byte linearization.')
    (HERE/'source_evidence_v2.json').write_text(json.dumps(proof,indent=2)+'\n')
    print([(hex(r['address']),[hex(a) for a in r['unexported_addresses']]) for r in entries if r['unexported_addresses']])
def load():
    proof=json.loads((HERE/'source_evidence_v2.json').read_text());assert sha(ELF)==IDENTITY
    data=ELF.read_bytes();words=program(SHARED)
    for p,digest in proof['export_pins'].items():assert sha(p)==digest
    for r in proof['ranges']:
        a=r['address'];p=HERE/'source_v2'/f'{a:08x}.bin';b=p.read_bytes()
        assert sha(p)==r['sha256'] and b==raw(data,a,r['bytes'])
        assert sha(HERE/'source_v2'/f'{a:08x}.tsv')==r['listing_sha256']
        for offset in range(0,len(b),4):words[a+offset]=struct.unpack_from('<I',b,offset)[0]
    return words
if __name__=='__main__':export()
