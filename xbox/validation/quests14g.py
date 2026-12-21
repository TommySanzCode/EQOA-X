"""Reproduce Halas dialogue bursts and crafting on a new private copy only."""
from economy13 import *
async def smith(b):
    await b.interact('Blacksmith McPherson')
    msg=await b.receive(164,lambda r:len(r)>16,6)
    row=next(x for x in rows(msg[16:],76) if b'hammer' in x)
    coin=b.amount()[0];cost=u(row,16)
    assert cost==64
    b.send(39,'5I',0,u(msg),0,0,0)
    b.send(39,'5I',1,u(msg),u(row),u(row,4),cost)
    await asyncio.sleep(.6)
    assert b.amount()[0]==coin
    n=len(b.msg[164])
    await b.interact('Blacksmith McPherson')
    check=await b.after(164,n,lambda r:len(r)>16,6)
    assert check[16:]==msg[16:]
    b.send(39,'5I',1,u(check),u(row),u(row,4),cost)
    await b.wait(lambda:b.amount()[0]==coin-cost,'repair charge',6)
    await b.wait(lambda:any(u(r,24)==1400 and b'hammer' in r for r in rows(b.msg[107][-1],240)),'restored',7)
    print('PASS closed repair ignored and new repair paid',cost,flush=True)

async def play(lab):
    a,b=Player(lab,'Anorve'),Player(lab,'Elvaron')
    try:
        await a.login(True)
        await b.login(True)
        await asyncio.sleep(1)
        for client in [a,b]:
            client.send(43,'II',0x58421402,0)
            await client.receive(187)
            client.send(45,'II',0x58421403,1)
            await client.receive(191)
            client.send(54,'4I96s',15,0x58421404,0x58421405,0x58421406,b'14g')
            await client.receive(200,lambda v:u(v)&(1<<29))
        n=len(a.msg[110])
        await a.interact('Marik McPherson')
        for step in range(5):
            await a.wait(lambda:len(a.msg[110])>n,'Marik response',7)
            await asyncio.sleep(.5)
            pages=a.msg[110][n:];n+=len(pages)
            print('Talk',step,[(u(p),text(p[4:2052])[:25],(len(p)-2052)//128) for p in pages],flush=True)
            if any(b'young cub' in p for p in pages):
                assert len(pages)==6 and all(len(p)==2052 for p in pages)
                assert b'You received a quest!' in pages[-1]
                (lab/'quest-pages.bin').write_bytes(b''.join(pages))
                print('PASS quest acceptance burst',len(pages),flush=True)
                break
            box=next((p for p in pages if len(p)>2052),None)
            assert box is not None
            options=list(map(text,rows(box[2052:],128)))
            print('Offered',options[:5],flush=True)
            answer=next(i for i,o in enumerate(options) if 'Tribunal' in o or 'Warrior' in o or 'Tunic' in o)
            a.send(9,'2I',u(box),answer)
        else:raise AssertionError('No accepted quest')
        a.send(37,'3I',6,1,0)
        book=await a.receive(156,lambda r:u(r)==1)
        print('Recipes',u(book,12),[text(r[12:]) for r in rows(book[24:],76)][:4],flush=True)
        await smith(b)
        assert any(u(r)==1 for r in rows(book[24:],76))
        a.send(37,'3I',7,1,0)
        inspect=await a.receive(157,limit=7)
        assert b'Crude Iron Ore' in inspect and b'Plate Boots Mold' in inspect
        print('PASS recipe detail and ingredients',flush=True)
        await asyncio.sleep(.3)
        a.send(37,'3I',2,1,0)
        result=await a.receive(158,lambda r:u(r)==2,8)
        print('Craft reply',u(result,4),text(result[12:])[:130],flush=True)
        print('Craft chat',[text(m)[:96] for m in a.msg[106][-3:]],flush=True)
        assert b'declined' not in result
        await asyncio.sleep(.8)
        # Both support endpoints are in the disposable loopback world.
        async def help_request(op,key=0,sub=0,msg=b''):
            pos=len(b.msg[163])
            b.send(38,'3I400s' if msg else '3I',op,key,sub,*([msg] if msg else []))
            status=await b.after(163,pos,lambda r:u(r)==op,23)
            print("Private support",op,struct.unpack('<Ii',status)[1],flush=True)
            assert u(status,4)==0
        await help_request(6)
        topics=rows(b.msg[160][-1],136)
        if topics:
            note=b"Local disposable inbox fixture"
            await help_request(0,u(topics[0]),u(topics[0],4),note)
            await help_request(2)
            inbox=rows(b.msg[161][-1],128)
            assert len(inbox)==1
            await help_request(3,u(inbox[0]))
            assert note in b.msg[162][-1]
            key=u(inbox[0])
            follow=b"Local follow-up in the same isolated lab"
            await help_request(1,key,0,follow)
            await help_request(3,key)
            assert follow in b.msg[162][-1] and note in b.msg[162][-1]
            await help_request(4,key)
            await help_request(2)
            assert not b.msg[161][-1]
            print('PASS local ticket, reply, reopen, delete and empty refresh',flush=True)
        await asyncio.gather(a.camp(),b.camp())
    finally:
        await asyncio.gather(a.close(),b.close())

def prepare(old):
    assert old.parent==HERE/'runs' and not (old/'test.pid').exists()
    source=host_run.directory(old)
    assert '0x58421405' in (old/'Frontiers-Server-Source/host/src/reports.rs').read_text()
    for port,proto in [(30744,socket.SOCK_STREAM),(29735,socket.SOCK_STREAM),(30070,socket.SOCK_DGRAM)]:
        with socket.socket(socket.AF_INET,proto) as sock:sock.bind(('127.0.0.1',port))
    lab=fresh(old)
    target=host_run.directory(lab)
    assert not (target/'save').exists()
    shutil.copytree(source/'save',target/'save')
    for n in ['Anorve.test-only','Elvaron.test-only']:shutil.copyfile(old/n,lab/n)
    path=target/'save/world.db'
    with sqlite3.connect(path) as db:
        ids=dict(db.execute('select charname,serverid from characters'))
        assert sorted(ids)==['Anorve','Elvaron']
        for name,npc in [('Anorve','Marik McPherson'),('Elvaron','Blacksmith McPherson')]:
            x,y,z=db.execute('select x_coord,y_coord,z_coord from npcs where npc_name=? and world=0',(npc,)).fetchone()
            db.execute('update characters set x=?,y=?,z=?,world=0 where charname=?',(x+1.6,y+.2,z,name))
        assert db.execute('update charinventory set patternid=1830,remainHP=700 where serverid=? and location=0 and patternid=1297',(ids['Elvaron'],)).rowcount==1
        assert db.execute('update charinventory set patternid=20311,equiploc=19,remainHP=(select maxhp from itempattern where patternid=20311) where serverid=? and location=0 and patternid=715010',(ids['Anorve'],)).rowcount==1
        for old,new in [(8391,20304),(715000,27480)]:
            assert db.execute('update charinventory set patternid=?,stackleft=1 where serverid=? and location=0 and patternid=?',(new,ids['Anorve'],old)).rowcount==1
        db.execute('insert into charrecipes(charid,recipe,ord) values(?,1,0)',(ids['Anorve'],))
        db.execute('insert into charcraftskills(charid,skill,level,rank,xp) values(?,1,10,1,0)',(ids['Anorve'],))
    return lab,path

def verify_saved(lab):
    # Honor the lab's SQLite WAL even after shutdown. A main-file-only read
    # can omit committed quest and inventory rows.
    import hashlib,json
    assert lab.resolve().parent==(HERE/'runs').resolve() and lab.name.startswith('local-eco13-')
    assert not (lab/'test.pid').exists()
    path=host_run.directory(lab)/'save/world.db'
    frames=(lab/'quest-pages.bin').read_bytes()
    assert len(frames)==6*2052
    pages=[text(frames[i+4:i+2052]) for i in range(0,len(frames),2052)]
    assert all(p.startswith('Marik McPherson') for p in pages[:5])
    assert pages[-1]=='You received a quest!'
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
        assert sorted(x[0] for x in db.execute("select charname from characters"))==['Anorve','Elvaron']
        assert db.execute("select count(*) from charquests where questid=100191").fetchone()==(1,)
        title=db.execute("select name from quests where questid=100191").fetchone()[0]
        inventory=db.execute("select patternid,stackleft,remainHP from charinventory where patternid in (1830,20304,27480,701579) order by patternid").fetchall()
        assert len(inventory)==2 and inventory[0]==(1830,1,1400) and inventory[1][:2]==(701579,1),inventory
    artifact={'fixture':lab.name,'quest':100191,'title':title,'npc_pages':5,'notification':pages[-1],
              'packet_bytes':2052,'sha256':hashlib.sha256(frames).hexdigest(),'consumed':[20304,27480],
              'saved_pattern_quantity_durability':inventory}
    dest=HERE/'reference14g/halas.json'
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(artifact,indent=2)+'\n',encoding='utf-8')
    print('PASS saved quest 100191, five Marik pages and a notice, materials consumed, boots and repaired hammer persisted')

if __name__=='__main__':
    if sys.argv[1]=='--verify':
        verify_saved(HERE/'runs'/sys.argv[2])
    else:
        lab,_=prepare(HERE/'runs'/sys.argv[1])
        print('Private quest lab',lab.name,flush=True)
        with server(lab):asyncio.run(play(lab))
        verify_saved(lab)
