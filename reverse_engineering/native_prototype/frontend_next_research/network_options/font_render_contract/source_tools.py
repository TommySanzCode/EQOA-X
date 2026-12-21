from pathlib import Path
import hashlib,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ELF=ROOT/'extracted/NTGUI2.ELF'
ELF_HASH='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
def sha(data):return hashlib.sha256(data).hexdigest()
def original():
    data=ELF.read_bytes();assert sha(data)==ELF_HASH;return data
def segments(data):
    pos=struct.unpack_from('<I',data,28)[0];stride,count=struct.unpack_from('<HH',data,42)
    for i in range(count):
        kind,offset,address,_,size,_,flags,_=struct.unpack_from('<8I',data,pos+i*stride)
        if kind==1:yield offset,address,size,flags
def offset(data,address,size=1):
    for pos,base,length,_ in segments(data):
        if base<=address and address+size<=base+length:return pos+address-base
    raise ValueError(hex(address))
def direct_refs(data,targets):
    out={hex(t):[]for t in targets}
    for pos,base,length,flags in segments(data):
        if not flags&1:continue
        for i in range(0,length-3,4):
            w=struct.unpack_from('<I',data,pos+i)[0]
            if w>>26 not in(2,3):continue
            target=((base+i+4)&0xf0000000)|((w&0x3ffffff)<<2)
            if target in targets:out[hex(target)].append(hex(base+i))
    return out
if __name__=='__main__':
    import json,sys
    if sys.argv[1:2]==['--words']:
        data=original();targets={int(x,16)for x in sys.argv[2:]};out={hex(t):[]for t in targets}
        for pos,base,length,flags in segments(data):
            for i in range(0,length-3,4):
                word=struct.unpack_from('<I',data,pos+i)[0]
                if word in targets:out[hex(word)].append(hex(base+i))
    else:out=direct_refs(original(),set(int(x,16)for x in sys.argv[1:]))
    print(json.dumps(out,indent=2))
