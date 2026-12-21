"""Pin additional read-only NETCNF exports without touching the earlier pinned evidence.

Usage: python pin_source_03.py export_03 export_04 ...
Writes new source/netcnf_XXXXXXXX.bin/.c files (refusing to change existing ones)
and source_evidence_03.json; source_evidence.json and grammar_tables.json stay as pinned.
"""
from pathlib import Path
import csv,hashlib,json,re,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
SHA_NET='77b1bc3ee298cac40f7db973b19b1e5a995a28bddda0927510152dfbd80e3fc5'
def digest(data):return hashlib.sha256(data).hexdigest()
def save(path,data):
    if not isinstance(data,bytes):data=(json.dumps(data,indent=2)+'\n').encode()
    if path.exists():
        if path.read_bytes()!=data:raise FileExistsError('Preserve pinned evidence: '+str(path))
    else:
        with path.open('xb') as stream:stream.write(data)
def main(names):
    output=HERE/'source';net=(ROOT/'extracted/MODULES/NETCNF.IRX').read_bytes();assert digest(net)==SHA_NET
    inputs={str((ROOT/'extracted/MODULES/NETCNF.IRX').resolve()):SHA_NET};functions=[];word_count=0;seen=set()
    for name in names:
        directory=HERE/name;run=json.loads((directory.with_suffix('.run.json')).read_text())
        assert run['exit_code']==0 and run['source_unchanged'] and run['source_sha256']==SHA_NET,name
        for path in sorted(directory.iterdir()):
            if path.is_file():inputs[str(path.resolve())]=digest(path.read_bytes())
        inputs[str(directory.with_suffix('.run.json').resolve())]=digest(directory.with_suffix('.run.json').read_bytes())
        code=(directory/'decompiled.c').read_text()
        headers=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) .*? ===== \*/',code))
        bodies={int(h[1],16):code[h.start():headers[i+1].start() if i+1<len(headers) else len(code)] for i,h in enumerate(headers)}
        rows=list(csv.DictReader((directory/'functions.tsv').open(),delimiter='\t'));listing=list(csv.DictReader((directory/'instructions.tsv').open(),delimiter='\t'))
        for row in listing:
            address=int(row['address'],16);assert bytes.fromhex(row['bytes'])==net[0xa0+address:0xa4+address],row;word_count+=1
        for row in rows:
            address=int(row['address'],16);size=int(row['body_bytes'])
            if size<=8 or address in seen:continue
            seen.add(address);stem=f'netcnf_{address:08x}';data=net[0xa0+address:0xa0+address+size]
            checked={int(r['address'],16) for r in listing if address<=int(r['address'],16)<address+size}
            complete=checked==set(range(address,address+size,4))
            save(output/(stem+'.bin'),data);save(output/(stem+'.c'),bodies[address].encode())
            functions.append({'module':'NETCNF','address':address,'bytes':size,'sha256':digest(data),'contiguous_listing_complete':complete,'listing_word_count':len(checked),'export':name})
    save(HERE/'source_evidence_03.json',{'schema':1,'inputs':inputs,'functions':functions,'selected_export_words_checked':word_count,'mismatched_words':0,'module_load_base_for_comparisons':0,
        'original_runtime_execution':False,'network_configuration_created':False,'supplements':'source_evidence.json',
        'limit':'Pinned static instruction recovery of additional read-only exports; imported OS/network services have not been executed.'})
    print(json.dumps({'functions':[hex(f['address']) for f in functions],'words_checked':word_count,'incomplete':[hex(f['address']) for f in functions if not f['contiguous_listing_complete']]}))
if __name__=='__main__':main(sys.argv[1:])
