"""Refresh the 14g ledger from the unchanged 14f review. Run from any directory."""
from pathlib import Path
from collections import Counter
import csv

here=Path(__file__).resolve().parent
x=here.parent
out=here/'reference14g'
out.mkdir(exist_ok=True)
with (here/'reference14f/findings.csv').open(encoding='utf-8-sig',newline='') as fp:
    prior=[r for r in csv.DictReader(fp) if r['14f'] in ('Partial','Open')]
assert Counter(r['14f'] for r in prior)=={'Partial':8}
notes="""T10|Changed|src/session.cpp|Cast state, the bar and the spell wait use journal ticks. Shorter overlaps preserve the original start and end. Tested the 2,000-tick boundary, wrap, death, transfer, power costs, refusals and replacement cooldowns. Check interruption timing against a recorded PS2 fight.
D14|Partial|src/walk_bridge.cpp|Movement, riding and camera use even VITimer counts. Across all six worlds 8,640 desktop frames matched the prior walker driven by an independent clock calculation. Synchronized PS2 stairs, water and camera recovery remain unverified.
D16|Changed|src/dialog_display.inc|Checked each class at every level boundary and the 225 starter quests in the clean seed. The level cue detects corrections inside a single poll. Lesson 100559 renders Start and A. Verify end-to-end quest unlocks and high-level persistence on hardware.
D17|Partial|src/lobby_display.hpp|Restored the login help and field text alignment from the supplied Station XML. Host details appear on Save Account. The desktop harness checked 347 frames. Cold boot, password rejection and return timing on Xbox remain.
C12|Changed|host/src/community.rs|X switches Overview, Build and read-only Stats. A private world with mercenaries enabled returned three slots and persisted the test hire's helmet change. Portrait and full equipment layout still need comparison.
C13|Partial|src/community.inc|Added two-area pet tints and held-weapon aura previews. Tested masks, offer tokens, body mismatches and discard. Clothing-based and particle-only pets, capes and hardware appearance remain unresolved.
C17|Partial|host/src/community.rs|Replaced misleading raw colors with neutral samples or transform names. All 252 body rows resolve to 147 animated model IDs in this package. Full custom creation, texture substitutions and individual part painting remain.
C26|Partial|host/src/community.rs|Details can invite by server-provided ID and name. Tested packet encoding, missing identity, self and group exclusions. No live S2 world was available. Standard search and duel handling stay separate."""
byid={}
for row in notes.splitlines():
    k,state,src,note=row.split('|')
    assert k not in byid and state in ('Open','Partial','Changed')
    assert (x/src).is_file(), src
    byid[k]=(state,src,note)
assert len(byid)==len(prior)==8 and set(byid)=={r['ID'] for r in prior}
counts=Counter(v[0] for v in byid.values())
with (out/'findings.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['ID','Priority','Baseline','Feature','14g','Source under xbox','What changed and remaining check','Reference','14f','14f gap'])
    for r in prior:
        w.writerow([r['ID'],r['Priority'],r['Baseline'],r['Feature'],*byid[r['ID']],r['Reference'],r['14f'],r['What changed and remaining check']])
report=['# Build 14g review','', '[Hardware notes](../BUILD14G.md) · [8 findings](findings.csv) · [Previous 14 findings](../reference14f/STATUS.md) · [Original 71 findings](../reference14b/STATUS.md)','',
    'This review carries forward all eight partial rows from 14f. Changed means the specific feature has an implementation to try. Partial means only part is implemented or critical evidence is missing. Open means the central comparison remains outstanding. No label certifies a PS2 match. Earlier findings outside this set retain their previous status.','',
    ' · '.join(f'**{v} {k}**' for k,v in counts.items()),'']
for base in ['Disc','Live','World','Community']:
    if not any(r["Baseline"]==base for r in prior):continue
    report+=['## '+base,'','| ID | Finding | 14f | 14g | Evidence and next check |','|---|---|---|---|---|']
    for r in prior:
        if r['Baseline']!=base:continue
        k=r['ID']
        state,path,note=byid[k]
        report.append(f"| {k} | [{r['Feature']}](../../{path}) | {r['14f']} | {state} | {note} |")
    report+=['']
(out/'STATUS.md').write_text('\n'.join(report),encoding='utf-8')
print(counts)
