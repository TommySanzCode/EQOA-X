"""Refresh the 14e ledger from the unchanged 14d review. Run from any directory."""
from pathlib import Path
from collections import Counter
import csv

here=Path(__file__).resolve().parent
x=here.parent
out=here/'reference14e'
out.mkdir(exist_ok=True)
with (here/'reference14d/findings.csv').open(encoding='utf-8-sig',newline='') as fp:
    prior=[r for r in csv.DictReader(fp) if r['14d'] in ('Partial','Open')]
assert Counter(r['14d'] for r in prior)=={'Open':1,'Partial':16}
notes="""T10|Partial|src/life.inc|The local cast timer survives 45 instant effects from other actors. Death and scene changes clear it. Compare interruptions, resists, paid power and recovery against a matched fight.
D12|Partial|src/session.cpp|The six recorded Halas acceptance pages replay in order, without false replies even when A stays held. Tested twelve notices followed by a question and 255 long choices. Long-text truncation and unavailable glyphs remain.
D14|Partial|src/walk_bridge.cpp|Follow uses committed heading, water pitch, orbit and the original forward stick cutoff. Tested the entire stick range and turn bands. The 8,640 ordinary frames match 14d. Synchronized PS2 stair, swim and camera recovery routes remain.
D15|Partial|src/field.cpp|Battle music waits for a local actor and respects Options previews. Compare fades, zone boundaries, overlapping cues and leader combat in a matched recording.
D16|Partial|src/session.cpp|Training word 625 uses a private page. Quest 100191 persisted in a fresh Halas warrior fixture. Remaining work includes class gates, reward caps and first-level comparisons for the other starts.
D17|Partial|src/field.cpp|Controller loss opens a 450-wide reconnect panel and uses a fresh, consumed A press. The input test covers reconnect over a question. Login failure, splash and return timing still need hardware footage.
D18|Partial|src/services.inc|The inbox now displays eleven rows with compact dates and unread markers. A local ticket and its full body were retrieved. Expiry, GM replies and losing the connection mid-write remain.
W04|Partial|validation/quests14e.py|One seeded boots recipe consumed the two components and saved the product. Closing the smith invalidated a quote, reopening allowed the 64-tunar repair. Prior bank coverage carries over. Check full bags, cap boundaries and interrupted transfers.
C07|Partial|src/reports.inc|Y requests shortest remaining effects first or the original order. Removal remains revision checked. A real timed pet or player dispel and a duration picker still need coverage.
C11|Changed|host/src/community.rs|Added the offered Board of Memories form, three editable fields, server selection and single-use submission. Verified the encoder, truncation and duplicate guard. Actual acceptance by a board host is unverified.
C12|Partial|src/community.inc|Mercenary menus can accept text up to 40 bytes in addition to offered choices. Slot and revision checks apply. Hiring and loadout transfers still need a compatible host trace.
C13|Partial|src/community.inc|Hold White to preview supported armor, trim and equipment colors on the rendered actor. Pet grooming, aura, cape and unrestricted RGB preview remain incomplete.
C17|Partial|src/community.inc|Hold White for an offered body that already has Xbox media. Missing meshes, texture overrides and the full custom playable roster are unresolved.
C22|Changed|src/pack_display.inc|Click the right stick in Inventory for a 4 by 4 icon grid. X orders by pack, name, count or equipped state without rearranging the server inventory. Check readability on a TV.
C24|Changed|src/spells.cpp|Server Features can request 32 simultaneous spell visuals for this visit. The default is 24. Verified both caps on loopback. Check crowd frame time, colors and particle lifetime on the 64 MB Xbox.
C25|Partial|host/src/community.rs|Crash notes can include free KiB and frame statistics by explicit selection. The keyboard hint was adapted for Xbox. No automatic dump, private log upload or live support routing was tested.
C26|Partial|host/src/community.rs|The opt-in S2 directory can show location, group and notes with guarded selection and reset. Duel-capable hosts retain the original mapping. No compatible S2 endpoint was available."""
byid={}
for row in notes.splitlines():
    k,state,src,note=row.split('|')
    assert k not in byid and state in ('Open','Partial','Changed')
    assert (x/src).is_file(), src
    byid[k]=(state,src,note)
assert len(byid)==len(prior)==17 and set(byid)=={r['ID'] for r in prior}
counts=Counter(v[0] for v in byid.values())
with (out/'findings.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['ID','Priority','Baseline','Feature','14e','Source under xbox','What changed and remaining check','Reference','14d','14d gap'])
    for r in prior:
        w.writerow([r['ID'],r['Priority'],r['Baseline'],r['Feature'],*byid[r['ID']],r['Reference'],r['14d'],r['What changed and remaining check']])
report=['# Build 14e review','', '[Hardware notes](../BUILD14E.md) · [17 findings](findings.csv) · [Previous 35 findings](../reference14d/STATUS.md) · [Original 71 findings](../reference14b/STATUS.md)','',
    'This review carries forward the one open and sixteen partial rows from 14d. Changed means the specific feature has an implementation to try. Partial means only part is implemented or critical evidence is missing. Open means the central comparison remains outstanding. No label certifies a PS2 match. Earlier findings outside this set retain their previous status.','',
    ' · '.join(f'**{v} {k}**' for k,v in counts.items()),'']
for base in ['Disc','Live','World','Community']:
    report+=['## '+base,'','| ID | Finding | 14d | 14e | Evidence and next check |','|---|---|---|---|---|']
    for r in prior:
        if r['Baseline']!=base:continue
        k=r['ID']
        state,path,note=byid[k]
        report.append(f"| {k} | [{r['Feature']}](../../{path}) | {r['14d']} | {state} | {note} |")
    report+=['']
(out/'STATUS.md').write_text('\n'.join(report),encoding='utf-8')
print(counts)
