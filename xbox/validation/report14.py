"""Build an offline report. No server or Internet needed to view."""
from pathlib import Path
import csv,json,base64,collections
q=Path(__file__).resolve().parent
out=q/'reference14'
info=json.loads((out/'index.json').read_text())
tables={}
def add(key,title,description,filters=''):
    with (out/(key+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        cols,*data=csv.reader(f)
    assert all(len(row)==len(cols) for row in data)
    assert set(filters.split())<=set(cols)
    tables[key]=dict(name=title,note=description,filters=filters.split(),cols=cols,rows=data)
    return data
g=add('gaps','Findings','Reviewed differences and remaining checks. Search by ID, feature, file or suggested test. Disc refers to the PS2 reconstruction. Live refers to later service behavior documented in community code.','Priority Baseline Finding')
components=add('components','Components','One entry per reference file. Area and starting point suggest where to compare. A blank issue list indicates no linked review item, never a clean bill of health.','Kind Area Inclusion')
add('menus','Menus','The port’s disc-derived menu table. A dispatch site can be a generic submenu handler. This index does not cover every PS2 mode or prove an action completes.','Group')
add('event_review','Events','Named Rust network events and listener use. The review explains indirect handling and information dropped in transit.')
add('handlers','Server handlers','Registered Go handlers and emote actions. Reused constants, generic messages, negotiated offers and client-library wrappers can defeat literal matching.')
add('wire','Opcodes','Named numeric constants in the Go protocol files. Registration and listener-number matches are leads only. Check direction, feature gates and payloads.')
add('session_calls','Session API','Public methods in the Rust Session implementation. Calls are identified by spelling. Client counts include tests and other receivers. A missing call may have a manual equivalent.')
files=add('files','Files','Files, content hashes, parser status and build evidence. Recovery means the parser encountered at least one unexpected construct. Dependency records do not establish reachability.','Tree Analysis Inclusion')
fn=add('functions','Definitions','Source definitions including tests and tools. Same-name results ignore punctuation and case, require five characters and show up to eight locations in the port. No fuzzy match counts as implementation.','Tree')
add('declarations','Other declarations','Additional line-based hints for web scripts, shell functions, database objects, shader declarations and PS2 VU labels. These are outside the definition count.','Tree Language')
names={r[1] for r in files}
assert len(files)==len(names)==sum(info['files'].values())
assert len(fn)==sum(info['symbols'].values())
assert len(components)==sum(info['files'][t] for t in ('PS2','Rust','World'))
assert set(r[2] for r in components)==set(r[1] for r in files if r[0] in ('PS2','Rust','World'))
assert all(r[-1] for r in tables['menus']['rows'])
assert all(r[1] for r in tables['handlers']['rows'])
for r in g:
    for loc in (r[6]+' | '+r[7]).split(' | '):
        assert loc.rsplit(':',1)[0] in names|{'xbox/validation/BUILD13.md'},loc
flags=collections.Counter(r[3] for r in g)
refs=sum(info['symbols'][t] for t in ('PS2','Rust','World'))
overview=f"{len(components):,} reference files and {refs:,} indexed definitions. Of {len(g)} findings, {flags['Missing']} have no dedicated Xbox path identified and {flags['Partial']} are partial. The rest cover verification, prior failures or platform differences."
raw=(q/'runs/rings14.rgb').read_bytes()
assert len(raw)==600*100*3
for i in range(6):
    assert any(any(raw[(y*600+i*100)*3:(y*600+i*100+100)*3]) for y in range(100))
payload=json.dumps(dict(overview=overview,preview=base64.b64encode(raw).decode(),tabs=tables),separators=(',',':'),ensure_ascii=False).replace('<','\\u003c')
html=(q/'review14.html').read_text(encoding='utf8').replace('__RECORDS__',payload)
(out/'REPORT.html').write_text(html,encoding='utf8',newline='\n')
print('PASS',overview,flags)

def links(v):
    res=[]
    for spec in v.split(' | '):
        p,n=spec.rsplit(':',1)
        res.append(f'[{Path(p).name} L{n}](../../../{p.replace(" ","%20")}#L{n})')
    return ' · '.join(res)
md=['# Build 14a gameplay review',overview,'[Search the report](REPORT.html) · [Verification and scope](../BUILD14.md) · [Spreadsheet export](gaps.csv)',
    'Missing means no dedicated Xbox path was identified in these sources. Partial describes a specific difference. An open check is not a confirmed defect. A community feature may be intentionally absent from a disc-accurate configuration.']
for k,title in [('T','Targeting and combat'),('D','Disc gameplay and front end'),('L','Later live service'),('W','World content and play tests'),('C','Community and platform differences')]:
    md.append('## '+title)
    for tag,prio,baseline,kind,name,details,src,dst,test in sorted(g):
        if not tag.startswith(k):continue
        md.extend([f'### {tag} · {name}',f'**{prio} · {baseline} · {kind}**',details,'**Next check**  \n'+test,
                    '**Reference**  \n'+links(src)+'  \n**Xbox**  \n'+links(dst)])
(out/'AUDIT.md').write_text('\n\n'.join(md)+'\n',encoding='utf8',newline='\n')
