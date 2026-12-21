"""Exercise Build 14j against a new private 13b Go world, without using player data."""
import asyncio,struct,sys
from economy13 import host_run,server,Player,rows,HERE,text,u

class CustomPlayer(Player):
    def send(self,k,fmt='',*args):
        if k==2:
            super().send(51,'II',0x58421403,0)
            async def pick():
                revision=u(await self.receive(197),4)
                self.send(52,'6I',args[0],revision,1,2,3,5)
            self.tasks.append(asyncio.create_task(pick()))
        else:super().send(k,fmt,*args)
async def check(root,again):
    a=CustomPlayer(root,'Anorve')
    b=Player(root,'Elvaron')
    try:
        for _ in range(190):
            path=max(root.glob('host-*.log'),key=lambda p:p.stat().st_mtime)
            if b'Loot: rolled' in path.read_bytes()[-8192:]:break
            await asyncio.sleep(.2)
        await a.login(again)
        await b.login(again)
        for p in [a,b]:
            p.send(43,'II',0x58421402,0)
            await p.receive(187)
            p.send(45,'II',0x58421403,1)
            flags=await p.receive(191,lambda r:u(r,12)==1)
            print('Features',struct.unpack('<4I',flags),flush=True)
            assert u(flags,8)&27==27
            await p.receive(192)
            assert len(await p.receive(193))==196
        print('PASS customized and normal entry',flush=True)
        assert len(await a.receive(200))==8
        a.send(58,'II',0x5842140b,0)
        for option,expected in ((0x11,2),(14,3),(0,1),(1,2)):
            offset=len(a.msg[214])
            a.send(57,'II',0x5842140a,option)
            await a.after(214,offset,lambda data:u(data)==expected,8)
        assert not b.msg[214]
        print('PASS offered filter high, medium, off, high and legacy client isolation',flush=True)
        # The separate report dialect remains 14i for older hosts.
        # Keep the other client in the 14c dialect throughout.
        a.send(54,'4I96s',15,0x58421404,0x58421405,0x58421406,b'14i')
        caps=u(await a.receive(200,lambda r:u(r)&(1<<31)))
        assert not u(b.msg[200][-1])&(1<<23)
        async def page(kind,op,v=0,p=0,q=0,note=b'',timeout=8):
            pos=len(a.msg[198])
            a.send(54,'4I96s',op,v,p,q,note)
            reply=await a.after(198,pos,lambda data:u(data)==kind,timeout)
            assert (len(reply)-16)%96==0
            return [text(r[4:]) for r in rows(reply[16:],96)]
        pack=a.msg[107][-1]
        assert pack
        key=u(pack);version=u(a.msg[192][-1])
        details=await page(10,17,key,version)
        assert details[0]==text(pack[32:88]),details
        assert (await page(10,17,key,0))[0].startswith('Inventory changed')
        print('PASS gear comparisons and stale pack rejection',details[:3],flush=True)
        print('PASS empty chat links',await page(11,19),flush=True)
        if caps&32768:
            for index in range(3):
                menu=await page(15,24,index)
                assert len(menu)>=2 and u(a.msg[198][-1],8)==index
            print('PASS three separate mercenary slots',flush=True)
        if caps&8:
            for v in (0,3,5,7,8):
                await page(5,5,v)
            print('PASS duration filter requests',flush=True)
        if caps&131072:
            blob=b'XB14910199101010'
            reply=await page(17,31,note=b'xb_lab '+blob)
            assert reply==['Settings saved.'],reply
            assert 'xb_lab' in await page(17,29)
            assert (await page(17,30,note=b'xb_lab'))[-1]==blob.decode()
            print('PASS account options round trip',flush=True)
        if caps&262144:
            first=await page(18,32)
            pages=u(a.msg[198][-1],12)
            assert 0<len(first)<=64
            options=list(first)
            for k in range(1,pages):
                part=await page(18,32,k)
                assert 0<len(part)<=64
                options.extend(part)
            print("Appearance rows",len(options),"bodies",sum(x.startswith('@') for x in options),"chips",sum(x.startswith('#') for x in options))
            print('Race description pages',pages,flush=True)
        a.send(37,'3I',0,0,0)
        assert len(await a.receive(159))%68==0
        points=await a.receive(152)
        print('PASS craft materials, starter points',u(points),'cap',u(points,4),flush=True)
        a.send(38,'3I',2,0,0)
        print('Support status',struct.unpack('<Ii',await a.receive(163,lambda r:u(r)==2,24)),flush=True)
        if caps&16384:print('Board rows',len(await page(14,23,0xffffffff,timeout=10)),flush=True)
        print('Host services',hex(caps),flush=True)
        for mode in (1,2,3,4,5,6,7):
            if mode>1 and not caps&(1<<(mode-2)):continue
            a.send(54,'4I96s',mode,0,1|(60<<8),0,b'')
            r=await a.receive(198,lambda data:u(data)==mode,10)
            assert (len(r)-16)%96==0
            print('PASS service',mode,'entries',(len(r)-16)//96,flush=True)
        await a.wait(lambda:b.name in a.actors,'peer')
        await b.wait(lambda:a.name in b.actors,'peer')
        for p,other in [(a,b),(b,a)]:
            p.target=p.actors[other.name]['id']
            for index,actor in enumerate([p.target,p.id,0xffffffff,p.target],1):p.send(6,'II',actor,index)
            detail=await p.receive(188,lambda v:u(v,4)==4)
            assert len(detail)==184 and u(detail)==p.target
        print('PASS repeated selections, server belt and weapon sets',flush=True)
        bag=rows(a.msg[107][-1],240)
        print('Initial pack',[(u(r),text(r[32:88]),u(r,8)) for r in bag],flush=True)
        if len(bag)>=2:
            n=len(a.msg[192])
            stamp=u(a.msg[192][-1])
            a.send(46,'4I',1,u(bag[0]),u(bag[1]),stamp)
            changed=await a.after(192,n)
            assert u(changed)!=stamp and u(a.msg[107][-1])==u(bag[1])
            a.send(46,'4I',2,u(bag[0]),1,stamp)
            await a.receive(106,lambda b:'Inventory changed' in text(b))
            print('PASS Arrange and rejected stale destroy',flush=True)
        def duel(p,op,v,nonce=4):
            p.send(49,'4I',op,v,u(p.msg[195][-1]) if p.msg[195] else 0,nonce)
        duel(a,1,a.target,1)
        await asyncio.sleep(.25)
        assert not any(u(x,4)==43 for x in b.msg[195])
        duel(a,1,a.target)
        try:
            challenge=await b.receive(195,lambda x:u(x,4)==43,8)
            assert text(challenge[56:88])==a.name
            duel(b,2,u(challenge,24))
            for p in (a,b):
                record=await p.receive(195,lambda x:u(x,4)==44,8)
                assert not any(u(record,i) for i in (36,40,52))
            await a.receive(203,lambda r:u(r)==u(a.msg[195][-1]) and len(r)==24,5)
            assert not b.msg[203]
            print('PASS 14j terms on one peer only',flush=True)
            print('PASS stale challenge ignored, live invitation, both empty stakes',flush=True)
            duel(b,7,u(b.msg[195][-1],8))
            for p in (a,b):await p.wait(lambda:u(p.msg[195][-1],4)==0,'close wager',10)
        except Exception:
            for p in (a,b):print('Arena',p.name,[struct.unpack('<14I',r[:56]) for r in p.msg[195][-4:]],[text(r) for r in p.msg[106][-3:]])
            raise
        if caps&(1<<22):
            for setting in [1,0]:
                n=len(a.msg[200]);a.send(54,'4I96s',39,setting,0,0,b'')
                options=u(await a.after(200,n))
                assert (options>>27)&1==setting
            print("PASS spell limit opt in and restore")
        await asyncio.gather(a.camp(),b.camp())
        print('PASS 14j loopback',flush=True)
    finally:
        await asyncio.gather(a.close(),b.close())
if __name__=='__main__':
    # Build directly from the exported source. Do not substitute a release executable.
    import private_host,hashlib,socket,tempfile
    from pathlib import Path
    path=Path(tempfile.mkdtemp(dir=HERE/'runs',prefix='source14j-'))/'Frontiers-Server-Source.zip'
    assert not path.exists()
    sys.path.insert(0,str(HERE.parent))
    import export,zipfile
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED) as out:export.source(out)
    lab=private_host.prepare(HERE.parent/'dist/playtests/Build-13b',path,cargo_cache='lab-cargo-14b')
    host=host_run.directory(lab)
    config=(host/'config.yaml').read_text()
    source=(lab/'Frontiers-Server-Source/host/src/bin/session.rs').read_text()
    gateway=(lab/'Frontiers-Server-Source/host/src/gateway.rs').read_text()
    if not ('ACCOUNT_PORT:u16=29735;' in source and 'WORLD_PORT:u16=30070;' in source
            and 'auth_port: 29735' in config and 'game_port: 30070' in config
            and 'check_world_ports(&yaml,s.address)?' in gateway):
        raise RuntimeError('Unverified private host configuration')
    expected=hashlib.sha256((host/'session.exe').read_bytes()).hexdigest()
    print("Field lab",lab.name,flush=True)
    for again in [False]:
        if expected!=hashlib.sha256((host/'session.exe').read_bytes()).hexdigest():
            raise RuntimeError('The test executable was replaced')
        for port,proto in [(30744,socket.SOCK_STREAM),(29735,socket.SOCK_STREAM),(30070,socket.SOCK_DGRAM)]:
            with socket.socket(socket.AF_INET,proto) as sock:sock.bind(('127.0.0.1',port))
        with server(lab):asyncio.run(check(lab,again))
