"""Refresh the 14f ledger from the unchanged 14e review. Run from any directory."""
from pathlib import Path
from collections import Counter
import csv

here=Path(__file__).resolve().parent
x=here.parent
out=here/'reference14f'
out.mkdir(exist_ok=True)
with (here/'reference14e/findings.csv').open(encoding='utf-8-sig',newline='') as fp:
    prior=[r for r in csv.DictReader(fp) if r['14e'] in ('Partial','Open')]
assert Counter(r['14e'] for r in prior)=={'Partial':14}
notes="""T10|Partial|src/session.cpp|The cast window now keeps the later end during overlap. Checked wrap, death, transfer, instant swings and 45 other effects. World recovery, refusal and resist tests passed. Match power cost and interruption with a timed PS2 fight.
D12|Changed|host/src/bin/session.rs|Measure after font conversion. Split very long dialogue, preserve full long answers in numbered body text and keep the original reply indices. Six recorded Halas notices replayed correctly. The disc atlas has ASCII coverage only and the queue remains bounded.
D14|Partial|src/field.cpp|Face the selected opponent for under one second after the host emits an in-range swing unless the orbit stick takes over. Checked wrap and expiry. Ordinary movement state matched 14e across 8,640 desktop frames. Synchronized PS2 stairs, water and collision recovery are outstanding.
D15|Changed|src/sound.cpp|The shared BGM stream fades by 0.05 per process step before replacing the active request. Tested a priority change, reversal and battle stop. Confirm perceived loudness, overlap and cadence on Xbox.
D16|Partial|src/field.cpp|Level gains play cue 16. All 75 creation choices had level-one templates, starter kits, abilities and candidate quest chains through level three. One live training point persisted. Check actual rewards and leveling for other classes.
D17|Partial|src/lobby_display.hpp|World disconnects now use the centered dark VIWndDisconnect reason panel with A to acknowledge and Y for a local report. Login retries keep the server browser. Hardware sequences from cold boot through bad credentials still need comparison.
D18|Changed|src/services.inc|Inbox status uses words 844–849 and the reader shows the header date. Refresh after deletion, missing ticket or an interrupted write. A private create, reply, reopen, delete and refresh passed. GM closure and unplug timing remain unobserved.
W04|Changed|src/counter.inc|Extended bank actions validate the stamp and both balances. Private transfers, rejected replays, closed counters, boots crafting and repair persisted. Full-bag, recipe failure, crafting skill and bank capacity cases also passed upstream. No live crash was induced.
C07|Changed|src/reports.inc|LT and RT filter active effects by time left and Y reorders them. Verified boundary values, empty private responses and upstream buff removal. A timed pet dispel on Xbox remains unobserved.
C12|Partial|host/src/community.rs|Mercenary responses match the selected slot, separate Overview, Build and Stats and require review for text changes. Verified hire identity encoding and upstream equip and return cases. The lab did not offer live mercenary windows.
C13|Partial|src/community.inc|Custom RGBA editing supports offered character, pet and aura services. Tokens, fixed opacity and preview isolation were checked. Preview uses supported character slots only. Pet, aura and cape rendering still need work.
C17|Partial|src/field.cpp|Body previews use the supplied scale in thousandths. Color rows show swatches and texture rows are identified. The private host reported twelve pages. Missing body assets, part texture overrides and full character creation for custom races remain.
C25|Changed|src/community.inc|A review page shows the exact note and optional free memory and frame timings. Consent resets for the next note. Verified formatting and the community server crash ticket handler. No automatic logs or dump capture. Real GM delivery was not exercised.
C26|Partial|src/reports.inc|S2 opens at the reference level range and drops stale detail rows between searches. Search bytes, all 60 level ranges, results, optional fields and reset were checked. The lab uses live group search and duels, so a real S2 endpoint remains outstanding."""
byid={}
for row in notes.splitlines():
    k,state,src,note=row.split('|')
    assert k not in byid and state in ('Open','Partial','Changed')
    assert (x/src).is_file(), src
    byid[k]=(state,src,note)
assert len(byid)==len(prior)==14 and set(byid)=={r['ID'] for r in prior}
counts=Counter(v[0] for v in byid.values())
with (out/'findings.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['ID','Priority','Baseline','Feature','14f','Source under xbox','What changed and remaining check','Reference','14e','14e gap'])
    for r in prior:
        w.writerow([r['ID'],r['Priority'],r['Baseline'],r['Feature'],*byid[r['ID']],r['Reference'],r['14e'],r['What changed and remaining check']])
report=['# Build 14f review','', '[Hardware notes](../BUILD14F.md) · [14 findings](findings.csv) · [Previous 17 findings](../reference14e/STATUS.md) · [Original 71 findings](../reference14b/STATUS.md)','',
    'This review carries forward all fourteen partial rows from 14e. Changed means the specific feature has an implementation to try. Partial means only part is implemented or critical evidence is missing. Open means the central comparison remains outstanding. No label certifies a PS2 match. Earlier findings outside this set retain their previous status.','',
    ' · '.join(f'**{v} {k}**' for k,v in counts.items()),'']
for base in ['Disc','Live','World','Community']:
    report+=['## '+base,'','| ID | Finding | 14e | 14f | Evidence and next check |','|---|---|---|---|---|']
    for r in prior:
        if r['Baseline']!=base:continue
        k=r['ID']
        state,path,note=byid[k]
        report.append(f"| {k} | [{r['Feature']}](../../{path}) | {r['14e']} | {state} | {note} |")
    report+=['']
(out/'STATUS.md').write_text('\n'.join(report),encoding='utf-8')
print(counts)
