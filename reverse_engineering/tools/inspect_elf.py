"""Extract ELF32 headers, symbols and address-mapped strings without executing code."""
import argparse
import hashlib
import json
import pathlib
import re
import struct


def inspect(path, out):
    b = path.read_bytes()
    if b[:6] != b'\x7fELF\x01\x01':
        raise ValueError('Expected little-endian ELF32')
    h = struct.unpack_from('<16sHHIIIIIHHHHHH', b)
    sections = []
    for i in range(h[12]):
        row = struct.unpack_from('<10I', b, h[6]+i*h[11])
        sections.append(dict(zip(('name_offset','type','flags','address','offset','size','link','info','align','entry_size'), row)))
    names_sec = sections[h[13]]
    names = b[names_sec['offset']:names_sec['offset']+names_sec['size']]

    def cstring(data, off):
        end = data.find(b'\0', off)
        return data[off:end if end >= 0 else len(data)].decode('ascii', errors='replace')

    for s in sections:
        s['name'] = cstring(names,s['name_offset'])
    segments=[]
    for i in range(h[10]):
        row=struct.unpack_from('<8I', b, h[5]+i*h[9])
        segments.append(dict(zip(('type','offset','vaddr','paddr','file_size','memory_size','flags','align'),row)))
    symbols=[]
    for s in sections:
        if s['type'] not in (2,11):
            continue
        st=sections[s['link']]
        names_blob=b[st['offset']:st['offset']+st['size']]
        for off in range(s['offset'],s['offset']+s['size'],s['entry_size'] or 16):
            name,value,size,info,other,index=struct.unpack_from('<IIIBBH',b,off)
            symbols.append({'name':cstring(names_blob,name),'address':value,'size':size,'type':info&15,'binding':info>>4,'section':index})
    strings=[]
    for m in re.finditer(rb'[\x20-\x7e]{6,}',b):
        off=m.start()
        alloc=[s for s in sections if s['type']!=8 and s['flags']&2 and s['offset']<=off<s['offset']+s['size']]
        strings.append({'offset':off,'address':alloc[0]['address']+off-alloc[0]['offset'] if alloc else None,'text':m.group().decode('ascii')})
    out.mkdir(parents=True,exist_ok=True)
    report={'file':str(path.resolve()),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),
            'elf_type':h[1],'machine':h[2],'entry':h[4],'flags':h[7], 'sections':sections,'segments':segments,
            'symbol_count':len(symbols),'defined_function_symbols':sum(x['type']==2 and x['section']!=0 for x in symbols)}
    (out/(path.name+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
    (out/(path.name+'.symbols.json')).write_text(json.dumps(symbols,indent=2),encoding='utf-8')
    (out/(path.name+'.symbols.tsv')).write_text('address\tsize\ttype\tsection\tname\n'+'\n'.join(f"{s['address']:08x}\t{s['size']}\t{s['type']}\t{s['section']}\t{s['name']}" for s in symbols),encoding='utf-8')
    (out/(path.name+'.strings.json')).write_text(json.dumps(strings,indent=2),encoding='utf-8')
    (out/(path.name+'.strings.tsv')).write_text('offset\taddress\ttext\n'+'\n'.join(f"{s['offset']:08x}\t{hex(s['address']) if s['address'] is not None else ''}\t{s['text']}" for s in strings),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('input',type=pathlib.Path)
    p.add_argument('output',type=pathlib.Path)
    a=p.parse_args()
    inspect(a.input,a.output)
