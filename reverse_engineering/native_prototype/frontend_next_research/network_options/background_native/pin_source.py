"""Verify new background source exports and extract the original BG.RGB read-only."""
from pathlib import Path
import csv, hashlib, json, re, sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'font_render_contract'))
from source_tools import original,offset,ELF,ELF_HASH

def sha(data):return hashlib.sha256(data).hexdigest()
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=data:raise ValueError('Preserved output differs: '+str(path))
    else:path.open('xb').write(data)

def main():
    raw=original();rows={};words=0;sources={}
    for name in ('export_01','export_02'):
        directory=HERE/name
        instructions=list(csv.DictReader((directory/'instructions.tsv').open(),delimiter='\t'))
        for row in instructions:
            address=int(row['address'],16);data=bytes.fromhex(row['bytes'])
            assert data==raw[offset(raw,address,len(data)):offset(raw,address,len(data))+len(data)]
            words+=len(data)//4
        text=(directory/'decompiled.c').read_text()
        functions=list(csv.DictReader((directory/'functions.tsv').open(),delimiter='\t'))
        for index,row in enumerate(functions):
            address=int(row['address'],16)
            next_address=int(functions[index+1]['address'],16) if index+1<len(functions) else 0x100000000
            selected=[r for r in instructions if address<=int(r['address'],16)<next_address]
            assert selected and int(selected[0]['address'],16)==address
            word_addresses=[int(r['address'],16) for r in selected]
            size=max(word_addresses)+4-address
            data=raw[offset(raw,address,size):offset(raw,address,size)+size]
            stem=f'{address:08x}';write(HERE/'source_v2'/(stem+'.bin'),data)
            pattern=r'/\* ===== '+stem+r' .*?(?=/\* =====|\Z)'
            match=re.search(pattern,text,re.S);assert match
            write(HERE/'source_v2'/(stem+'.analysis.c'),match.group(0).encode())
            rows[address]=dict(address=address,bytes=size,sha256=sha(data),
                ghidra_body_address_count=int(row['body_bytes']),word_addresses=word_addresses,
                unexported_span_bytes=size-len(word_addresses)*4)
        for p in directory.iterdir():sources[str(p)]=sha(p.read_bytes())
    inventory_path=HERE.parent/'disc_inventory.json';inventory=json.loads(inventory_path.read_text())
    asset=next(r for r in inventory['files'] if r['disc_path']=='/NETGUI/BG.RGB')
    with Path(inventory['iso_path']).open('rb') as stream:
        stream.seek(asset['sector']*2048);data=stream.read(asset['bytes'])
    assert sha(data)==asset['sha256'] and len(data)==640*448*3
    write(HERE/'assets/BG.RGB',data)
    sources.update({str(Path(__file__)):sha(Path(__file__).read_bytes()),str(inventory_path):sha(inventory_path.read_bytes())})
    report=dict(schema=1,status='passed',original_elf=str(ELF),elf_sha256=ELF_HASH,
        verified_exported_words=words,functions=list(rows.values()),asset=asset,
        source_pins=sources,limit='Original source and asset extraction only; no render or emulator claim.')
    report['version']=2
    report['span_method']='Original ELF span and explicit exported instruction addresses; Ghidra body address count is not assumed contiguous.'
    write(HERE/'source_evidence_v2.json',(json.dumps(report,indent=2)+'\n').encode())
    print(json.dumps(dict(status='passed',functions=len(rows),words=words,asset_bytes=len(data))))
if __name__=='__main__':main()
