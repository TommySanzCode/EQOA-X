"""Check optional equipped and dyed cape data in a private snapshot."""
import sqlite3
from economy13 import fresh,host_run,HERE,server,Player,u,rows,text
import sys,asyncio,shutil,socket,struct,os
class Wearer(Player):
    def send(self,k,fmt='',*args):
        if k==2:
            super().send(51,'II',0x58421403,0)
            super().send(55,'II',0x58421408,0x58421409)
        super().send(k,fmt,*args)
async def run(root):
    a=Wearer(root,'Anorve')
    b=Wearer(root,'Elvaron')
    try:
        for c in (a,b):
            await c.login(True)
            data=await c.receive(213,lambda d:any(u(r)==1 and u(r,8)==1 for r in rows(d,16)),8)
            print('cape',c.name,[struct.unpack('<4I',r) for r in rows(data,16)])
            if c is b:await b.wait(lambda:any(text(row[56:96])=='Anorve' for row in b.frames),'Anorve visible',6)
            actor=500000001 if c is a else next(u(row) for row in b.frames if text(row[56:96])=='Anorve')
            assert any(u(r)==1 and u(r,4)==actor and u(r,8)==1 and u(r,12)==0x37acdbff for r in rows(data,16))
        assert any(u(r)==0 and u(r,8)==1 and u(r,12)==0x37acdbff for d in a.msg[213] for r in rows(d,16))
        print('PASS cape at selection, on wearer and on second player view')
        await asyncio.gather(a.camp(),b.camp())
    finally:await asyncio.gather(a.close(),b.close())
if __name__=='__main__':
    old=(HERE/'runs'/sys.argv[1]).resolve()
    host=host_run.directory(old)
    assert not (old/'test.pid').exists()
    for f in ('host/src/community.rs','host/src/intro.rs'):
        assert (old/'Frontiers-Server-Source'/f).is_file()
    assert 'auth_port: 29735' in (host/'config.yaml').read_text() and 'game_port: 30070' in (host/'config.yaml').read_text()
    for port,proto in [(30744,socket.SOCK_STREAM),(29735,socket.SOCK_STREAM),(30070,socket.SOCK_DGRAM)]:
        with socket.socket(socket.AF_INET,proto) as sock:sock.bind(('127.0.0.1',port))
    root=fresh(old)
    folder=host_run.directory(root)
    assert root.name.startswith('local-eco13-') and not (folder/'save').exists()
    shutil.copytree(host/'save',folder/'save')
    shutil.copyfile(old/'Anorve.test-only',root/'Anorve.test-only')
    shutil.copyfile(old/'Elvaron.test-only',root/'Elvaron.test-only')
    cfg=folder/'config.yaml'
    cfg.write_text(cfg.read_text().replace('world:\n','world:\n  capes: true\n'))
    db=sqlite3.connect(folder/'save/world.db')
    with db:
        assert db.execute('select model from itempattern where patternid=717001').fetchone()==(1,)
        db.execute('insert into charinventory select max(itemid)+1,1,1,100,0,717001,22,0,7 from charinventory')
        db.execute('insert into chardyes values(1,10,?,"","")',(0x37acdbff,))
    db.close()
    with server(root):asyncio.run(run(root))
