from pathlib import Path
import json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
inventory=json.loads((ROOT/'iso_inventory.json').read_text(encoding='utf-8-sig'))
entries=[e for e in inventory['entries'] if any(s in e['path'].lower() for s in ('setup.csf','addart.csf'))]
report={'entries':entries,'archives':[]}
for path in ['/DATA2/ARIALUI.CSF']+[e['path'] for e in entries]:
    with open_asset(path) as (reader,roots,source):
        nodes=[]
        for n in (n for r in roots for n in r.walk()):
            d={'kind':hex(n.kind),'version':n.version,'offset':n.offset,'payload_offset':n.payload_offset,'payload_size':n.payload_size}
            if n.kind==0x7010:d['font_header_words']=list(struct.unpack('<'+'I'*(n.payload_size//4),n.payload(reader)))
            if n.kind==0x1000:d['surface_header']=list(struct.unpack('<I4i',reader.read(n.payload_offset,20)))
            nodes.append(d)
        report['archives'].append({'path':path,'source':source,'nodes':nodes})
(HERE/'title_probe.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
