"""Read-only independent byte check of the initial-background call context."""
from pathlib import Path
import csv,hashlib,json,struct

HERE=Path(__file__).resolve().parent
NETWORK=HERE.parent
ROOT=HERE.parents[3]
ELF=ROOT/'extracted/NTGUI2.ELF'

def sha(data):return hashlib.sha256(data).hexdigest()

def main():
    raw=ELF.read_bytes()
    assert sha(raw)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    offset=struct.unpack_from('<I',raw,28)[0]
    size,count=struct.unpack_from('<HH',raw,42)
    segments=[struct.unpack_from('<8I',raw,offset+i*size)for i in range(count)]
    def read(address,length):
        segment=next(s for s in segments if s[0]==1 and s[2]<=address and address+length<=s[2]+s[4])
        start=segment[1]+address-segment[2]
        return raw[start:start+length]
    ranges={
        'initial_screen/export_01/instructions.tsv':[(0x1023f0,0x102410),(0x10269c,0x10273c)],
        'initial_screen/export_02/instructions.tsv':[(0x11b810,0x11b870)],
        'initial_screen/export_03/instructions.tsv':[(0x11ba68,0x11ba9c),(0x11baa0,0x11bba8)],
        'background_native/export_01/instructions.tsv':[
            (0x10e200,0x10e320),(0x10e4c0,0x10e4f4),(0x10e4f8,0x10e510),(0x10e7b0,0x10e7f4),
            (0x118350,0x11844c),(0x118450,0x118518)],
        'background_native/export_02/instructions.tsv':[
            (0x1196d0,0x119780),(0x1198b0,0x1198ec),(0x119acc,0x119b64)]}
    selected=[];pins={str(ELF):sha(raw)}
    for name,spans in ranges.items():
        path=NETWORK/name;pins[str(path)]=sha(path.read_bytes())
        listing={int(r['address'],16):r for r in csv.DictReader(path.open(),delimiter='\t')}
        for start,end in spans:
            for address in range(start,end,4):
                row=listing[address];word=read(address,4)
                assert word==bytes.fromhex(row['bytes'])
                selected.append(dict(address=address,hex=word.hex(),assembly=row['assembly'],listing=name))
    strings={0x4c0cb8:'cdrom0:\\NETGUI\\BG.RGB;1',0x4f8d48:'BG::Alpha0',
             0x4f8d88:'BG::ScrollDir0',0x4f8dc8:'BG::Path0',0x4fa7f0:'BG::Path0',
             0x4fa810:'BG::Alpha0',0x4fa830:'BG::ScrollDo0',0x4fa850:'BG::ScrollDir0'}
    for address,value in strings.items():assert read(address,len(value)+1)==value.encode()+b'\0'
    asset=NETWORK/'background_native/assets/BG.RGB';data=asset.read_bytes()
    assert len(data)==640*448*3 and sha(data)=='94e34e919624a41a988f382d1168ad677fcfca0d32c123841d11ceeb57f595f2'
    for path in (asset,NETWORK/'background_native/background.hpp',NETWORK/'background_native/background.cpp',Path(__file__)):
        pins[str(path)]=sha(path.read_bytes())
    result=dict(status='passed',verified_original_instruction_words=len(selected),mismatches=0,
        source_pins=pins,strings=[dict(address=a,value=v)for a,v in strings.items()],
        instructions=selected,
        limit='Independent static byte/call-argument review, not instruction execution or renderer/framebuffer equivalence.')
    out=HERE/'review_source.json';encoded=(json.dumps(result,indent=2)+'\n').encode()
    if out.exists():assert out.read_bytes()==encoded,'Preserve prior review; use a versioned new report if inputs change'
    else:out.write_bytes(encoded)
    print(json.dumps({k:v for k,v in result.items()if k not in('source_pins','strings','instructions')}))

if __name__=='__main__':main()
