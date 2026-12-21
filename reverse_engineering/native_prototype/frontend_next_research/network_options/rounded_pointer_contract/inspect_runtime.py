"""Locate executable original CTC1 and runtime sine-table address candidates."""
from pathlib import Path
import csv,json,struct
from source_tools import original,sha
HERE=Path(__file__).resolve().parent
raw=original();table=struct.unpack_from('<I',raw,28)[0];stride,count=struct.unpack_from('<HH',raw,42)
metadata={int(r['address'],16):r for r in csv.DictReader((HERE.parent/'initial_screen/export_01/all_functions.tsv').read_text().splitlines(),delimiter='\t')}
rows=[]
for n in range(count):
    kind,pos,base,_,length,memlen,flags,_=struct.unpack_from('<8I',raw,table+n*stride)
    if kind!=1 or not flags&1:continue
    for off in range(0,length-3,4):
        word=struct.unpack_from('<I',raw,pos+off)[0];op=word>>26;rs=word>>21&31
        candidate=None
        following=[v[0]for v in struct.iter_unpack('<I',raw[pos+off:min(pos+off+64,pos+length)])]
        if op==0x11 and rs==6 and word&2047==0:candidate='CTC1'
        if op==0xf and word&65535==0x10d and any(v&65535==0xd6d0 for v in following):candidate='runtime sine-table page/address candidate'
        if not candidate:continue
        a=base+off;entries=[x for x in metadata if x<=a]
        prior=max(entries)if entries else 0
        rows.append(dict(address=f'{a:08x}',word=f'{word:08x}',candidate=candidate,prior_function=metadata.get(prior),
            following_words=[f'{v:08x}'for v in following]))
out=dict(original_elf_sha256=sha(raw),candidates=rows,scope='Raw executable-word candidates; nearest function metadata does not prove containment or actual startup execution.')
(HERE/'runtime_candidates.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(dict(original_elf_sha256=out['original_elf_sha256'],candidates=rows),indent=2))
