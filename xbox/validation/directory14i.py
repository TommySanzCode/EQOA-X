"""Opt-in S2 search on the paired Go world. Private lab only."""
from economy13 import fresh,host_run,HERE,server,Player,u,rows,text
import sys,asyncio,shutil,socket,struct,os
async def run(root):
    a=Player(root,'Anorve')
    b=Player(root,'Elvaron')
    def cmd(c,op,v=0,p=0,q=0):
        c.send(54,'4I96s',op,v,p,q,b'14i')
    async def page(kind,op,v=0,p=0,q=0,has=None):
        prev=len(a.msg[198])
        cmd(a,op,v,p,q)
        pkt=await a.after(198,prev,lambda d:u(d)==kind and (has==None or (has in d)),6)
        print('page',kind,u(pkt,4),u(pkt,8),[text(r[4:]) for r in rows(pkt[16:],96)],flush=True)
        return pkt
    try:
        for c in (a,b):
            await c.login(True)
            c.send(43,'II',0x58421402,0)
            await c.receive(187)
            c.send(45,'II',0x58421403,1)
            await c.receive(191)
            cmd(c,15,0x58421404,0x58421405,0x58421406)
            await c.receive(200,lambda d:u(d)&(1<<24))
        cmd(b,8)
        await asyncio.sleep(.5)
        p=await page(1,1,1,1|(60<<8),0,b'Elvaron')
        assert len(p)==112 and u(p,12)==4
        p=await page(1,45,1,u(p,4))
        assert u(p,8)==1 and b'Elvaron' in p
        info=await page(22,40,0,u(p,4))
        assert b'Invite to group' in info and b'Group size' in info and b'Zone' in info
        back=await page(1,44,0,u(info,4))
        assert b'Elvaron' in back
        cmd(b,9)
        await asyncio.sleep(.5)
        assert len(await page(1,1,1,1|(60<<8)))==16
        cmd(b,8)
        await asyncio.sleep(.5)
        p=await page(1,1,1,1|(60<<8),0,b'Elvaron')
        info=await page(22,40,0,u(p,4))
        await page(22,43,1,u(info,4))
        invite=await b.receive(121,lambda d:text(d[4:])==a.name and u(d)!=0xffffffff,8)
        b.send(22,'2I',u(invite),1)
        for c in (a,b):
            await c.receive(126,lambda d:{text(row[4:]) for row in rows(d,44)}=={a.name,b.name})
        print('PASS two-client registration, search, sorting, details, return, withdrawal, invite and party membership')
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
    os.environ['FRONTIERS_PLAYER_SEARCH']='s2'
    with server(root):asyncio.run(run(root))
