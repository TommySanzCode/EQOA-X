"""14j W05 isolated two-peer lab. Only test credentials in a disposable lab."""
from economy13 import fresh,host_run,HERE,server,Player,u,rows,text
import sys,asyncio,shutil,socket,struct,sqlite3,collections

def pack(c):
    inv=collections.Counter()
    for i in rows(c.msg[107][-1],240):
        inv[text(i[32:88])]+=max(1,u(i,8))
    return inv

def trade(c,op,key=0,qty=0,rev=None):
    if rev is None:rev=u(c.msg[138][-1]) if c.msg[138] else 0
    c.send(32,'4I',op,key,qty,rev)
def team(c,op,d=0,e=0):c.send(41,'4I',8,op,d,e)
def log(*args):print(*args,flush=True)
def roster(c):return {text(row[28:]):(u(row),u(row,20)) for row in rows(c.msg[169][-1],64)} if c.msg[169] else {}
def state(c):return struct.unpack_from('<6I',c.msg[168][-1]) if c.msg[168] else (0,)*6

async def play(root):
    a,b=Player(root,'Anorve'),Player(root,'Elvaron')
    peers=[a,b]
    try:
        for c in peers:
            await c.login(True)
            await c.receive(107)
            await c.receive(168,lambda d:u(d)&1)
        for c,p in [(a,b),(b,a)]:
            await c.wait(lambda:p.name in c.actors,'peer')
            c.target=c.actors[p.name]['id'];c.send(6,'2I',c.target,0)
        await asyncio.sleep(.4)
        a.send(16,'2I',1,a.target)
        invite=await b.receive(121,lambda d:text(d[4:])==a.name and u(d)!=0xffffffff)
        b.send(22,'2I',u(invite),1)
        for c in peers:await c.receive(126,lambda d:{text(i[4:]) for i in rows(d,44)}=={a.name,b.name})
        b.say('/g At the hill')
        await a.receive(106,lambda d:b'At the hill' in d)
        log('PASS group invitation and party chat')
        b.send(15,'2I',a.id,0)
        notice=await b.receive(170,lambda d:u(d)==0,6)
        assert u(notice,4)==b.id,(u(notice,4),b.id)
        log('PASS leader assist translated to viewer ID',b.id)
        b.target=b.actors[a.name]['id']
        b.send(6,'2I',b.target,0)
        before=[pack(c) for c in peers]
        trade(a,0,a.target)
        await b.receive(138,lambda d:u(d,4)==2,6)
        trade(b,2)
        for c in peers:await c.receive(138,lambda d:u(d,4)==3,6)
        item='tundra rations'
        for c,n in [(a,3),(b,1)]:
            key=next(u(i) for i in rows(c.msg[107][-1],240) if text(i[32:88])==item)
            trade(c,3,key,n)
        for c in peers:
            await c.receive(138,lambda d:u(d,24)==u(d,28)==1 and not (u(d,12)&4),7)
        prev=len(a.msg[138]);trade(a,6,rev=1)
        stale=await a.after(138,prev)
        assert not u(stale,12)&1
        trade(a,6)
        await b.receive(138,lambda d:u(d,12)&2)
        trade(b,6)
        for c in peers:await c.receive(138,lambda d:u(d,4)==0 and u(d,32)==3,6)
        for i,c in enumerate(peers):
            before[i][item]+=(-2 if not i else 2)
            await c.wait(lambda:pack(c)==before[i],'accurate inventory after trade',6)
        log('PASS concurrent offers, stale acceptance, exact bag totals',*(p[item] for p in before))
        team(a,6)
        for c in peers:
            await c.wait(lambda:state(c)[1] and len(roster(c))==2,'raid window',7)
        log('raid',state(a),roster(a),state(b),roster(b))
        aid,bid=roster(a)[a.name][0],roster(a)[b.name][0]
        team(a,1,1)
        for c in peers:await c.wait(lambda:state(c)[4]==1,'need before greed',6)
        team(a,9,bid);team(a,10,bid)
        for c in peers:
            await c.wait(lambda:state(c)[2]==state(c)[3]==roster(c)[b.name][0],'combined roles',6)
        team(a,12,bid,2)
        for c in peers:await c.wait(lambda:roster(c)[b.name][1]==2,'subgroup move',6)
        team(a,13,aid,bid)
        for c in peers:
            await c.wait(lambda:roster(c)[a.name][1]==2 and roster(c)[b.name][1]==1,'subgroup swap',6)
        team(a,8,bid)
        for c in peers:
            await c.wait(lambda:state(c)[1]==roster(c)[b.name][0] and bool(state(c)[5]&2)==(c is b),'raid transfer',6)
        log('PASS raid flag, rule, helper + main assist, move, swap and leadership')
        await b.camp();await b.close()
        await a.wait(lambda:not state(a)[1] or state(a)[1]==a.id,'old leader after camp',6)
        await a.camp();await a.close()
        log('PASS camping leader and surviving peer')
    except BaseException:
        for c in peers:log('last',c.name,state(c),roster(c),[text(d) for d in c.msg[106][-6:]],pack(c) if c.msg[107] else {})
        raise
    finally:
        await asyncio.gather(*(c.close() for c in peers))
    return before

async def reconnect(root,before):
    peers=[Player(root,n) for n in ('Anorve','Elvaron')]
    try:
        for c,expected in zip(peers,before):
            await c.login(True);await c.receive(107)
            assert pack(c)==expected
            assert not c.msg[138] or u(c.msg[138][-1],4)==0
        await asyncio.gather(*(c.camp() for c in peers))
        log('PASS two accounts after restart, every stack preserved and trade closed')
    finally:await asyncio.gather(*(c.close() for c in peers))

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
    # Reserve stack room on both players in this disposable fixture.
    with sqlite3.connect(folder/'save/world.db') as db:
        assert db.execute('update charinventory set stackleft=10 where serverid in (1,2) and patternid=8391 and location=0').rowcount==2
    db.close()
    with server(root): before=asyncio.run(play(root))
    with server(root): asyncio.run(reconnect(root,before))

