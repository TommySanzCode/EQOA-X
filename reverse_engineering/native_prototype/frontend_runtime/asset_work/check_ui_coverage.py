from pathlib import Path
import json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sprites=json.loads((HERE/'ui_sprite_table.json').read_text())['sprites'];manifest=json.loads((BASE/'assets/packed_assets.json').read_text())
packed={t['hash'] for t in manifest['textures']}
ids=list(range(0x21,0x35))+[0x3d,0x55,0x56,0x58,0x59]+list(range(0x65,0x6b))+[0x80,0xa4,0xa5,0xa6]
selected=[dict(s,packed=s['texture_hash'] in packed) for s in sprites if s['id'] in ids]
(HERE/'ui_coverage.json').write_text(json.dumps({'selected':selected},indent=2)+'\n')
for s in selected:print(hex(s['id']),s['texture_name'],hex(s['texture_hash']),s['width'],s['height'],'packed='+str(s['packed']))
