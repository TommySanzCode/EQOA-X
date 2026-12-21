"""Pin bounded original NTGUI input code and data; never modify the ELF/project."""
from pathlib import Path
import csv, hashlib, json, re, struct
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ELF = ROOT / 'extracted/NTGUI2.ELF'
ELF_SHA = 'c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
GP = 0x50a7f0

def sha(data): return hashlib.sha256(data).hexdigest()
def original():
    data = ELF.read_bytes()
    if sha(data) != ELF_SHA: raise ValueError('Original ELF hash mismatch')
    return data
def offset(data, address, count):
    table = struct.unpack_from('<I', data, 28)[0]
    stride, entries = struct.unpack_from('<HH', data, 42)
    for i in range(entries):
        kind, pos, base, _, length, _, _, _ = struct.unpack_from('<8I', data, table+i*stride)
        if kind == 1 and base <= address and address+count <= base+length:
            return pos+address-base
    raise ValueError(('Unbacked original range', hex(address), count))
def raw(data, address, count):
    pos = offset(data, address, count)
    return data[pos:pos+count]

# End bounds come from the original function index / adjacent routine entry.
# Slices with jump tables retain all original bytes, including unanalysed arms.
RANGES = {
    0x101010:0x88, 0x104240:0x1e8, 0x11c1e8:0x58, 0x11c240:0x1d0,
    0x11c410:0x28, 0x11c438:0x28, 0x11c460:0x10, 0x148620:0x1c,
    0x148658:0x10, 0x148668:0x10, 0x14f7ac:0x188, 0x14f0d4:0x64,
    0x14e434:0x3c4, 0x14ca54:0x94, 0x151524:0x60, 0x136d30:0x38,
    0x136d68:0x100, 0x136e68:0x178, 0x136fe0:0x50, 0x137030:0x40,
    0x137070:0x98, 0x137320:0x38, 0x1373b0:0xd8, 0x138138:0x520,
    0x106c98:0xa30, 0x11cc38:0xb30, 0x11d768:0x8b0,
    0x11c788:0x40, 0x104df0:0x9c, 0x105220:0x330,
    0x14cf88:0x30, 0x14cfb8:0x2c, 0x14f668:0x144, 0x151944:0x60,
    0x1519a4:0x60, 0x1516fc:0xe4, 0x1517e0:0xe4, 0x15216c:0x9c,
    0x151110:0x1bc, 0x162960:0x9c, 0x151ee8:0x74,
    0x1386d8:0x10, 0x104dd8:0x14,
}
DATA = {
    0x4c11c0:18, 0x4fa8c0:56, 0x4fa900:32, 0x4fa920:32, 0x4fcc70:44, 0x1c0888:56,
    0x1c2550:43*20, 0x1c6400:0x120, 0x1c4208:0x120,
    0x1c28b0:0x120, 0x1c2a20:0x150, 0x1c2d08:0x120,
    0x1c2bb0:0x120, 0x50348c:4, 0x502ed4:4,
    0x4f8860:16, 0x4fc700:16, 0x4fc6e0:16, 0x4f8810:16, 0x4c0cd0:16,
}

def build():
    data = original(); out = HERE/'source_v2'; out.mkdir(exist_ok=True)
    rows = []; listings = {}
    for folder in sorted(HERE.glob('export_[0-9][0-9]')):
        for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(), delimiter='\t'):
            addr = int(row['address'],16); word = bytes.fromhex(row['bytes'])
            if word != raw(data,addr,len(word)): raise ValueError('Disassembly does not match original')
            listings[addr] = row
    for kind, ranges in [('code', RANGES), ('data', DATA)]:
        for address, count in sorted(ranges.items()):
            payload = raw(data,address,count); dest=out/f'{address:08x}.{kind}.bin'
            if dest.exists() and dest.read_bytes()!=payload: raise ValueError('Existing evidence conflict')
            dest.write_bytes(payload)
            row = dict(kind=kind,address=address,bytes=count,sha256=sha(payload))
            if kind=='code':
                text='address\tbytes\tassembly\n'+''.join(f'{a:08x}\t{listings[a]["bytes"]}\t{listings[a]["assembly"]}\n' for a in range(address,address+count,4) if a in listings)
                listing=out/f'{address:08x}.instructions.tsv';listing.write_text(text,newline='\n')
                row['instructions_sha256']=sha(listing.read_bytes())
                row['undisassembled_addresses']=[hex(a) for a in range(address,address+count,4) if a not in listings]
            rows.append(row)
    result=dict(schema=1,elf=str(ELF),elf_sha256=ELF_SHA,gp=GP,ranges=rows,
        exports={p.relative_to(HERE).as_posix():sha(p.read_bytes()) for p in sorted(HERE.glob('export_*/**/*')) if p.is_file()},
        earlier_static_sources={p.relative_to(HERE.parent).as_posix():sha(p.read_bytes()) for p in [HERE.parent/'initial_screen/source_evidence.json',HERE.parent/'initial_screen/export_01/decompiled.c',HERE.parent/'initial_screen/export_02/decompiled.c',HERE.parent/'initial_screen/export_07/decompiled.c',HERE.parent/'initial_screen/export_08/decompiled.c']},
        scope='Original bytes and bounded static disassembly. Interior jump-table exports are slices, not independent C functions. No PS2 runtime or native parity claim.')
    (HERE/'source_evidence.json').write_text(json.dumps(result,indent=2)+'\n')
    return result

def program(addresses):
    proof=json.loads((HERE/'source_evidence.json').read_text()); data=original(); result={}
    for address in addresses:
        row=next(r for r in proof['ranges'] if r['kind']=='code' and r['address']==address)
        payload=(HERE/'source_v2'/f'{address:08x}.code.bin').read_bytes()
        if sha(payload)!=row['sha256'] or payload!=raw(data,address,row['bytes']): raise ValueError('Code pin mismatch')
        result.update(zip(range(address,address+len(payload),4),struct.unpack('<%dI'%(len(payload)//4),payload)))
    return result
if __name__=='__main__':
    report=build();print(json.dumps(dict(ranges=len(report['ranges']),elf_sha256=report['elf_sha256'])))
