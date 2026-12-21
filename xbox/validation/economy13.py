"""Loopback only. Use fresh characters and the private server ports. No deployed profiles."""
from pathlib import Path
import asyncio,sys,subprocess,time,struct,json,sqlite3,shutil,tempfile,socket,contextlib
from multiplayer import Client,u,text,rows
import host_run
HERE=Path(__file__).resolve().parent
def fresh(source):
    host=host_run.directory(source)
    root=Path(tempfile.mkdtemp(prefix='local-eco13-',dir=HERE/'runs'))
    dest=root/'Frontiers-Host'
    dest.mkdir()
    for f in ('initial.db','gameserver.exe','session.exe','config.yaml','host.ini'):shutil.copyfile(host/f,dest/f)
    shutil.copytree(host/'worlds',dest/'worlds')
    (root/'origin.json').write_text(json.dumps(dict(source=source.name,host=str(dest))))
    print('Lab',root.name,flush=True)
    return root
@contextlib.contextmanager
def server(root):
    host_run.directory(root)
    with socket.socket() as check:check.bind(('127.0.0.1',30744))
    old=set(root.glob("host-*.log"))
    p=subprocess.Popen([sys.executable,'-B',str(HERE/'host_run.py'),str(root)])
    try:
        for _ in range(160):
            if p.poll()!=None:raise RuntimeError('Host failed')
            if any(b'listening on 127.0.0.1:30744' in f.read_bytes() for f in set(root.glob('host-*.log'))-old):break
            time.sleep(.15)
        time.sleep(.6)
        yield
    finally:
        if p.poll()==None:
            (root/'stop').touch()
            if p.wait(timeout=70):raise RuntimeError('See host log')
class Player(Client):
    serial=0
    def amount(self):return struct.unpack('<II',self.msg[124][-1])
    async def after(self,k,prev,check=lambda x:True,wait=8):
        return (await self.wait(lambda:next(((x,) for x in self.msg[k][prev:] if check(x)),None),f'new {k}',wait))[0]
    async def interact(self,npc):
        def actor():return next((r for r in self.frames if text(r[56:96])==npc),None)
        row=await self.wait(actor,npc,7)
        self.target=u(row);self.send(6,'2I',self.target,0)
        await asyncio.sleep(.21)
        self.send(7,'2I',self.target,0)
    async def open_bank(self):
        await self.market(0,0x58421301)
        await self.interact('Banker Fredrick')
        await self.receive(117,lambda r:u(r)==123,7)
        await self.receive(186,limit=4)
    async def market(self,op,key=0,stamp=0,amount=0,buy=0,count=0,query=b'',expect=1):
        self.serial+=1
        self.send(42,'8I64s',self.serial,op,key,stamp,amount,buy,count,self.amount()[1] if op else 0,query)
        def answer():
            for k in (184,185):
                for x in self.msg[k]:
                    if u(x)==self.serial:return k,x
        k,x=await self.wait(answer,'auction response',14)
        if op==0:assert k==184 and u(x,8)==0x58421301
        elif op==1:assert k==185,(k,x)
        else:assert k==184 and u(x,4)==expect,(op,k,x)
        return x
    async def locate(self):
        data=await self.market(1,query=b'tundra')
        lot=next(z for z in rows(data[12:],268) if text(z[44:76])=='Sorivan')
        assert u(lot,4)==4 and u(lot,12)==480 and not u(lot,28)&3
        return u(lot),u(data,4)
    async def bank_money(self,n):
        i=len(self.msg[124]);before=self.amount()
        self.send(26,'2I',0,n)
        await self.after(124,i,lambda b:u(b,4)==before[1]+n)
        await self.wait(lambda:self.amount()[0]==before[0]-n,'debit')
    async def post(self):
        item=next(it for it in rows(self.msg[107][-1],240) if text(it[32:88])=='tundra rations')
        j=len(self.msg[123]);self.send(24,'2I',u(item),4)
        b=await self.after(123,j,lambda b:len(b)>0)
        rec=next(it for it in rows(b,240) if text(it[32:88])=='tundra rations')
        assert u(rec,8)==4
        tag=u(self.msg[186][-1])
        await self.market(2,u(rec),tag,200,480,3,struct.pack('<I',12),2)
        await self.market(2,u(rec),tag,200,480,4,struct.pack('<I',12))
        await self.wait(lambda:self.amount()[1]==998,'listing fee',5)
names=['Sorivan','Talaren','Velidan']
def setup(root,spot):
    folder=host_run.directory(root)
    assert root.name.startswith('local-eco13-') and not (root/'test.pid').exists()
    with sqlite3.connect(folder/'save/world.db') as db:
        assert sorted(a[0] for a in db.execute("select charname from characters"))==sorted(names)
        x,y,z=db.execute('select x_coord,y_coord,z_coord from npcs where npc_name=? and world=0',(spot,)).fetchone()
        db.execute('update characters set x=?,y=?,z=?,world=0',(x+1.6,y+.2,z))
async def go(root,step):
    clients=[Player(root,n) for n in names]
    a,b,c=clients
    try:
        await asyncio.gather(*(v.login(step!=0) for v in clients))
        if step:
            await asyncio.gather(*(v.open_bank() for v in clients))
            if step==1:
                await asyncio.gather(*(v.bank_money(1000) for v in clients))
                await a.post()
                print('PASS deposit, stale quantity rejection, four-item whole lot, two-tunar fee',flush=True)
                await b.market(3,*(await b.locate()),260,0,4)
                await b.wait(lambda:b.amount()[1]==740,'proxy held',6)
                await c.market(3,*(await c.locate()),330,0,4)
                await b.wait(lambda:b.amount()[1]==1000,'outbid refund',6)
                print('PASS outbid refund',flush=True)
                await c.market(4,*(await c.locate()),480,0,4)
            await a.wait(lambda:a.amount()[1]==1478,'sale proceeds',7)
            await c.wait(lambda:c.amount()[1]==520,'buyer balance',7)
            await c.wait(lambda:any(text(it[32:88])=='tundra rations' and u(it,8)==4 for it in rows(c.msg[123][-1],240)),'delivery',6)
            assert [v.amount() for v in clients]==[(4000,1478),(4000,1000),(4000,520)]
            print('PASS balances and delivery',step,[v.amount() for v in clients],flush=True)
    except Exception:
        for v in clients:
            print(v.name, [text(x)[:110] for x in v.msg[106][-3:]],'balance',v.amount() if v.msg[124] else None,
                  'auction',[list(struct.unpack('<4I',b)) for b in v.msg[184][-5:]],flush=True)
        raise
    finally:
        await asyncio.gather(*(v.camp() for v in clients if v.active and not v.fault),return_exceptions=True)
        await asyncio.gather(*(v.close() for v in clients))
if __name__=='__main__':
    lab=fresh(HERE/'runs'/sys.argv[1])
    for stage in range(3):
        if stage==1:setup(lab,'Banker Fredrick')
        with server(lab):asyncio.run(go(lab,stage))
    with sqlite3.connect(host_run.directory(lab)/'save/world.db') as db:
        rows_out=db.execute('select stack,fee,price,delivered,per_item from auction_lots where seller_name=?',('Sorivan',)).fetchall()
        assert rows_out==[(4,2,480,1,0)],rows_out
        (lab/'economy.json').write_text(json.dumps(dict(settled=rows_out,balances=[1478,1000,520],restart=True)))
