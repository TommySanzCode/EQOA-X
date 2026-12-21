"""Pinned original composition words, metadata, constants and class properties."""
from pathlib import Path
import csv,hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus_navigation_contract'))
from source_pin import original,offset
def sha(b):return hashlib.sha256(b).hexdigest()
def listing():
    data=original();words={};pins={};functions={}
    for folder in sorted(HERE.glob('export_*')):
        if not folder.is_dir():continue
        if folder.name=='export_07':
            # Retained failed export: Ghidra accepted the process but its Java
            # script rejected 0x-prefixed addresses. It produced no source.
            assert not (folder/'instructions.tsv').exists()
            continue
        for name in ('functions.tsv','instructions.tsv','decompiled.c'):
            p=folder/name;pins[str(p.relative_to(HERE))]=sha(p.read_bytes())
        for row in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t'):
            functions[row['address']]=dict(name=row['name'],ghidra_body_count=int(row['body_bytes']))
        for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
            a=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert len(b)==4
            p=offset(data,a,4);assert b==data[p:p+4],hex(a)
            word=int.from_bytes(b,'little');assert a not in words or words[a]==word
            words[a]=word
    helper_path=HERE.parent/'background_widget_contract/source_words.json'
    helper_raw=helper_path.read_bytes();pins[str(helper_path.relative_to(HERE.parent))]=sha(helper_raw)
    for row in json.loads(helper_raw):
        a=row['address'];word=row['word']
        if 0x1701c8<=a<0x1702cc:
            assert struct.unpack_from('<I',data,offset(data,a,4))[0]==word
            assert a not in words or words[a]==word;words[a]=word
    return data,words,pins,functions
def u32(data,a):return struct.unpack_from('<I',data,offset(data,a,4))[0]
def get(data,a,n):p=offset(data,a,n);return data[p:p+n]
def class_rows(data,a):
    table=u32(data,a+0x64);count=u32(data,a+0x68)
    rows=[]
    for i in range(count):
        p=table+i*20;key,size,setter,dest,default=struct.unpack('<5I',get(data,p,20))
        raw=get(data,default,4)if default else b''
        indirect=get(data,int.from_bytes(raw,'little'),16)if size==16 and int.from_bytes(raw,'little')else b''
        rows.append(dict(address=p,key=key,bytes=size,setter=setter,destination=dest,default_address=default,default_word=raw.hex(),indirect_color=indirect.hex()))
    return dict(address=a,parent=u32(data,a),name=get(data,a+4,64).split(b'\0')[0].decode('ascii'),
        object_bytes=u32(data,a+0x44),property_table=table,properties=rows,
        class_hex=get(data,a,0x11c).hex(),table_hex=get(data,table,count*20).hex()if count else '')
def pin():
    data,words,pins,functions=listing();classes={}
    for a in (0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08):
        while a and a not in classes:classes[a]=class_rows(data,a);a=classes[a]['parent']
    literals=[]
    for address,size,label in ((0x4f8810,0x210,'theme sentinel/default color banks and scale factor'),
         (0x4f8e00,0xc0,'wrapper names/colors and pane split'),(0x4c0cd0,32,'launcher theme sentinels'),
         (0x4fc6c0,80,'initial row transparent/focus colors'),(0x4fc820,16,'pointer empty text/name'),
         (0x1c8198,801,'Original GS register field metadata')):
        raw=get(data,address,size);literals.append(dict(address=address,size=size,label=label,hex=raw.hex(),sha256=sha(raw)))
    raw=(json.dumps({f'{a:08x}':f'{w:08x}'for a,w in sorted(words.items())},indent=2)+'\n').encode()
    (HERE/'source_words.json').write_bytes(raw)
    report=dict(original_elf_sha256=sha(data),exports=pins,functions=functions,unique_original_words=len(words),
        source_words_sha256=sha(raw),classes=list(classes.values()),literals=literals,
        scope='Original bytes and exported instruction addresses verified; function body counts are metadata, not contiguous instruction extents.')
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(words=len(words),functions=len(functions),classes=len(classes))))
if __name__=='__main__':pin()
