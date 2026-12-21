"""Isolated cold entry and inventory smoke test. Fixture teleport is offline."""
from economy13 import *
async def replay(lab,worlds):
    players=[Player(lab,n) for n in names[:len(worlds)]]
    try:
        for a,w in zip(players,worlds):
            await a.login(True)
            assert a.world==w,(a.world,w)
            a.send(42,'24I',0,0,0x58421301,*([0]*21))
            if legacy:
                await a.interact('Banker Fredrick')
                await a.receive(117,lambda x:u(x)==123,7)
                await a.bank_money(100)
                assert not a.msg[184] and not a.msg[186]
                print('legacy PASS',a.amount(),flush=True)
            else:
                await a.receive(184,lambda b:u(b,8)==0x58421301,5)
                a.send(37,'3I',0,0,0)
                await a.receive(159,limit=6)
                a.send(37,'3I',6,0,0)
                await a.receive(156,limit=7)
                print('PASS entry and workshop',w,flush=True)
    finally:
        await asyncio.gather(*(v.camp() for v in players if v.active and not v.fault),return_exceptions=True)
        await asyncio.gather(*(v.close() for v in players))
if __name__=='__main__':
    legacy='--legacy' in sys.argv
    lab=fresh(HERE/'runs'/sys.argv[1])
    with server(lab):asyncio.run(go(lab,0))
    if legacy:
        setup(lab,'Banker Fredrick')
        with server(lab):asyncio.run(replay(lab,[0]))
    else:
        stops=json.loads(Path(sys.argv[2]).read_text())
        for worlds in [[0,1,2],[3,4,5]]:
            assert lab.name.startswith('local-eco13-') and not (lab/'test.pid').exists()
            with sqlite3.connect(host_run.directory(lab)/'save/world.db') as db:
                assert sorted(n[0] for n in db.execute('select charname from characters'))==sorted(names)
                for n,w in zip(names,worlds):
                    feet=next(v['feet'] for v in stops if v['world']==w)
                    db.execute('update characters set x=?,y=?,z=?,world=? where charname=?',(*feet,w,n))
            with server(lab):asyncio.run(replay(lab,worlds))
    (lab/'entry.json').write_text(json.dumps({'legacy':legacy,'worlds':[0] if legacy else list(range(6))}))
