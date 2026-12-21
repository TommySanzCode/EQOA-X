"""Pin original register initialization, worker scheduling and stop evidence."""
import csv,hashlib,json,struct
from pathlib import Path
from recover import bodies,sizes
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    out=HERE/'waveform_source';out.mkdir(exist_ok=True);inputs={};records=[]
    for module,rel,folder,expected,addresses in [
        ('libsd','extracted/MODULES/LIBSD.IRX','libsd','89e2322522f30fe5631c2e6c72ef82ac948377f5005331989165a5751297bc10',[0x1648,0x3670,0x36cc,0x372c,0x379c,0x3c20,0x3cbc,0x4014,0x456c]),
        ('snddrv','extracted/MODULES2/SNDDRV.IRX','decompiled','5e0c4b405af26c8dff2a249515037ac87d80bbaad38a88431b74ceea47ddf330',[0,0x408,0x530,0x614,0xbb0,0xc4c,0x2494,0x250c])]:
        raw=(ROOT/rel).read_bytes();assert sha(raw)==expected;inputs[rel]=expected
        shoff=struct.unpack_from('<I',raw,32)[0];ssz,n=struct.unpack_from('<HH',raw,46)
        sections=[struct.unpack_from('<10I',raw,shoff+i*ssz)for i in range(n)]
        text=next(s for s in sections if s[2]&4)
        d=ROOT/'native_prototype/frontend_iteration5/audio_source'/folder
        b=bodies(d/'decompiled.c');s=sizes(d/'functions.tsv')
        ins={int(r['address'],16):r for r in csv.DictReader((d/'instructions.tsv').open(),delimiter='\t')}
        for a in addresses:
            off=text[4]+a-text[3];data=raw[off:off+s[a]];checks=0
            for p in range(a,a+s[a],4):
                if p in ins:assert bytes.fromhex(ins[p]['bytes'])==data[p-a:p-a+4];checks+=1
            stem=f'{module}_{a:08x}';(out/(stem+'.bin')).write_bytes(data);(out/(stem+'.c')).write_text(b[a])
            records.append(dict(module=module,address=a,bytes=len(data),sha256=sha(data),stem=stem,checked_instructions=checks))
        if module=='libsd':
            assert raw[text[4]:text[4]+4]==bytes.fromhex('0000c041')
            exports=struct.unpack_from('<30I',raw,text[4]+20)
            assert exports[4]==0x456c and exports[5]==0x3670 and exports[7]==0x372c and exports[11]==0x3cbc
            # Include original static register lookup, core-attribute bit table,
            # and silent bootstrap data; load by section's original virtual VA.
            libdata=[]
            for sec in sections:
                if sec[2]&2 and not(sec[2]&4)and sec[1]!=8:
                    stem=f'libsd_data_{sec[3]:08x}';blob=raw[sec[4]:sec[4]+sec[5]];(out/(stem+'.bin')).write_bytes(blob)
                    libdata.append(dict(address=sec[3],bytes=len(blob),stem=stem,sha256=sha(blob)))
        else:
            off=text[4]
            assert raw[off+0x8e88:off+0x8e9c]==bytes.fromhex('0000e041000000000101000076626c616e6b0000')
            assert struct.unpack_from('<II',raw,off+0x8e9c)==(0x03e00008,0x24000005)
            assert raw[off+0x8eac:off+0x8ec0]==bytes.fromhex('0000e04100000000050100006c69627364000000')
            assert struct.unpack_from('<II',raw,off+0x8ef0)==(0x03e00008,0x2400000b)
            imports=raw[off+0x8e88:off+0x8f20];(out/'snddrv_import_headers.bin').write_bytes(imports)
    refs={}
    reference=ROOT/'native_prototype/frontend_iteration5/audio_source/reference'
    for name in ('ADSR.cpp','Mixer.cpp','spu2sys.cpp','libsd_imports.h'):
        refs[str((reference/name).relative_to(ROOT))]=sha((reference/name).read_bytes())
    report=dict(inputs=inputs,functions=records,libsd_static=libdata,exports={str(n):hex(exports[n])for n in (4,5,6,7,9,10,11)},
        imports_sha256=sha(imports),register_and_kernel_references=refs,
        original_instruction_comparisons=sum(r['checked_instructions']for r in records),mismatches=0,
        limits=['Original instructions and table bytes; no IOP hardware execution.',
                'SPU2 behavior after register writes comes from separately pinned PCSX2 reference, not original captured audio.'])
    (out/'evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
