"""Exercise only the last private field14g pair in a NEW copy of that lab."""
from economy13 import fresh,host_run,HERE,server,Player,u,rows,text
import sys,asyncio,shutil,sqlite3,socket,struct
async def play(root):
    a=Player(root,'Anorve')
    try:
        await a.login(True)
        a.send(43,'II',0x58421402,0)
        await a.receive(187)
        a.send(45,'II',0x58421403,1)
        await a.receive(191)
        a.send(54,'4I96s',15,0x58421404,0x58421405,0x58421406,b'14g')
        await a.receive(200,lambda data:u(data)&(1<<29))
        offer=await a.receive(200,lambda data:u(data)&(1<<15))
        async def menu(op,key=0,rev=0,kind=15):
            n=len(a.msg[198])
            a.send(54,'4I96s',op,key,rev,0,b'')
            packet=await a.after(198,n,lambda b:u(b)==kind,6)
            return u(packet,4),u(packet,8),[(u(r),text(r[4:])) for r in rows(packet[16:],96)]
        rev,slot,overview=await menu(24)
        print('Overview',overview[:7],flush=True)
        assert slot==0 and 'Mira' in overview[0][1] and overview[2][1]=='Overview'
        rev,_,build=await menu(42,0,rev)
        assert build[2][1]=='Build'
        key=next(k for k,label in build if label.startswith('Helm '))
        rev,_,opts=await menu(25,key,rev,23)
        hide=next(k for k,label in opts if label=='Hidden')
        rev,_,build=await menu(26,hide,rev)
        assert any(label.startswith('Helm ') and 'Hidden' in label for _,label in build),build
        rev,_,stats=await menu(42,0,rev)
        print('Stats',stats[:6],flush=True)
        assert stats[2][1]=='Stats' and len(stats)>3 and all(k==0 for k,_ in stats)
        for tab in (1,2):
            _,slot,empty=await menu(24,tab)
            assert slot==tab and 'No mercenary' in empty[0][1]
        await a.camp()
    finally:await a.close()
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
    path=folder/'save/world.db'
    with sqlite3.connect(path) as db:
        assert sorted(x[0] for x in db.execute("select charname from characters"))==['Anorve','Elvaron']
        db.execute("insert into charmerc(serverid,slot,name,class,race,hired) select serverid,1,'Mira',9,0,'2026-01-01T00:00:00Z' from characters where charname='Anorve'")
    config=folder/'config.yaml'
    content=config.read_text()
    assert content.count('world:\n')==1 and 'mercs:' not in content
    config.write_text(content.replace('world:\n','world:\n  mercs: true\n'))
    print('Private mercenary lab',root.name,flush=True)
    with server(root):asyncio.run(play(root))
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
        assert db.execute("select hide_helm from charmerc where name='Mira'").fetchone()==(1,)
    print('PASS three slots, Overview, Build, Stats, field options and persistence')
