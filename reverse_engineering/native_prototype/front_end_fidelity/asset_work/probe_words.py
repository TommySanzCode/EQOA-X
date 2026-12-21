from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
inv=json.loads((ROOT/'iso_inventory.json').read_text(encoding='utf-8-sig'))
entry=next(e for e in inv['entries'] if e['path']=='/DATA/WORDS.TXT')
assert entry['size']<128*1024
with Path(inv['source']).open('rb') as f:
    f.seek(entry['offset']);data=f.read(entry['size'])
assert len(data)==entry['size']
(HERE/'WORDS.original.txt').write_bytes(data)
text=data.decode('utf-8-sig')
lines=text.splitlines()
matches=[{'line':i+1,'text':line} for i,line in enumerate(lines) if re.search(r'play|network|options|start|cancel|back|continue|screen|stereo|volume|brightness',line,re.I)]
result={'source':entry,'sha256':hashlib.sha256(data).hexdigest(),'line_count':len(lines),'first_lines':lines[:25],'matches':matches}
(HERE/'words_probe.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
