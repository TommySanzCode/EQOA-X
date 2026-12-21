"""Refresh the 14h ledger from the unchanged 14g review. Run from any directory."""
from pathlib import Path
from collections import Counter
import csv

here=Path(__file__).resolve().parent
x=here.parent
out=here/'reference14h'
out.mkdir(exist_ok=True)
with (here/'reference14g/findings.csv').open(encoding='utf-8-sig',newline='') as fp:
    prior=[r for r in csv.DictReader(fp) if r['14g'] in ('Partial','Open')]
assert Counter(r['14g'] for r in prior)=={'Partial':5}
notes="""D14|Changed|src/walk_bridge.cpp|The free orbit now checks the scene on entry, the camera option follows VIClient mode rules, and optional Froglok jumps use the community arc. Verified 8,640 ordinary frames plus 2,640 camera and jump frames over six worlds. Compare clipping at stairs and recovery against a synchronized PS2 capture.
D17|Changed|src/lobby_display.hpp|Added the centered controller prompt with an Xbox A glyph and A or Start dismissal. Trusted retry restores account focus and the Save Account setting, erases the password and discards retry on identity change. The desktop harness checked 350 frames. Cold boot and reconnection need a physical Xbox run.
C13|Partial|src/media.h|Clothing and body layers, preview and the two particle pets use the reference rules. Confirmed 67 whole and 16 mixed texture IDs and checked both particle bindings. Mixed texture pixel masks, cape support and hardware colour comparisons remain.
C17|Partial|src/creation.inc|Host-offered races appear after the original entries with restrictions, bonuses, selectable body-specific rows and portrait scaling. A private host offered 23 races and 730 choices. Created a Hill Giant, entered and camped, then verified race and tone. Exact per-part paint and texture previews remain.
C26|Partial|host/src/community.rs|White opens a result, B resumes the list with its cursor and new arrivals. Reset cancels pending invitations. Tested the session command path, search, registration, late rows, invite and fallback. A live S2 server is still needed for interoperability."""
byid={}
for row in notes.splitlines():
    k,state,src,note=row.split('|')
    assert k not in byid and state in ('Open','Partial','Changed')
    assert (x/src).is_file(), src
    byid[k]=(state,src,note)
assert len(byid)==len(prior)==5 and set(byid)=={r['ID'] for r in prior}
counts=Counter(v[0] for v in byid.values())
with (out/'findings.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['ID','Priority','Baseline','Feature','14h','Source under xbox','What changed and remaining check','Reference','14g','14g gap'])
    for r in prior:
        w.writerow([r['ID'],r['Priority'],r['Baseline'],r['Feature'],*byid[r['ID']],r['Reference'],r['14g'],r['What changed and remaining check']])
report=['# Build 14h review','', '[Hardware notes](../BUILD14H.md) · [5 findings](findings.csv) · [Previous 8 findings](../reference14g/STATUS.md) · [Original 71 findings](../reference14b/STATUS.md)','',
    'This review carries forward all five partial rows from 14g. Changed means the specific feature has an implementation to try. Partial means only part is implemented or critical evidence is missing. Open means the central comparison remains outstanding. No label certifies a PS2 match. Earlier findings outside this set retain their previous status.','',
    ' · '.join(f'**{v} {k}**' for k,v in counts.items()),'']
for base in ['Disc','Live','World','Community']:
    if not any(r["Baseline"]==base for r in prior):continue
    report+=['## '+base,'','| ID | Finding | 14g | 14h | Evidence and next check |','|---|---|---|---|---|']
    for r in prior:
        if r['Baseline']!=base:continue
        k=r['ID']
        state,path,note=byid[k]
        report.append(f"| {k} | [{r['Feature']}](../../{path}) | {r['14g']} | {state} | {note} |")
    report+=['']
(out/'STATUS.md').write_text('\n'.join(report),encoding='utf-8')
print(counts)
