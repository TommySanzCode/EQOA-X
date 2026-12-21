"""Read and pin the existing disc font/conversion extents; never modify the ISO."""
from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(path,data):
    if path.exists()and path.read_bytes()!=data:raise RuntimeError(f'Changed evidence: {path}')
    path.write_bytes(data)
def elf_offset(data,va,size):
    off=struct.unpack_from('<I',data,28)[0];stride,count=struct.unpack_from('<HH',data,42)
    for i in range(count):
        typ,pos,addr,_,length,*_=struct.unpack_from('<8I',data,off+i*stride)
        if typ==1 and addr<=va and va+size<=addr+length:return pos+va-addr
    raise ValueError(hex(va))
def main():
    out=HERE/'assets';out.mkdir(exist_ok=True)
    inventory=json.loads((HERE.parent/'disc_inventory.json').read_text());rows=[]
    with Path(inventory['iso_path']).open('rb')as disc:
        for row in inventory['files']:
            name=row['disc_path'].rsplit('/',1)[-1]
            if name not in('JAPANESE.PF','EUROPEAN.PF','JIS2UCS.BIN','UCS2JIS.BIN'):continue
            disc.seek(row['sector']*2048);raw=disc.read(row['bytes']);assert len(raw)==row['bytes']and sha(raw)==row['sha256'];save(out/name,raw);rows.append(row)
    elf=(ROOT/'extracted/NTGUI2.ELF').read_bytes();assert sha(elf)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    table=elf[elf_offset(elf,0x35e008,12):elf_offset(elf,0x35e008,12)+12];save(out/'0035e008.callbacks.bin',table)
    record=dict(assets=rows,ntgui_sha256=sha(elf),callback_table_va='0x35e008',callbacks=[hex(x)for x in struct.unpack('<3I',table)],callback_table_sha256=sha(table))
    save(HERE/'asset_evidence.json',(json.dumps(record,indent=2)+'\n').encode());print(json.dumps(record))
    for name in('JAPANESE.PF','EUROPEAN.PF'):
        raw=(out/name).read_bytes();print(name,raw[:0x60].hex(' '));n=struct.unpack_from('<I',raw,0x58)[0]
        for i in range(n):
            off=struct.unpack_from('<I',raw,0x5c+i*4)[0];print('face',i,hex(off),raw[off:off+0x50].hex(' '))
if __name__=='__main__':main()
