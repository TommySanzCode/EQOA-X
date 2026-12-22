"""Buy the starter world's ordinary dice through the Xbox protocol on loopback.

Run with --baseline against the previous binary to reproduce the missing roll.
The test only changes the spawn position on its own copy of the starter DB.
"""
import argparse
import asyncio
import contextlib
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'manager'))
from profiles import Profiles, configure, load_settings
from runtime import World
import multiplayer
from multiplayer import Client, text, u, rows

VENDOR='Merchant Mintopp'
ITEM=8769
ROLL=re.compile(r'Fairwyn rolls ([1-6]) and ([1-6]) \(two dice\)\.')

def catalog(data):
    count,tail=divmod(len(data)-4,241)
    assert not tail and u(data)>0
    return rows(data[4:4+count*240],240)

def bag(c):
    return next((r for r in catalog(c.msg[216][-1]) if text(r[32:88]).lower()=='dice'),None)

def rolls(c):
    return [text(m) for m in c.msg[106] if b'Fairwyn rolls ' in m]

async def purchase(c):
    await c.receive(216)
    assert not bag(c)
    vendor=await c.wait(lambda:next((r for r in c.frames if text(r[56:96])==VENDOR),None),VENDOR,8)
    c.target=u(vendor)
    c.send(6,'2I',c.target,1)
    await asyncio.sleep(.25)
    c.send(7,'2I',c.target,0)
    hello=await c.receive(117,lambda b:u(b)==119,8)
    page=c.msg[217][-1]
    slot,item=next((i,r) for i,r in enumerate(catalog(page)) if text(r[32:88]).lower()=='dice')
    print('Shop',VENDOR,'slot',slot,'description',text(item[88:]))
    assert 'one to six' in text(item[88:])
    cost=u(item,16)
    before=u(c.msg[124][-1])
    c.send(19,'5I',slot,1,u(page),u(hello,4),0)
    await c.wait(lambda:bag(c) and u(c.msg[124][-1])==before-cost,'buy and debit',8)
    c.send(23,'2I',0,0)
    await asyncio.sleep(.25)
    print('Bought 1 vendor pair for',cost,'tunar')
    return before-cost

async def run(root,baseline,logs):
    buyer=Client(root,'Fairwyn')
    witness=Client(root,'Merelda')
    try:
        for c in (buyer,witness):
            await c.login(False)
            c.send(43,'2I',0x58421402,0)
            await c.receive(187,limit=5)
            c.send(59,'2I',0x5842140c,0)
            c.send(45,'2I',0x58421403,1)
        await buyer.wait(lambda:witness.name in buyer.actors,'nearby witness')
        balance=await purchase(buyer)
        key=u(bag(buyer))
        for i,interaction in enumerate((1,0)):
            if i:await asyncio.sleep(2.15)
            buyer.send(11,'2I',key,interaction)
            if baseline:
                await asyncio.sleep(1.0)
                assert not rolls(buyer) and not rolls(witness)
                continue
            for c in (buyer,witness):
                await c.wait(lambda:len(rolls(c))>i,'dice result',5)
            assert rolls(buyer)==rolls(witness) and len(rolls(buyer))==i+1
            assert ROLL.fullmatch(rolls(buyer)[-1]),rolls(buyer)
            print('Buyer and witness:',rolls(buyer)[-1])
            buyer.send(11,'2I',key,interaction)
            await asyncio.sleep(.45)
            assert len(rolls(buyer))==i+1 and rolls(buyer)==rolls(witness)
        if baseline:
            matches=[s for s in logs if 'InteractItem' in s and 'dice' in s.lower()]
            assert len(matches)>=2, matches
            print('Reproduced',matches[-1])
        buyer.say('/roll 6')
        for c in (buyer,witness):
            await c.receive(106,lambda b:re.search(rb'Fairwyn rolls [1-6] \(1 to 6\)',b),5)
        assert u(bag(buyer),8)==1 and u(buyer.msg[124][-1])==balance
        for c in (buyer,witness):await c.camp()
        return balance
    finally:
        for c in (buyer,witness):await c.close()

def test(payload,seed,baseline):
    with tempfile.TemporaryDirectory(prefix='EQX-vendor-') as tmp:
        store=Profiles(Path(tmp),payload,isolated=False)
        store.fetch(seed)
        p=store.create('Local Test')
        multiplayer.directory=lambda _:p
        configure(p,dict(load_settings(p),bind='127.0.0.1',port=30744,lan_discovery=False),store.isolated)
        save=p/'save/world.db'
        save.parent.mkdir(exist_ok=True)
        shutil.copyfile(store.seed,save)
        with contextlib.closing(sqlite3.connect(save)) as db:
            x,y,z=db.execute('select x_coord,y_coord,z_coord from npcs where npc_name=? and world=0',(VENDOR,)).fetchone()
            assert db.execute('update defaultcharacter set x=?, y=?, z=?, world=0 where race=6 and tclass=0',(x+1.6,y+.2,z)).rowcount==1
            db.commit()
        events=[]
        def log(line):
            if any(w in line for w in ('InteractItem','Roll:','Dice:','Fairwyn','Mintopp')):
                events.append(line)
        w=World(store,p,log)
        try:
            w.start()
            balance=asyncio.run(run(store.home,baseline,events))
        finally:
            w.stop()
        with contextlib.closing(sqlite3.connect(save)) as db:
            owned=db.execute('select sum(i.stackleft),c.tunar from charinventory i join characters c using(serverid) where c.charname=? and i.patternid=? and i.location=0',('Fairwyn',ITEM)).fetchone()
            assert owned==(1,balance),owned
        print('PASS', 'unfixed server reproduced' if baseline else 'vendor item used twice, shared and throttled', 'stack saved and /roll 6 independent')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('payload',type=Path)
    ap.add_argument('seed',type=Path)
    ap.add_argument('--baseline',action='store_true')
    a=ap.parse_args()
    test(a.payload.resolve(),a.seed.resolve(),a.baseline)
