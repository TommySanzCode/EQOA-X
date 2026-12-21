"""Refresh the 14i ledger from the unchanged 14h review. Run from any directory."""
from pathlib import Path
from collections import Counter
import csv

here=Path(__file__).resolve().parent
x=here.parent
out=here/'reference14i'
out.mkdir(exist_ok=True)
with (here/'reference14h/findings.csv').open(encoding='utf-8-sig',newline='') as fp:
    prior=[r for r in csv.DictReader(fp) if r['14h'] in ('Partial','Open')]
assert Counter(r['14h'] for r in prior)=={'Partial':3}
notes="""C13|Changed|src/paint.inc|Separated skin and clothing over 21 mixed layers including mips. Added five optional cape cuts and dyes on compatible rigs including all 20 standard bodies. Verified 590 mesh fits, local and remote cape IDs and the roster. Unusual skeletons and moving cloth contact remain outside this fit. Compare color and clipping on Xbox.
C17|Changed|src/creation.inc|Character creation and known looks use material masks, UV regions, texture changes, colors and the Wisp attachment. Verified custom creation, persistence and returned appearance for a Pale Ice giant and a Gold Wisp. Check the live Xbox result, including armor and camera distance.
C26|Changed|server/shared/directory.go|The paired host now offers the optional S2 directory. Two local clients registered, searched, sorted, inspected, withdrew and joined one group through a result. Ordinary search and duels remain the default. Compatibility with unrelated S2 worlds is unverified."""
byid={}
for row in notes.splitlines():
    k,state,src,note=row.split('|')
    assert k not in byid and state in ('Open','Partial','Changed')
    assert (x/src).is_file(), src
    byid[k]=(state,src,note)
assert len(byid)==len(prior)==3 and set(byid)=={r['ID'] for r in prior}
counts=Counter(v[0] for v in byid.values())
with (out/'findings.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['ID','Priority','Baseline','Feature','14i','Source under xbox','What changed and remaining check','Reference','14h','14h gap'])
    for r in prior:
        w.writerow([r['ID'],r['Priority'],r['Baseline'],r['Feature'],*byid[r['ID']],r['Reference'],r['14h'],r['What changed and remaining check']])
report=['# Build 14i review','', '[Hardware notes](../BUILD14I.md) · [3 findings](findings.csv) · [Previous 5 findings](../reference14h/STATUS.md) · [Original 71 findings](../reference14b/STATUS.md)','',
    'This review carries forward all three partial rows from 14h. Changed means the specific feature has an implementation to try. Partial means only part is implemented or critical evidence is missing. Open means the central comparison remains outstanding. No label certifies a PS2 match. Earlier findings outside this set retain their previous status.','',
    ' · '.join(f'**{v} {k}**' for k,v in counts.items()),'']
for base in ['Disc','Live','World','Community']:
    if not any(r["Baseline"]==base for r in prior):continue
    report+=['## '+base,'','| ID | Finding | 14h | 14i | Evidence and next check |','|---|---|---|---|---|']
    for r in prior:
        if r['Baseline']!=base:continue
        k=r['ID']
        state,path,note=byid[k]
        report.append(f"| {k} | [{r['Feature']}](../../{path}) | {r['14h']} | {state} | {note} |")
    report+=['']
# Keep a second view with the most recent *recorded* result for every ID.
# A narrower follow-up must never silently erase rows from the review.
latest={}
for letter in 'bcdefghi':
    version='14'+letter
    with (here/('reference'+version)/'findings.csv').open(encoding='utf-8-sig',newline='') as fp:
        for row in csv.DictReader(fp):
            latest[row['ID']]=(version,row[version],row)
assert len(latest)==71
with (out/'all-71.csv').open('w',encoding='utf-8',newline='') as fp:
    writer=csv.writer(fp)
    writer.writerow(['ID','Priority','Baseline','Feature','Last review','Last recorded state','Evidence at that review','Source'])
    for k,(ver,status,row) in latest.items():
        detail=row.get('What changed and remaining check') or row.get('Evidence or remaining gap','')
        writer.writerow([k,row['Priority'],row['Baseline'],row['Feature'],ver,status,detail,'../reference'+ver+'/findings.csv'])
report+=['## Earlier partial findings', '',
    'The [combined view of 71 findings](all-71.csv) keeps the last recorded status from each review. Build 14c selected only the Open rows in 14b. Four rows already marked Partial stayed outside later reviews. Recheck them against the current code before deciding how much work remains.', '']
for k,(ver,status,row) in latest.items():
    if status=='Partial':
        report.append(f"- **{k}** {row['Feature']} ({ver}). {row.get('Next','')}")
report.append('')
(out/'STATUS.md').write_text('\n'.join(report),encoding='utf-8')
print(counts)
