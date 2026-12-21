"""Bounded read-only inventory of three front-end archive candidates."""
from pathlib import Path
import collections,hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
report=[]
for logical in ('/DATA2/UI.CSF','/DATA2/STATUI.CSF','/DATA2/ARIALUI.CSF'):
    with open_asset(logical) as (reader,roots,metadata):
        nodes=[n for root in roots for n in root.walk()]
        surfaces=[]
        for n in nodes:
            if n.kind==0x1000:
                ident,w,h,fmt,mips=struct.unpack('<I4i',reader.read(n.payload_offset,20))
                surfaces.append({'offset':n.offset,'version':n.version,'resource_id':ident,'resource_hex':f'{ident:08x}',
                    'width':w,'height':h,'format':fmt,'mips':mips,'payload_bytes':n.payload_size,
                    'parent_type':None if n.parent is None else hex(n.parent.kind)})
        report.append({'logical':logical,'source':metadata,'types':dict(collections.Counter(hex(n.kind) for n in nodes)),
                       'roots':[{'offset':n.offset,'kind':hex(n.kind),'version':n.version,'payload_bytes':n.payload_size,'children':len(n.children)} for n in roots],
                       'surfaces':surfaces,'font_objects':[n.offset for n in nodes if n.kind==0x7000]})
(HERE/'archive_probe.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
for r in report:
    print(json.dumps({'logical':r['logical'],'types':r['types'],'font_objects':r['font_objects'],
        'surface_formats':dict(collections.Counter(s['format'] for s in r['surfaces'])),
        'surfaces':r['surfaces']}))
