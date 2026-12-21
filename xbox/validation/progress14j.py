"""Update the four skipped 14b rows, preserving the latest evidence on all other IDs."""
from collections import Counter
import csv,json
from pathlib import Path
q=Path(__file__).resolve().parent
out=q/'reference14j'
out.mkdir(exist_ok=True)
with (q/'reference14i/all-71.csv').open(encoding='utf-8-sig',newline='') as stream:
    original=list(csv.DictReader(stream))
with (q/'reference14b/findings.csv').open(encoding='utf-8-sig',newline='') as stream:
    baseline={r['ID']:r for r in csv.DictReader(stream)}
before={r['ID'] for r in original if r['Last recorded state']=='Partial'}
assert len(original)==71 and before=={'T11','D11','W03','W05'}
trips=json.loads((q/'travel14j-results.json').read_text())['results']
assert len(trips)==12 and {r['world'] for r in trips if r['phase']=='out'}==set(range(6))
seen={
'T11':('host/src/team.rs','The host preserves a resurrection deadline through a new world dump, retires stale answers, rejects late movement and interaction on death and checks loot revisions. Two characters died at the gate. Respawn, a reconnect and both saved resurrection chances passed. Offer and loot arbitration were also exercised in isolated handlers. Check a healer, a full pack and the death camera on hardware.'),
'D11':('src/settings.inc','Game, Interface and Sound use disc controls and a staged save. Eight desktop views and a cold profile reload were checked. The paired world logged changes to faction, loot and offered filter tiers. Test sound output, controller feedback and overscan on a physical console.'),
'W03':('src/navigation.inc','Verified six round trips, character re-entry, return saves and twelve map and walker arrivals. Personal markers persist separately by server, character and world. The save fixture moved two guards away from camp. Two routes used the optional Teleporter. Original quest access and console streaming performance remain unverified.'),
'W05':('src/team.inc','Roles and subgroup rules track the current roster. Two players exercised group chat, assist, competing trade confirmations, leader handoff, move and swap, camp and inventory persistence after a restart. Pet and loot rules had focused server checks. Verify larger raids, rolls, simultaneous disconnects and pets on consoles.')
}
details=[]
latest=[dict(r) for r in original]
for row in latest:
    k=row['ID']
    if k not in before:continue
    assert row['Last review']=='14b'
    source,note=seen[k]
    assert (q.parent/source).is_file()
    details.append([k,row['Priority'],row['Baseline'],row['Feature'],'Changed',source,note,baseline[k]['Reference'],'Partial',row['Evidence at that review']])
    row.update({'Last review':'14j','Last recorded state':'Changed','Evidence at that review':note,'Source':'../reference14j/findings.csv'})
with (out/'findings.csv').open('w',encoding='utf8',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['ID','Priority','Baseline','Feature','14j','Source under xbox','What changed and remaining check','Reference','14b','14b gap'])
    w.writerows(details)
with (out/'all-71.csv').open('w',encoding='utf8',newline='') as fp:
    w=csv.DictWriter(fp,fieldnames=list(original[0]))
    w.writeheader()
    w.writerows(latest)
states=Counter(r['Last recorded state'] for r in latest)
assert len(details)==4 and len({r['ID'] for r in latest})==71
notes=['# Build 14j review','', '[Release and evidence](../BUILD14J.md) · [Changes](findings.csv) · [All 71](all-71.csv) · [Previous review](../reference14i/STATUS.md)','',
       'These four rows were marked Partial in 14b and skipped when 14c selected Open rows. Changed means there is an implementation with focused checks. Visual parity, live-service authenticity and physical Xbox behavior require additional evidence. The other 67 rows retain their earlier verdicts.','',
       '| ID | Finding | 14b | 14j | Evidence and remaining checks |','|---|---|---|---|---|']
for k,_,_,feature,state,path,note,*rest in details:
    notes.append(f'| {k} | [{feature}](../../{path}) | Partial | {state} | {note} |')
notes+=['','## Latest results across all 71','', ' · '.join(f'**{v} {k}**' for k,v in states.items()),'']
(out/'STATUS.md').write_text('\n'.join(notes),encoding='utf8')
print(states)
