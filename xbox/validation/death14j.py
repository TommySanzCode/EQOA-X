"""Two level-one private fixtures at the Urglunt entrance. Normal aggro and respawn."""
from economy13 import fresh,host_run,HERE,server,Player,u,text
import sys,asyncio,sqlite3,socket,shutil,math,time
from contextlib import closing
async def die(root,name,rejoin):
    p=Player(root,name)
    try:
        await p.login(True)
        pos=p.pos[:3]
        assert p.world==0 and abs(pos[0]-11421.5)<1
        p.send(58,'II',0x5842140b,0)
        await p.receive(143,limit=24)
        at=time.monotonic()
        door=await p.wait(lambda:next((u(row) for row in p.frames if text(row[56:96])=="Door to Urglunt's Gate"),None),'door still in view',4)
        questions=len(p.msg[110])
        p.send(6,'II',door,0)
        p.send(7,'II',door,0)
        await asyncio.sleep(1)
        assert not p.msg[111] and len(p.msg[110])==questions
        if rejoin:
            await p.camp()
            await p.close()
            await asyncio.sleep(.9)
            p=Player(root,name)
            await p.login(True)
            assert p.world==0 and math.dist(pos,p.pos[:3])<1
            print('PASS died, blocked stale doorway, camp and reconnect to retained position',flush=True)
        else:
            await p.after(104,1,wait=24)
            assert len(p.msg[143])==1 and not p.msg[111] and p.world==0 and math.dist(p.pos[:3],pos)>100
            print('PASS died, blocked stale doorway, full respawn at',p.pos,'after',round(time.monotonic()-at,1),'seconds',flush=True)
        await p.camp()
    finally:await p.close()
if __name__=='__main__':
    old=(HERE/'runs'/sys.argv[1]).resolve()
    host=host_run.directory(old)
    assert not (old/'test.pid').exists() and old.parent==(HERE/'runs').resolve()
    assert 'auth_port: 29735' in (host/'config.yaml').read_text() and 'game_port: 30070' in (host/'config.yaml').read_text()
    for port,proto in [(30744,socket.SOCK_STREAM),(29735,socket.SOCK_STREAM),(30070,socket.SOCK_DGRAM)]:
        with socket.socket(socket.AF_INET,proto) as sock:sock.bind(('127.0.0.1',port))
    root=fresh(old)
    folder=host_run.directory(root)
    assert root.name.startswith('local-eco13-') and not (folder/'save').exists()
    shutil.copytree(host/'save',folder/'save')
    for name in ('Anorve.test-only','Elvaron.test-only'):shutil.copyfile(old/name,root/name)
    with closing(sqlite3.connect(folder/'save/world.db')) as db,db:
        assert db.execute("update characters set x=11421.5,y=80.26,z=21408.0,world=0 where charname in ('Anorve','Elvaron') and level=1").rowcount==2
    with server(root):
        asyncio.run(die(root,'Anorve',False))
        asyncio.run(die(root,'Elvaron',True))
    with closing(sqlite3.connect(folder/'save/world.db')) as db:
        rez=db.execute('select serverid,world,x,placed,left_ms from charrez where serverid in (1,2)').fetchall()
        assert len(rez)==2 and all(w==0 and abs(x-11421.5)<1 and placed and 0<ms<=1800000 for k,w,x,placed,ms in rez),rez
        print('PASS two retained resurrection chances, each points to its own death')
