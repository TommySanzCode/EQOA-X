"""Audit the current clean server seed against the Xbox creation masks."""
import csv,hashlib,json,sqlite3
from pathlib import Path
from zipfile import ZipFile
import starter_routes as starter
q=Path(__file__).resolve().parent
out=q/'reference14g'
out.mkdir(exist_ok=True)
starter.SEED=seed=q.parent/'dist/playtests/Build-13b/Frontiers-Host/initial.db'
if not seed.is_file():starter.SEED=seed=q.parent/'dist/playtests/Build-05/Frontiers-Host/initial.db'
source=q.parent/'dist/playtests/Build-14g/Frontiers-Host-Windows.zip'
if not source.exists():source=q.parent/'dist/playtests/Build-13b/Frontiers-Host-Windows.zip'
with ZipFile(source) as z,z.open('Frontiers-Host/initial.db') as f,seed.open('rb') as base:
    actual=hashlib.file_digest(f,'sha256').hexdigest()
    assert actual==hashlib.file_digest(base,'sha256').hexdigest()
rows=list(starter.records())
with sqlite3.connect(seed.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db:
    choices={(r['race'],r['job'],r['side']) for r in rows}
    assert len(choices)==len(rows)==75
    raw=set(db.execute('select race,tclass,humtype from defaultcharacter where world<6'))
    assert choices<=raw
    checks=[]
    rewards=[]
    for r in rows:
        key=r['race'],r['job'],r['side']
        assert not r['issues'],(key,r['issues'])
        assert db.execute('select level from defaultcharacter where race=? and tclass=? and humtype=? and world<6 order by defaultcharacterid limit 1',key).fetchone()==(1,)
        assert all(item['count']>0 and item['itemname'] for item in r['kit'])
        assert [q['level'] for q in r['route']]==[1,2,3]
        first=r['route'][0]
        assert first['steps']
        gates=db.execute('select classes,races,minlevel,maxlevel from quests where questid=? and enabled=1',(first['id'],)).fetchone()
        assert str(r['job']) in gates[0].replace(' ','').split(',') and str(r['race']) in gates[1].replace(' ','').split(',')
        assert gates[2]==1 and (gates[3]==0 or gates[3]>=1)
        for stage in r['route']:
            qid=stage['id']
            level=stage['level']
            gate=db.execute('select classes,races,minlevel from quests where questid=? and enabled=1',(qid,)).fetchone()
            assert gate and int(gate[0])==r['job'] and gate[2]==level and str(r['race']) in gate[1].replace(' ','').split(','),(qid,key,gate)
            grants=db.execute('select step,xp,rewarditems,spells from queststeps where questid=? order by step',(qid,)).fetchall()
            xp=sum(g[1] for g in grants)
            assert xp==(430,2200,6900)[level-1],(qid,xp)
            items=[];spells=[]
            for step,_,loot,spell in grants:
                if loot:
                    item=db.execute('select itemname from itempattern where patternid=?',(int(loot),)).fetchone()
                    assert item and item[0],(qid,loot)
                    items.append(item[0])
                if spell:
                    ability=db.execute('select spellname,abilitylvl from spellpattern join classspells using(spellid) where spellid=? and class=?',(int(spell),r['job'])).fetchone()
                    assert ability and ability[0] and ability[1]<=level,(qid,spell)
                    spells.append(ability[0])
            if level==3:assert grants[-1][2] or grants[-1][3],qid
            rewards.append([qid,r['job'],level,len(grants),xp,' / '.join(items),' / '.join(spells)])
        checks.append([starter.RACES[r['race']],starter.CLASSES[r['job']],r['side'],r['city'],first['giver'],r['distance'],len(r['kit']),len(r['abilities']),*[x['id'] for x in r['route']]])
with (out/'starts.csv').open('w',encoding='utf-8',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(['Race','Class','Origin','City','Candidate instructor','Distance','Kit rows','Abilities','First','Second','Third'])
    writer.writerows(checks)
print('Starting data checks',len(checks),'classes',len(set(x[1] for x in checks)),'cities',len(set(x[3] for x in checks)),'extra database combinations',len(raw-choices),'seed',actual)
assert len(set(r[0] for r in rewards))==225
with (out/'rewards.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f)
    w.writerow(['Quest','Class','Level','Steps','XP','Items','Spells'])
    w.writerows(rewards)
print('Rewards',len(rewards),'steps',sum(x[3] for x in rewards),'quest rows with spells',sum(bool(r[6]) for r in rewards))
