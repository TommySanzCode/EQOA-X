"""Pin original navigation words and math helper branches without source edits."""
from pathlib import Path
import csv,hashlib,json,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];ELF=ROOT/'extracted/NTGUI2.ELF'
ELF_SHA='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
RANGES={0x106c60:0x34,0x106c98:0xa50,0x10a300:0x30,0x14ccc0:0x24,0x14cdd8:0x24,0x14d094:0x24,0x19ba68:0x508,0x19cad0:0x890,0x19ee80:0x24,0x19eea8:0x24}
DATA={0x4f7b00:20,0x5014d0:4,0x500f00:8}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def original():
    data=ELF.read_bytes();assert sha(data)==ELF_SHA;return data
def offset(data,address,size):
    table=struct.unpack_from('<I',data,28)[0];stride,count=struct.unpack_from('<HH',data,42)
    for n in range(count):
        kind,pos,base,_,length,_,_,_=struct.unpack_from('<8I',data,table+n*stride)
        if kind==1 and base<=address and address+size<=base+length:return pos+address-base
    raise ValueError(('Unbacked source',hex(address),size))
def raw(data,address,size):return data[offset(data,address,size):offset(data,address,size)+size]
def build():
    data=original();source=HERE/'source';source.mkdir(exist_ok=True);listings={}
    inputs=[HERE/'export_01/instructions.tsv',HERE.parent/'initial_input_contract/export_03/instructions.tsv']
    for path in inputs:
        for row in csv.DictReader(path.read_text().splitlines(),delimiter='\t'):
            a=int(row['address'],16);payload=bytes.fromhex(row['bytes']);assert payload==raw(data,a,len(payload));listings[a]=row
    rows=[]
    for address,size in RANGES.items():
        payload=raw(data,address,size);dest=source/f'{address:08x}.bin';dest.write_bytes(payload)
        lines=[listings[a]for a in sorted(listings)if address<=a<address+size]
        tsv='address\tbytes\tassembly\n'+''.join(r['address']+'\t'+r['bytes']+'\t'+r['assembly']+'\n'for r in lines)
        listing=source/f'{address:08x}.instructions.tsv';listing.write_text(tsv,newline='\n')
        rows.append(dict(address=address,bytes=size,sha256=sha(payload),instructions=len(lines),listing_sha256=sha(listing.read_bytes()),unexported_addresses=[hex(a)for a in range(address,address+size,4)if a not in listings]))
    dat=[]
    for address,size in DATA.items():
        payload=raw(data,address,size);(source/f'{address:08x}.data.bin').write_bytes(payload);dat.append(dict(address=address,bytes=size,sha256=sha(payload)))
    proof=dict(elf_sha256=ELF_SHA,functions=rows,data=dat,input_pins={str(p.relative_to(ROOT)):sha(p.read_bytes())for p in inputs},scope='Every interpreted instruction must have a verified exported word; raw enclosing ranges do not imply contiguous Ghidra function bodies.')
    (HERE/'source_evidence.json').write_text(json.dumps(proof,indent=2)+'\n');return proof
def program():
    data=original();proof=json.loads((HERE/'source_evidence.json').read_text());words={}
    for row in proof['functions']:
        address=row['address'];payload=(HERE/'source'/f'{address:08x}.bin').read_bytes();assert sha(payload)==row['sha256']and payload==raw(data,address,row['bytes'])
        listing=HERE/'source'/f'{address:08x}.instructions.tsv';assert sha(listing.read_bytes())==row['listing_sha256']
        for r in csv.DictReader(listing.read_text().splitlines(),delimiter='\t'):
            a=int(r['address'],16);w=bytes.fromhex(r['bytes']);assert w==raw(data,a,4);words[a]=int.from_bytes(w,'little')
    for row in proof['data']:
        payload=(HERE/'source'/f'{row["address"]:08x}.data.bin').read_bytes();assert sha(payload)==row['sha256']and payload==raw(data,row['address'],row['bytes'])
    return data,words
if __name__=='__main__':
    r=build();print(json.dumps(dict(functions=len(r['functions']),verified_instructions=sum(x['instructions']for x in r['functions']),elf_sha256=r['elf_sha256'])))
