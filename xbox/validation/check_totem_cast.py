"""Cast a real starter spell through the Xbox protocol in a fresh private test world."""
import asyncio
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'manager'))
from check_extensions import Tester, Profiles, configure, load_settings, multiplayer, World, rows, text, u


async def cast(root,events):
    client=Tester(root,11,False)
    try:
        await client.login(False)
        def starter(packet):
            return next((r for r in rows(packet,240) if 'totem' in text(r[28:84]).lower()),None)
        book=await client.receive(108,starter)
        print('Spell list',[(text(r[28:84]),u(r,8)) for r in rows(book,240)])
        spell=starter(book)
        if u(spell,8)>=10:
            client.send(13,'II',u(spell,4),0)
            await client.receive(108,lambda b:starter(b) and u(starter(b),8)==0)
        await client.wait(lambda:client.frames,'actor stream')
        client.send(12,'II',u(spell),client.target)
        await client.wait(lambda:any('plants' in s and client.name in s for s in events),'planted totem',12)
        await client.wait(lambda:any('totem' in text(actor[56:96]).lower() for actor in client.frames),'visible totem in actor stream',8)
        print('PASS',text(spell[28:84]),'cast and returned in the Xbox actor list')
        await client.camp()
    finally:
        await client.close()


if __name__=='__main__':
    payload,seed=(Path(arg).resolve() for arg in sys.argv[1:])
    with tempfile.TemporaryDirectory(prefix='EQX-Totem-') as tmp:
        store=Profiles(Path(tmp),payload,isolated=False)
        store.fetch(seed)
        p=store.create('Local Test')
        multiplayer.directory=lambda _:p
        configure(p,dict(load_settings(p),lan_discovery=False,port=30744,bind='127.0.0.1',
                         open_races=True,custom_classes=True,skin_shades=True,tattoos=True),store.isolated)
        events=[]
        def log(line):
            if 'Siltwind' in line or 'Totem:' in line:
                events.append(line)
                if 'Cast:' in line or 'Totem:' in line:
                    print(line)
        w=World(store,p,log)
        try:
            w.start()
            asyncio.run(cast(store.home,events))
        finally:
            w.stop()
