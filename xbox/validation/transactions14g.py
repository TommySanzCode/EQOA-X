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
        await a.receive(152)
        initial=a.msg[152][-1]
        assert u(initial)==1 and u(initial,4)>0,(u(initial),u(initial,4))
        for amount in (2,1):
            n=len(a.msg[152])
            a.send(36,'8I',7,amount,0,0,0,0,0,0)
            r=await a.after(152,n,lambda x:u(x,len(x)-8)==7)
            print('Training',amount,'spent',u(r,len(r)-4),'left',u(r),flush=True)
            assert u(r)==amount-1 and u(r,len(r)-4)==2-amount
        a.send(37,'3I',6,0,0)
        book=await a.receive(156)
        assert (len(book)-24)%76==0
        print('Recipes',u(book,12),flush=True)
        await a.open_bank()
        stamp=u(a.msg[186][-1])
        start=a.amount()
        assert start==(5000,0) and stamp
        def transfer(direction,n,rev=stamp,amount=None):
            a.send(26,'5I',direction,n,rev,*(amount or a.amount()))
        transfer(0,1000,stamp+1)
        transfer(0,5001)
        await asyncio.sleep(.4)
        assert a.amount()==start
        pos=len(a.msg[124])
        transfer(0,1000)
        await a.after(124,pos,lambda x:u(x,4)==1000)
        await a.wait(lambda:a.amount()==(4000,1000),'debit')
        assert a.amount()==(4000,1000),a.amount()
        n=len(a.msg[124])
        transfer(0,1000,amount=start)
        await asyncio.sleep(.4)
        assert a.amount()==(4000,1000)
        transfer(1,400)
        await a.after(124,n,lambda x:u(x,4)==600)
        await a.wait(lambda:a.amount()==(4400,600),'credit')
        a.send(23,'2I',0,0)
        transfer(1,100)
        await asyncio.sleep(.4)
        assert a.amount()==(4400,600)
        print('PASS deposit, withdrawal and closed-window rejection',flush=True)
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
        x,y,z=db.execute("select x_coord,y_coord,z_coord from npcs where npc_name='Banker Fredrick' and world=0").fetchone()
        db.execute("update characters set x=?,y=?,z=?,world=0,unusedTP=1 where charname='Anorve'",(x+1.6,y+.2,z))
    print('Private bank lab',root.name,flush=True)
    with server(root):asyncio.run(play(root))
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
        result=db.execute("select unusedTP,tunar,bankTunar from characters where charname='Anorve'").fetchone()
        assert result==(0,4400,600),result
        print('PASS persisted training and balances',result)
