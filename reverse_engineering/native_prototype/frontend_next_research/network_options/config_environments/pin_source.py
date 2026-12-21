"""Pin original IRX words, grammar tables and the selected read-only exports."""
from pathlib import Path
import csv,hashlib,json,re,struct

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
PREVIOUS=HERE.parent/'play_scan'
SHA_NET='77b1bc3ee298cac40f7db973b19b1e5a995a28bddda0927510152dfbd80e3fc5'
SHA_EZ='cc0ae42bcceb602d4195896e17257fa2c4937520546d580e32ce4d9effcef761'

def digest(data):return hashlib.sha256(data).hexdigest()
def save(path,data):
    if not isinstance(data,bytes):data=(json.dumps(data,indent=2)+'\n').encode()
    if path.exists():
        if path.read_bytes()!=data:raise FileExistsError('Preserve pinned evidence: '+str(path))
    else:
        with path.open('xb') as stream:stream.write(data)

def main():
    output=HERE/'source';output.mkdir(exist_ok=True)
    inputs={};functions=[];word_count=0
    net=(ROOT/'extracted/MODULES/NETCNF.IRX').read_bytes()
    ez=(ROOT/'extracted/MODULES/EZNETCNF.IRX').read_bytes()
    assert digest(net)==SHA_NET and digest(ez)==SHA_EZ
    previous=json.loads((PREVIOUS/'source_evidence.json').read_text())
    for module,raw,directories in (
            ('NETCNF',net,[*(PREVIOUS/f'netcnf_export_0{i}' for i in range(1,5)),HERE/'export_01',HERE/'export_02']),
            ('EZNETCNF',ez,[PREVIOUS/'eznetcnf_export'])):
        inputs[str((ROOT/f'extracted/MODULES/{module}.IRX').resolve())]=digest(raw)
        seen=set()
        for directory in directories:
            for path in directory.iterdir():
                if path.is_file():
                    value=digest(path.read_bytes());inputs[str(path.resolve())]=value
                    if directory.parent==PREVIOUS:assert value==previous['inputs'][str(path.relative_to(ROOT))]
            code=(directory/'decompiled.c').read_text()
            headers=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) .*? ===== \*/',code))
            bodies={int(h[1],16):code[h.start():headers[i+1].start() if i+1<len(headers) else len(code)]
                    for i,h in enumerate(headers)}
            rows=list(csv.DictReader((directory/'functions.tsv').open(),delimiter='\t'))
            listing=list(csv.DictReader((directory/'instructions.tsv').open(),delimiter='\t'))
            for row in listing:
                address=int(row['address'],16)
                assert bytes.fromhex(row['bytes'])==raw[0xa0+address:0xa4+address]
                word_count+=1
            for row in rows:
                address=int(row['address'],16);size=int(row['body_bytes'])
                if size<=8 or address in seen:continue
                seen.add(address)
                stem=f'{module.lower()}_{address:08x}'
                data=raw[0xa0+address:0xa0+address+size]
                checked={int(r['address'],16) for r in listing if address<=int(r['address'],16)<address+size}
                complete=checked==set(range(address,address+size,4))
                save(output/(stem+'.bin'),data)
                save(output/(stem+'.c'),bodies[address].encode())
                functions.append({'module':module,'address':address,'bytes':size,'sha256':digest(data),
                                  'contiguous_listing_complete':complete,'listing_word_count':len(checked)})
        save(output/(module.lower()+'.original.irx'),raw)
    def cstring(address):return net[0xa0+address:].split(b'\0',1)[0].decode('ascii')
    tables={}
    for name,start in (('net_cnf',0xa5a0),('attach_cnf',0xa5f4),('dial_cnf',0xa978)):
        rows=[];address=start
        while True:
            typ,offset,pointer=struct.unpack_from('<III',net,0xa0+address)
            if pointer==0:break
            rows.append({'entry_address':address,'type_code':chr(typ),'destination_offset':offset,
                         'keyword_address':pointer,'keyword':cstring(pointer)})
            address+=12
        data=net[0xa0+start:0xa0+address+12]
        save(output/(name+'_table.bin'),data)
        tables[name]={'address':start,'bytes':len(data),'sha256':digest(data),'entries':rows}
    imports=[]
    for address in range(0,len(net)-0xa0-20,4):
        if struct.unpack_from('<I',net,0xa0+address)[0]!=0x41e00000:continue
        name=net[0xa0+address+12:0xa0+address+20].split(b'\0')[0].decode()
        at=address+20;stubs=[]
        while struct.unpack_from('<I',net,0xa0+at)[0]==0x03e00008:
            word=struct.unpack_from('<I',net,0xa0+at+4)[0]
            assert word>>16==0x2400
            stubs.append({'address':at,'ordinal':word&65535});at+=8
        imports.append({'address':address,'library':name,'version':struct.unpack_from('<I',net,0xa0+address+8)[0],
                        'stubs':stubs})
    save(HERE/'grammar_tables.json',tables)
    save(HERE/'source_evidence.json',{'schema':1,'inputs':inputs,'functions':functions,'imports':imports,
        'selected_export_words_checked':word_count,'mismatched_words':0,'module_load_base_for_comparisons':0,
        'grammar_tables_sha256':digest((HERE/'grammar_tables.json').read_bytes()),
        'external_symbol_identification':[
            {'source':'https://raw.githubusercontent.com/ps2dev/ps2sdk/master/iop/cdvd/cdvdman/include/cdvdman.h',
             'fact':'cdvdman ordinal22 names sceCdRI; original stub at0x92b8 has ordinal22.'},
            {'source':'https://raw.githubusercontent.com/ps2dev/ps2sdk/master/common/include/libcdvd-common.h',
             'fact':'sceCdRI reads the i.Link ID; it differs from sceCdReadConsoleID.'}],
        'original_runtime_execution':False,'network_configuration_created':False,
        'limit':'Pinned static instruction/data recovery. Imported OS/file/identity services have not been executed.'})
    print(json.dumps({'functions':len(functions),'words_checked':word_count,'grammar_entries':sum(len(t['entries']) for t in tables.values()),
                      'incomplete_contiguous_spans':[hex(f['address']) for f in functions if not f['contiguous_listing_complete']]}))

if __name__=='__main__':main()
