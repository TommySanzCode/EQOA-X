"""Reconcile the 71 historical checks without rewriting the 14a audit."""
from pathlib import Path
from collections import Counter
import csv,hashlib,json,re,sqlite3,zipfile,tempfile
here=Path(__file__).resolve().parent
root=here.parents[1]
audit=here/'reference14'
out=here/'reference14b'
out.mkdir(exist_ok=True)
def table(name):
    with (audit/name).open(encoding='utf-8-sig',newline='') as fp:return list(csv.DictReader(fp))
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
files={r['File']:r['SHA256'] for r in table('files.csv')}
rows=table('gaps.csv')
assert len(rows)==len(set(r['ID'] for r in rows))==71
checks={}
for r in rows:
    for col in ['Reference','Port']:
        for site in r[col].split(' | '):
            name,line=site.rsplit(':',1)
            if name not in checks:
                path=root/name
                current=digest(path)
                checks[name]=(current,'unindexed' if name not in files else 'same' if current==files[name] else 'changed',len(path.read_bytes().splitlines()))
            sha,change,n=checks[name]
            assert 0<int(line)<=n,site
            if col=='Reference':assert change=='same',site
with (out/'anchors.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.writer(fp);w.writerow(['File','SHA256','Snapshot','Lines'])
    for k,v in sorted(checks.items()):w.writerow([k,*v])
updates={
'T01':('Tested','The desktop ring test covers easing, flash, visibility and clearing. Occlusion and brightness still need a console capture.'),
'T02':('Changed','Correlated 188 replies and 189 swing notices ignore old selections. Two private clients exercised rapid retargeting and different listener modes. The decoder test injected late replies.'),
'T03':('Changed','Player details use visible entity race and class plus the target reply title and guild. The private pair confirmed race and class. Verify a nonempty guild and title in play.'),
'T04':('Changed','Self selection can now draw icon 211 from a positive player flag. A synthetic flag reached the decoder. Check both HUD positions on hardware.'),
'T05':('Revised','The normal world feed has 24 entity channels. The Xbox packet can hold 48. Preserve incoming order below that limit. Verify 24 occupied channels, vacancies, ties and a rotating crowd.'),
'T06':('Tested','The controller fixture covers selected actions, corpse priority and target cycling. Manual aiming and disabled auto attack need a physical controller trace.'),
'T07':('Open','The host still uses the community attack clock. VIClient::AutoAttackTick also checks sprite type 5. There is no proven equivalent signal for a transformed body here.'),
'T08':('Changed','Failed attacks consult selected equipment slot 18 before animating. Weapon type still controls ammunition and reach. Check hand order and timing.'),
'T09':('Tested','Desktop checks cover the digits, colors and expiry. No matched PS2 trajectory or crowded queue capture.'),
'T10':('Open','The new reply guards cover target and swing state. Cast timing, recovery and interruptions require separate comparisons.'),
'T11':('Partial','Death clears the active selection and disables swings. Resurrection, loot arbitration and reconnect during death remain open.'),
'D02':('Changed','Hold Back for a four-way page. Edit after 16 frames. A private save and restart retained a branch edit. Compare exact glyph spacing, commands and nested editing.'),
'D03':('Changed','Four command mappings added. A private peer received the wave. Check the three other animations on actual hardware.'),
'D09':('Changed','Added the class, race, level, equipment, attack, price, status and seller controls. Search filter tests passed. Picker presentation and real auction results need comparison.'),
'D11':('Partial','The host surfaces filter acknowledgements. Full settings page matching and a dedicated selector remain open.'),
'W01':('Investigated','Six seeded merchants have zero catalog IDs. Two spawn numbers coincide with stock records. No inferred inventory was assigned. See WORLD.md.'),
'W02':('Revised','The Rain aliases, current portals and snow quest acceptance reward exist in the clean seed. The older audit overlooks them. Verify actual unlocks and traversal. See WORLD.md.'),
'W03':('Partial','All six worlds now have plant models and terrain data. Two views in Tunaria rendered in 64 MB xemu. This does not test crossings or boats.'),
'W05':('Partial','Paired clients saw the same peer under different local identifiers. A wave reached the peer. Group transfer, rolls and disconnection still need a trace.'),
'C27':('Platform','Keep the console controller layout. Desktop input schemes are separate community requests.'),
'C28':('Platform','Keep administrative tools off player menus. No player privileges were added.'),
}
with (out/'findings.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.DictWriter(fp,fieldnames=['ID','Priority','Baseline','Feature','14b','Evidence or remaining gap','Next','Reference','14a port anchors','14a classification'])
    w.writeheader()
    for r in rows:
        status,note=updates.get(r['ID'],('Open',r['Difference']))
        w.writerow({'ID':r['ID'],'Priority':r['Priority'],'Baseline':r['Baseline'],'Feature':r['Feature'],'14b':status,
            'Evidence or remaining gap':note,'Next':'Check 24 active slots and preserve order across late channel replacements.' if r['ID']=='T05' else r['Next'],
            'Reference':r['Reference'],'14a port anchors':r['Port'],'14a classification':r['Finding']})
        r.update(status=status,note=note)
lines=['# Build 14b review','',
'All 71 original findings remain traceable. The foliage report is tracked separately as [ground cover](../BUILD14B.md).',
'','[Per-finding evidence and next checks](findings.csv) · [File checks](anchors.csv) · [World data](WORLD.md) · [Historical review](../reference14/AUDIT.md)','',
'The checker verifies the source hashes for all 178 reference citations and tests that all 157 historical port locations still exist. Line numbers in edited files refer to 14a. A hash match establishes which source was examined. It does not establish equivalent behavior.',
'','Changed means code shipped for this item. Tested means a specific existing behavior passed a limited check. Revised means the historical diagnosis needed correction. Partial and investigated items still need work. Open rows retain the 14a finding. Platform rows describe intentional scope differences. No item is certified as a complete match.','',
' · '.join(f'{k} {v}' for k,v in Counter(r['status'] for r in rows).items())]
for group,title in zip('TDLWC',['Combat and targeting','Disc features','Later service features','World and server','Optional community and platform functions']):
    lines+=['','## '+title,'','| ID | Priority | Feature | 14b | Evidence or remaining gap |','|---|---|---|---|---|']
    for r in rows:
        if r['ID'][0]==group:lines.append('| '+' | '.join(r[k].replace('|',' / ') for k in ('ID','Priority','Feature','status','note'))+' |')
(out/'STATUS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(lines[10],len(checks),'unique paths checked')
# Independent analysis of a new installation, with no running or player database opened.
with tempfile.TemporaryDirectory(dir=here/'runs') as d:
    with zipfile.ZipFile(here.parent/'dist/playtests/Build-14b/Frontiers-Host-Windows.zip') as z:
        name=next(n for n in z.namelist() if n.endswith('/initial.db'))
        db=Path(z.extract(name,d))
    c=sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True)
    vendors=list(c.execute("""select n.npc_name,n.id,n.npc_id,n.world,(select count(*) from npcitem i where i.npcid=n.id)
        from npcs n where (n.npc_type&1)=1 and n.npc_id=0 and not exists
        (select 1 from merchant_stock m where m.what='left out' and m.key=n.id) order by n.id"""))
    assert len(vendors)==6, vendors[:8]
    notes=['# Clean 14b seed observations','','## W01 · Empty merchants','',
        'The six reported vendors have no catalog ID. The last column is a diagnostic join by spawn row. A spawn ID does not prove that stock belongs to a merchant. These Windows packages leave the seed unchanged.','',
        '| Vendor | Spawn | Catalog | World | Stock rows by spawn |','|---|---|---|---|---|']
    notes+=['| '+' | '.join(map(str,r))+' |' for r in vendors]
    notes+=['','Compare internal/handlers/buyback.go waresFor and internal/handlers/merchant_real_test.go. Check matching merchant type, region and source before populating anything.','','## W02 · Plane of Sky','',
        'The old test only checked primary pass keys and looked for NPC stock or a quest step reward. It skipped alternate names and quest acceptance events. The route definitions in internal/handlers/skypass.go include the following mappings.','',
        '| Accepted legacy name | Current key | Pattern | NPC item rows |','|---|---|---|---|']
    data=(root/'xbox/server/local/eqoa-server/internal/handlers/skypass.go').read_text(encoding='utf8')
    keys=sorted(set((old,key) for key,old in re.findall(r'Key: "([^"]+)", OldKey: "(Rain Key [1-5])"',data)))
    assert len(keys)==5
    for old,key in keys:
        pattern,count=c.execute('select p.patternid,(select count(*) from npcitem where patternid=p.patternid) from itempattern p where p.itemname=?',(key,)).fetchone()
        notes.append(f'| {old} | {key} | {pattern} | {count} |')
    for x,z in [(4638.6,4655.2),(4265.7,4707.0)]:
        assert c.execute("select 1 from npcs where world=4 and lower(npc_name)='essence of rain' and abs(x_coord-?)<.2 and abs(z_coord-?)<.2",(x,z)).fetchone()
    enabled,giver,requires,events=c.execute('select enabled,giver,requires,events from quests where questid=101307').fetchone()
    assert enabled and any(e['on']=='accept' and e['do']=='give' and '997851*1' in e['items'] for e in json.loads(events))
    assert c.execute("select 1 from itempattern where patternid=997851 and lower(itemname)='snow key'").fetchone()
    c.close()
    notes+=['','The two current fourth-isle approaches have matching Rain essences near (4639, 4655) and (4266, 4707). Missing the legacy Rain 3 Portal alone does not establish a broken route.',
        '',f'Quest 101307 is enabled and requires {requires}. Its giver is {giver}. The acceptance event grants one snow key, pattern 997851. The route describes a waterfall after the first isle. A fabricated Snow Key 1 would change that route.',
        '','These are data and code checks. A new character still needs to complete the chain in play.']
    (out/'WORLD.md').write_text('\n'.join(notes)+'\n',encoding='utf-8')
    print('Checked the clean seed, six vendors, Rain routes and Snow acceptance event')
