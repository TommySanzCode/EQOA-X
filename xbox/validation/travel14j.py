"""Real paired travel and persistence through two logins per destination.
Only offline fixture preparation sets initial positions. The clients then
use ordinary NPC menus and Return Home on loopback. No direct warp injection.
"""
from economy13 import Player,host_run,server,HERE,fresh,rows,u,text
import sys,socket,sqlite3,struct,json,asyncio,math
from contextlib import closing

routes=[
 ('Halwyr','Coachman Dudley',['Moradhim'],'Coachman Doba',['Halas']),
 ('Rathen',"Door to Urglunt's Gate",['Gate'],"Door to Urglunt's Wall",['Wall']),
 ('Odanis','Dockmaster Yarnning',['explore Frontiers'],'Dockmaster Killeron',['Freeport']),
 ('Lavarin','Waysender Brindel',['Lavastorm'],None,[]),
 ('Skylin','Teleporter',['Plane of Sky'],None,[]),
 ('Norwyn','Teleporter',['Raids','Plane of Disease','Noroxus'],None,[]),
]
async def prepare(lab):
    async def create(name):
        p=Player(lab,name)
        try:
            await p.login(False)
            await p.camp()
        finally:await p.close()
    await asyncio.gather(*(create(r[0]) for r in routes))

def setup(lab):
    folder=host_run.directory(lab)
    assert lab.name.startswith('local-eco13-') and not (lab/'test.pid').exists()
    with closing(sqlite3.connect(folder/'save/world.db')) as db,db:
        ids=dict(db.execute('select charname,serverid from characters'))
        assert set(ids)=={r[0] for r in routes}
        for i,(name,npc,_,_,_) in enumerate(routes):
            x,y,z=db.execute('select x_coord,y_coord,z_coord from npcs where npc_name=? and world=0',(npc,)).fetchone()
            db.execute('update characters set x=?,y=?,z=?,world=0,level=? where charname=?',(x+1.6,y+.2,z,1 if i in (0,2) else 60,name))
            # The initial character was saved at level 1. Restore level-60
            # current HP too, so a single guard hit does not end the route.
            if i not in (0,2):
                # Login restores saved vitals separately from the template.
                assert db.execute("update charvitals set hp=1920 where serverid=?",(ids[name],)).rowcount==1
            db.execute("update spells set onHotBar=1,whereonBar=1 where serverid=? and spellid=1623",(ids[name],))
        # Keep the portal's camp point clear through the combat logout delay.
        # Real guard aggro is covered by death14j.py in a separate world.
        changed=db.execute("update npcs set x_coord=x_coord-90 where world=0 and npc_name='cyclops elite guard' and abs(x_coord-11420)<20 and abs(z_coord-21400)<4")
        assert changed.rowcount==2, changed.rowcount
        for town in ['Halas','Moradhim']:
            db.execute("insert or ignore into charcoaches(serverid,town) values(?,?)",(ids[routes[0][0]],town))

async def journey(p,npc,path,world):
    count=len(p.msg[111])
    pos=len(p.msg[110])
    chosen=[]
    if npc:
        await p.interact(npc)
        for _ in range(8):
            await p.wait(lambda:len(p.msg[110])>pos or len(p.msg[111])>count,npc+' response',6)
            if len(p.msg[111])>count:break
            box=p.msg[110][pos];pos+=1
            options=[text(x) for x in rows(box[2052:],128)]
            print(p.name,text(box[4:120]),options[:8],flush=True)
            if not options:continue
            def find(label):
                return next((i for i,s in enumerate(options) if label.casefold() in s.casefold()),None)
            pick=find(path[len(chosen)]) if len(chosen)<len(path) else None
            if pick is not None:chosen.append(options[pick])
            else:
                pick=0 if options==['Done'] else find('yes')
                if pick is None:raise ValueError((npc,options))
                chosen.append(options[pick])
            p.send(9,'2I',u(box),pick)
    else:
        spell=next(r for r in rows(await p.receive(108),240) if text(r[28:84])=='Return Home')
        print(p.name,'Return Home',struct.unpack_from('<3I',spell),flush=True)
        assert u(spell,8)<10
        p.send(12,'II',u(spell),p.target)
        chosen=['Return Home']
    data=await p.after(111,count,wait=25)
    assert u(data,4)==world==p.world,(p.name,u(data,4),p.world)
    p.target=0xffffffff
    await p.wait(lambda:p.frames,'arrival frames',8)
    assert all(math.isfinite(x) for x in p.pos)
    return dict(npc=npc,chosen=chosen,world=p.world,position=p.pos.copy(),frames=len(p.frames))

async def trip(lab,n):
    name,npc,path,back,rpath=routes[n]
    record={'player':name}
    p=Player(lab,name)
    try:
        await p.login(True)
        record['from']=p.pos.copy()
        record['out']=await journey(p,npc,path,n)
        assert not p.msg[143], 'traveler died before camping'
        await p.camp()
        await p.close()
        await asyncio.sleep(.75)
        p=Player(lab,name)
        await p.login(True)
        assert p.world==n and math.dist(p.pos[:3],record['out']['position'][:3])<2,(p.world,p.pos,record)
        record['relogin']=p.pos.copy()
        record['return']=await journey(p,back,rpath,0)
        assert not p.msg[143], 'traveler died on the return leg'
        await p.camp()
        print('PASS',name,n,p.pos,flush=True)
    except Exception as e:
        record['failure']=repr(e)
        print('FAIL',n,repr(e),[text(x)[:120] for x in p.msg[106][-3:]],flush=True)
    finally:await p.close()
    return record

async def test(lab):
    return await asyncio.gather(*(trip(lab,n) for n in range(6)))

if __name__=='__main__':
    old=(HERE/'runs'/sys.argv[1]).resolve()
    host=host_run.directory(old)
    assert not (old/'test.pid').exists()
    assert 'auth_port: 29735' in (host/'config.yaml').read_text() and 'game_port: 30070' in (host/'config.yaml').read_text()
    for port,proto in [(30744,socket.SOCK_STREAM),(29735,socket.SOCK_STREAM),(30070,socket.SOCK_DGRAM)]:
        with socket.socket(socket.AF_INET,proto) as sock:sock.bind(('127.0.0.1',port))
    lab=fresh(old)
    folder=host_run.directory(lab)
    assert lab.name.startswith('local-eco13-') and not (folder/'save').exists()
    cfg=folder/'config.yaml'
    cfg.write_text(cfg.read_text().replace('world:\n','world:\n  teleporter: true\n'))
    with server(lab):asyncio.run(prepare(lab))
    setup(lab)
    with server(lab):trips=asyncio.run(test(lab))
    (lab/'travel14j.json').write_text(json.dumps(trips,indent=2))
    assert all('failure' not in t for t in trips)
    with closing(sqlite3.connect(folder/'save/world.db')) as db:
        for i,t in enumerate(trips):
            world,x,y,z=db.execute('select world,x,y,z from characters where charname=?',(t['player'],)).fetchone()
            assert world==0 and math.dist([x,y,z],t['return']['position'][:3])<2
            assert math.dist([x,y,z],t['from'][:3] if i<3 else [13059.32,54.4,4289.59])<12
            t['saved']=[x,y,z]
    (lab/'travel14j.json').write_text(json.dumps(trips,indent=2))
    print('PASS all six worlds, outbound, camp, relog, return and saved position')

