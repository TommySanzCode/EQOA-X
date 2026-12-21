"""Small two-peer protocol check, only on an isolated loopback world. No emulator."""
import asyncio, json, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
import host_run, multiplayer as mp
HERE=Path(__file__).resolve().parent

def lab():
    # Reuse only the offline Build 05 programs, settings and map data.
    # Never copy a profile, a character database or server identity.
    template=HERE/'runs/local-_4nz73rd'
    src=host_run.directory(template)
    origin=json.loads((template/'origin.json').read_text())
    assert origin['source']=='Build-05'
    root=Path(tempfile.mkdtemp(dir=HERE/'runs',prefix='local-social12-'))
    dst=root/'Frontiers-Host'
    dst.mkdir()
    for name in ['session.exe','gameserver.exe','config.yaml','host.ini','initial.db']:
        shutil.copyfile(src/name,dst/name)
    shutil.copytree(src/'worlds',dst/'worlds')
    origin.update(host=str(dst),template=template.name)
    (root/'origin.json').write_text(json.dumps(origin,indent=2))
    return root

async def pair(a,b,passed):
    # Both players are now grouped in Halas. Check a real invitation, one
    # changed offer and cancellation, without awarding any local inventory.
    def trade(c,op,arg=0,count=0):
        rev=mp.u(c.msg[138][-1]) if c.msg[138] else 0
        c.send(32,'4I',op,arg,count,rev)
    def phase(n):return lambda data:mp.u(data,4)==n
    a.target=a.actors[b.name]['id']
    a.send(6,'2I',a.target,0)
    await asyncio.sleep(.3)
    trade(a,0,a.target)
    invite=await b.receive(138,phase(2),8)
    assert mp.text(invite[36:76])==a.name
    trade(b,2)
    for c in (a,b):await c.receive(138,phase(3),8)
    passed('trade partner and two open offers')
    source=next(row for row in mp.rows(a.msg[107][-1],240) if mp.u(row,8)>1)
    trade(a,3,mp.u(source),1)
    await a.receive(138,lambda x:mp.u(x,24)==1 and not mp.u(x,12)&4,8)
    offer=await b.receive(138,lambda x:mp.u(x,28)==1,8)
    assert mp.u(offer,84)==1 and mp.text(offer[88:144])==mp.text(source[32:88])
    trade(b,6)
    await a.receive(138,lambda x:mp.u(x,12)&2,8)
    await b.receive(138,lambda x:mp.u(x,12)&1,8)
    trade(a,4,0)
    for c in (a,b):
        await c.wait(lambda:phase(3)(c.msg[138][-1]) and
            not any(mp.u(c.msg[138][-1],k) for k in (12,24,28)),'revised offer cleared consent',8)
    passed('one stack offered, other player accepted, edit cleared acceptance on both')
    trade(a,1)
    for c in (a,b):await c.receive(138,phase(0),8)
    passed('cancellation reported to both')
    await a.camp()
    before=len(b.msg[183])
    b.send(31,'I',8282)
    await b.wait(lambda:len(b.msg[183])>before,'remaining peer heartbeat',5)
    passed('second connection remained active after first camp')

def run():
    with socket.socket() as check:check.bind(('127.0.0.1',30744))
    root=lab()
    print(root,flush=True)
    p=subprocess.Popen([sys.executable,'-B',str(HERE/'host_run.py'),str(root)])
    try:
        stop=time.monotonic()+45
        while time.monotonic()<stop:
            if p.poll() is not None:raise RuntimeError('Private host exited')
            if (root/'Frontiers-Host/save/server-identity.bin').is_file():
                time.sleep(.8)
                break
            time.sleep(.25)
        else:raise TimeoutError('Private server did not start')
        asyncio.run(mp.main(root,False,0x5842000c,extra=pair))
    finally:
        if p.poll() is None:
            (root/'stop').touch()
            if p.wait(timeout=70):raise RuntimeError('See isolated host log')

if __name__=='__main__':run()
