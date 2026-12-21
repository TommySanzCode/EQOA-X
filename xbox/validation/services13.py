"""Exercise the Xbox protocol with an isolated, offline-prepared three-character fixture."""
from economy13 import *
def stage(lab):
    assert lab.name.startswith('local-eco13-') and not (lab/'test.pid').exists()
    with sqlite3.connect(host_run.directory(lab)/'save/world.db') as db:
        ids=dict(db.execute('select charname,serverid from characters'))
        assert sorted(ids)==sorted(names)
        for name,spot in zip(names,['Merchant Snowcloud','Blacksmith McPherson','Coachman Dudley']):
            x,y,z=db.execute('select x_coord,y_coord,z_coord from npcs where npc_name=? and world=0',(spot,)).fetchone()
            db.execute('update characters set x=?,y=?,z=?,world=0 where charname=?',(x+1.6,y+.2,z,name))
        # Substitute a real, half-worn 128-tunar hammer in a disposable character's pack.
        assert db.execute("update charinventory set patternid=1830,remainHP=700 where serverid=? and location=0 and patternid in (select patternid from itempattern where itemname='Apprentice Sword')",(ids[names[1]],)).rowcount==1
        db.execute("insert or ignore into charcoaches(serverid,town) values(?, 'Moradhim')",(ids[names[2]],))
async def merchant(a):
    await a.interact('Merchant Snowcloud')
    await a.receive(117,lambda b:u(b)==119,6)
    goods=rows(a.msg[119][-1],240)
    i=next(i for i,g in enumerate(goods) if text(g[32:88])=='Steel Bar')
    before=a.amount()[0];price=u(goods[i],16);assert price>0
    a.send(19,'2I',i,1)
    await a.wait(lambda:a.amount()[0]==before-price,'merchant debit',5)
    item=await a.wait(lambda:next((b for b in rows(a.msg[107][-1],240) if text(b[32:88])=='Steel Bar'),None),'steel bar')
    print('PASS buy',price,flush=True)
    a.send(20,'2I',u(item),1)
    await a.wait(lambda:a.amount()[0]==before-price+u(item,16),'merchant sale',6)
    print('PASS sell',u(item,16),flush=True)
async def smith(b):
    await b.interact('Blacksmith McPherson')
    msg=await b.receive(164,lambda r:len(r)>16,6)
    R=next(x for x in rows(msg[16:],76) if b'hammer' in x)
    before=b.amount()[0];cost=u(R,16)
    assert cost==64,(cost,u(R,8),u(R,12))
    b.send(39,'5I',1,u(msg),u(R),u(R,4),cost)
    await b.wait(lambda:b.amount()[0]==before-cost,'repair charge',6)
    await b.wait(lambda:any(u(r,24)==1400 and b'hammer' in r for r in rows(b.msg[107][-1],240)),'restored',7)
    print('PASS smith',cost,flush=True)
async def coach(c):
    await c.interact('Coachman Dudley')
    for i in range(5):
        await c.wait(lambda:len(c.msg[110])>i or c.msg[111],'coach answer',6)
        if c.msg[111]:break
        r=c.msg[110][i];opts=[text(a) for a in rows(r[2052:],128)]
        print('Coach',text(r[4:120]),opts,flush=True)
        sel=next((j for j,t in enumerate(opts) if 'moradhim' in t.lower() or t.lower().startswith('yes,' ) and 'sign' not in t.lower()),0 if not opts else None)
        if sel is None:raise ValueError(opts)
        c.send(9,'2I',u(r),sel)
    await c.receive(111,limit=6)
    await c.wait(lambda:c.frames,'arrival',7)
    assert c.world==0 and abs(c.pos[0]-12971)+abs(c.pos[2]-4684)>1000
    print('PASS coach arrival',c.world,c.pos,len(c.frames),flush=True)
async def run(lab):
    players=[Player(lab,n) for n in names]
    try:
        await asyncio.gather(*(v.login(True) for v in players))
        results=await asyncio.gather(*(fn(p) for fn,p in zip([merchant,smith,coach],players)),return_exceptions=True)
        for v,r in zip(players,results):
            if isinstance(r,Exception):print(v.name,repr(r),[text(x)[:100] for x in v.msg[106][-3:]],v.amount(),flush=True)
        assert results==[None]*3
    finally:
        await asyncio.gather(*(v.camp() for v in players if v.active and not v.fault),return_exceptions=True)
        await asyncio.gather(*(v.close() for v in players))
if __name__=='__main__':
    lab=fresh(HERE/'runs'/sys.argv[1])
    with server(lab):asyncio.run(go(lab,0))
    stage(lab)
    with server(lab):asyncio.run(run(lab))
    (lab/'services.json').write_text(json.dumps(dict(merchant=True,smith=True,coach=True)))
