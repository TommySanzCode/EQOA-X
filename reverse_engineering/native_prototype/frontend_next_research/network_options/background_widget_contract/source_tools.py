"""Pin explicit original instruction addresses; body_bytes is never an extent."""
from pathlib import Path
import csv,hashlib,json,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ELF=ROOT/'extracted/NTGUI2.ELF'
ELF_SHA='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
EXPORTS=(1,2,3,4,6,7,8,9,10,11)
def sha(data):return hashlib.sha256(data).hexdigest()
def original():
    data=ELF.read_bytes();assert sha(data)==ELF_SHA;return data
def offset(data,address,size=1):
    start=struct.unpack_from('<I',data,28)[0];stride,count=struct.unpack_from('<HH',data,42)
    for i in range(count):
        kind,pos,base,_,length,_,_,_=struct.unpack_from('<8I',data,start+i*stride)
        if kind==1 and base<=address and address+size<=base+length:return pos+address-base
    raise ValueError(hex(address))
def listing():
    raw=original();words={};assembly={};pins={};functions={}
    for n in EXPORTS:
        folder=HERE/f'export_{n:02d}'
        for name in ('functions.tsv','instructions.tsv','decompiled.c'):
            path=folder/name;pins[str(path.relative_to(HERE))]=sha(path.read_bytes())
        for row in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t'):
            functions[row['address']]=dict(name=row['name'],ghidra_body_byte_count=int(row['body_bytes']))
        for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
            a=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert len(b)==4
            p=offset(raw,a,4);assert raw[p:p+4]==b,(hex(a),b.hex())
            w=int.from_bytes(b,'little');assert a not in words or words[a]==w
            words[a]=w;assembly[w]=row['assembly'].lstrip('_')
    # Last direct leaf invoked by exported GIF-tag helper0x170204. Explicit
    # start/end are the observed call target and next exported entry; execution
    # tests require its own JR/delay return. No body_bytes inference is used.
    for lo,hi in ((0x1701c8,0x1701f4),(0x152590,0x15259c),(0x14d328,0x14d344)):
        for a in range(lo,hi,4):
            w=struct.unpack_from('<I',raw,offset(raw,a,4))[0];words[a]=w
            assembly.setdefault(w,f'original word 0x{w:08x}')
    return words,assembly,pins,functions
def program(*ranges):
    words,assembly,_,_=listing()
    return {a:w for a,w in words.items()if any(lo<=a<hi for lo,hi in ranges)},assembly
def registers(raw):
    address=0x1c819a;out={}
    while True:
        pos=offset(raw,address,2);key,count=raw[pos:pos+2]
        if key==255:return out
        fields=raw[pos+2:pos+2+count*3]
        out[key]=dict(address=address,fields=[list(fields[i:i+3])for i in range(0,len(fields),3)])
        address+=2+count*3
def main():
    words,assembly,pins,functions=listing();raw=original()
    rows=[dict(address=a,word=w,assembly=assembly[w])for a,w in sorted(words.items())]
    content=(json.dumps(rows,indent=2)+'\n').encode();(HERE/'source_words.json').write_bytes(content)
    literals=[]
    for a,n,label in ((0x4f8d20,16,'Alpha0 zero colors'),(0x4f8d30,16,'Alpha nonzero colors'),(0x4f8d40,3,'widget name'),(0x1c8198,801,'GS register field table'),(0x1c58c0,300,'SimpleBmp properties'),(0x1c59f0,320,'SimpleBmp class'),(0x1c4208,320,'Primitive class'),(0x1c28b0,320,'Core class'),(0x1c2550,860,'Core property table'),(0x502e5c,4,'Positional bias input default'),(0x502e84,4,'Opacity input default'),(0x1b8d60,4,'initial alternating update flag')):
        p=offset(raw,a,n);b=raw[p:p+n];literals.append(dict(address=a,size=n,label=label,hex=b.hex(),sha256=sha(b)))
    report=dict(original_elf=dict(path=str(ELF.relative_to(ROOT)),sha256=ELF_SHA),exports=pins,unique_original_words=len(words),source_words_sha256=sha(content),function_metadata=functions,literals=literals,gs_register_fields=registers(raw),
        scope='Every listed word compared directly with file-backed original ELF bytes. Ghidra body byte counts are metadata only, not linear ranges. Test entry/end ranges select only listed addresses; execution must reach original return/delay slot.')
    external=[]
    for folder in ('initial_screen/export_03','initial_screen/export_04','font_render_contract/export_03','initial_input_contract/export_03'):
        path=HERE.parent/folder;count=0
        for row in csv.DictReader((path/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
            address=int(row['address'],16);b=bytes.fromhex(row['bytes']);pos=offset(raw,address,len(b));assert raw[pos:pos+len(b)]==b;count+=1
        external.append(dict(folder=folder,checked_original_words=count,files={name:sha((path/name).read_bytes())for name in('instructions.tsv','decompiled.c','functions.tsv')}))
    report['context_exports']=external
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(words=len(words),functions=len(functions),evidence_sha256=sha((HERE/'source_evidence.json').read_bytes()))))
if __name__=='__main__':main()
