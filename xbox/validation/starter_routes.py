"""Join the disc-supported creation choices to a read-only community seed.
No accounts, save databases, server connections or game-state writes.
"""
from pathlib import Path
import csv, json, math, re, sqlite3
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / 'server/local/eqoa.db'
SRC = ROOT / 'src'
RACES = 'Human Elf Dark-Elf Gnome Dwarf Troll Barbarian Halfling Erudite Ogre'.split()
CLASSES = 'Warrior Ranger Paladin Shadowknight Monk Bard Rogue Druid Shaman Cleric Magician Necromancer Enchanter Wizard Alchemist'.split()
TOWNS = ['','', 'Neriak','Klick-Anon','Moradhim','Grobb','Halas','Rivervale','Highbourne','Oggok']
def town(r,c,h):
    if not r:
        if c in (1,7): return 'Surefall Glade'
        if c==4:return 'Shon-To Monastery'
        return 'Freeport' if h==1 else 'Qeynos'
    if r==1:return 'Tethelin' if c in (1,5,6,7) else 'Fayspires'
    return TOWNS[r]

def records():
    db=sqlite3.connect(SEED.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    db.row_factory=sqlite3.Row
    run=db.execute
    ui=(ROOT/'content/ui_data.hpp').read_text().split('constexpr Race races[]={')[1].split('};')[0]
    masks=[int(x) for x in re.findall(r'\},(\d+),[-.\df]+,',ui)]
    human=re.search(r'd.city==1\?0x(\w+):d.city==2\?0x(\w+):',(SRC/'field.cpp').read_text())
    assert len(masks)==10 and human
    options=[(0,i+1,int(m,16)) for i,m in enumerate(human.groups())]+[(r,0,masks[r]) for r in range(1,10)]
    import sys
    sys.path.insert(0,str(ROOT/'server'))
    from prepare import SERVER_DIR
    server=(SERVER_DIR/'internal/database/newchar.go').read_text()
    block=server.split('var startingAbilities =')[1].split('\n}')[0]
    abilities={int(i):[int(a) for a in ids.split(',')]+[1623] for i,ids in re.findall(r'(\d+):\s*\{([0-9, ]+)\}',block)}
    assert len(abilities)==15
    spells=dict(run('select spellid,spellname from spellpattern'))
    # Also offered by the host when present in its particular seed.
    if 908034 in spells:abilities[4].append(908034)
    quests=list(run("""select * from quests where enabled=1 and minlevel between 1 and 3
                       and source like 'EQOA-Data 1-20/%' order by minlevel,questid"""))
    # Rebuilt quests can live outside the original 1-20 source tree.
    by_prev={}
    for row in run('select * from quests where enabled=1 and minlevel in (2,3)'):
        by_prev.setdefault(str(row['requires']),[]).append(row)
    npcs={}
    for n,w,x,y,z in run("select npc_name,world,x_coord,y_coord,z_coord from npcs where world<6"):
        npcs.setdefault((n.casefold(),w),[]).append((x,y,z))
    for r,h,mask in options:
        for c in range(15):
            if not mask>>c&1:continue
            city=town(r,c,h)
            start=run("""select world,x,y,z,facing from defaultcharacter where race=? and tclass=?
                         and humtype=? and world<6 order by defaultCharacterID limit 1""",(r,c,h)).fetchone()
            assert start, (r,c,h)
            w,x,y,z,yaw=start
            kit=list(run("""select a.patternid,a.count,p.itemname,p.levelreq,p.equipslot from startitems a
                        left join itempattern p using(patternid) where a.race=? and a.class=? and a.humtype=? order by a.id""",(r,c,h)))
            cache=[]
            for row in quests:
                if str(c) not in row['classes'].replace(' ','').split(',') or str(r) not in row['races'].replace(' ','').split(','):continue
                if row['minlevel']!=1:continue
                for pos in npcs.get((row['giver'].casefold(),w),[]):
                    cache.append((math.dist((x,y,z),pos),row['questid'],pos,row))
            cache.sort(key=lambda a:a[0])
            issues=[]
            if not cache or cache[0][0]>100:issues.append('Check first instructor')
            if not kit or any(not i['itemname'] for i in kit):issues.append('Check kit')
            if any(i not in spells for i in abilities[c]):issues.append('Check spells')
            route=[]
            if cache and cache[0][0]<=100:
                distance,_,where,first=cache[0]
                prefix=first['source'].split('/L')[0]+'/'
                chain=[first]
                for level in (2,3):
                    matches=[a for a in by_prev.get(str(chain[-1]['questid']),[])
                             if a['minlevel']==level and str(c) in a['classes'].replace(' ','').split(',')
                             and str(r) in a['races'].replace(' ','').split(',')]
                    original=[a for a in matches if a['source'].startswith(prefix)]
                    if len(original or matches)!=1:break
                    chain.append((original or matches)[0])
                for a in chain:
                    if a['questid']:
                        steps=list(run("""select step,kind,target,items,count,journal,xp,rewarditems,spells from queststeps
                                            where questid=? order by step""",(a['questid'],)))
                        route.append(dict(id=a['questid'],level=a['minlevel'],quest=a['name'],giver=a['giver'],
                                          requires=a['requires'],source=a['source'],steps=[dict(t) for t in steps]))
                if [a['level'] for a in route]!=[1,2,3]:issues.append('Check chain')
            yield dict(race=r,job=c,side=h,city=city,world=w,spawn=[x,y,z],heading=yaw,kit=[dict(i) for i in kit],
                       abilities=[spells.get(i,'?') for i in abilities[c]],
                       distance=round(cache[0][0],2) if cache else None,giver_pos=cache[0][2] if route else None,
                       route=route,issues=issues)
    db.close()

def export():
    rows=list(records())
    out=ROOT/'validation/starter11'
    out.mkdir(exist_ok=True)
    (out/'routes.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    with (out/'cities.csv').open('w',newline='',encoding='utf-8-sig') as f:
        wr=csv.writer(f)
        wr.writerow(['Race','Class','Origin','World','X','Y','Z','Starting equipment and items','Class abilities and Return Home','Instructor distance','Level 1','Level 2','Level 3','Review','Playthrough'])
        for a in rows:
            titles={q['level']:str(q['id'])+' '+q['giver']+' - '+q['quest'] for q in a['route']}
            wr.writerow([RACES[a['race']],CLASSES[a['job']],a['city'],a['world'],*a['spawn'],
                         ', '.join(str(i['count'])+' x '+str(i['itemname']) for i in a['kit']),', '.join(a['abilities']),a['distance'],
                         *(titles.get(j,'') for j in (1,2,3)),', '.join(a['issues']),'Pending'])
    print(len(rows), 'choices,',len(set(a['city'] for a in rows)), 'locations,',Counter(i for a in rows for i in a['issues']))
    for a in rows:
        if a['issues']:print(a['race'],a['job'],a['city'],a['distance'],a['issues'])
    header=['// Generated from Build 05 initial.db by validation/starter_routes.py.',
            '// Hints only. Quest state, characters, items and rewards belong to the host.',
            '#pragma once','namespace origins {',
            'struct Task {const char *name,*giver,*steps[5];};',
            'struct Route {unsigned race,job,side,world;float x,z;const char *city,*kit,*spells;Task levels[3];};',
            'constexpr Route routes[]={']
    def lit(value):
        return json.dumps(value.encode('ascii','replace').decode('ascii'))
    for a in rows:
        if len(a['route'])!=3 or a['issues']:
            raise ValueError('Incomplete starter data. See cities.csv')
        tasks=[]
        for q in a['route']:
            tips=[s['journal'] for s in q['steps'] if s['journal']]
            assert len(tips)<=5
            tasks.append('{'+lit(q['quest'])+','+lit(q['giver'])+',{'+','.join(map(lit,tips))+'}}')
        kit=', '.join(i['itemname']+(' x'+str(i['count']) if i['count']>1 else '') for i in a['kit'])
        header.append('{%d,%d,%d,%d,%.3ff,%.3ff,%s,%s,%s,{%s}},'%(
            a['race'],a['job'],a['side'],a['world'],a['spawn'][0],a['spawn'][2],lit(a['city']),lit(kit),
            lit(', '.join(a['abilities'])),','.join(tasks)))
    (SRC/'starter_routes.hpp').write_bytes(('\n'.join(header+['};','}'])+'\n').encode())
    return rows

if __name__=='__main__':export()
