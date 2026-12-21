"""Keep one protocol player alongside the test Xbox until it camps or the timer ends."""
import argparse,asyncio,json,sys,time,math
from pathlib import Path
from multiplayer import Client,text,rows,u
async def join(root,other,version,seconds):
    me=Client(root,'Selovar',version)
    start=time.monotonic()
    end=start+seconds
    result={'peer':other,'events':[]}
    name='partner-'+str(time.time_ns())
    def log(kind,detail):
        result['events'].append(dict(at=round(time.monotonic()-start,2),kind=kind,detail=detail))
        print(kind,detail,flush=True)
        (root/(name+'.json')).write_text(json.dumps(result,indent=2))
    try:
        await me.login(True)
        await me.wait(lambda:other in me.actors,'console actor',min(120,seconds))
        seen=me.actors[other];origin=seen['pos']
        log('first sight',seen)
        me.say('Welcome to Halas '+other)
        await asyncio.sleep(1.0)
        me.target=seen['id'];me.send(6,'2I',me.target,0)
        await asyncio.sleep(.45)
        me.send(16,'2I',1,me.target)
        log('invite',other)
        chat=group=0;away=None;last=origin;greeted=False;last_walk=0;going=1
        while time.monotonic()<end and not (root/'end-partner').exists():
            if me.fault:raise me.fault
            actor=me.actors.get(other)
            if actor is None:
                if away is None:away=time.monotonic()
                if time.monotonic()-away>5:break
            else:
                away=None
                if math.dist(actor['pos'],last)>.65:
                    last=actor['pos'];log('Xbox moved',last)
            if not greeted and any(text(member[4:])==other for row in me.msg[126] for member in rows(row,44)):
                greeted=True;me.say('/g Ready for the trail')
            for line in me.msg[106][chat:]:
                if other.lower() in text(line).lower() or 'group' in text(line).lower():log('chat',text(line))
            chat=len(me.msg[106])
            for state in me.msg[126][group:]:log('roster',[text(row[4:]) for row in rows(state,44)])
            group=len(me.msg[126])
            if time.monotonic()-last_walk>12:
                last_walk=time.monotonic();me.vx=going
                for k in range(12):
                    me.pos[0]+=.1*going
                    await asyncio.sleep(.1)
                me.vx=0.;going*=-1
            await asyncio.sleep(.1)
    finally:
        if me.active and not me.fault:
            try:await asyncio.wait_for(me.camp(),4)
            except Exception:pass
        await me.close()
        log('finished',{'camp':me.report.get('camp'),'messages':me.counts()})
        (root/'end-partner').unlink(missing_ok=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('name')
    p.add_argument('--seconds',type=int,default=420)
    p.add_argument('--version',type=lambda x:int(x,0),default=0x5842000c)
    a=p.parse_args()
    asyncio.run(join(a.root.resolve(),a.name,a.version,a.seconds))
