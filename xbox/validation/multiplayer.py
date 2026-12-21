"""Exercise the actual community host with two disposable Xbox-protocol clients.
Never contacts a public endpoint or the standard playtest host.
"""
import argparse,asyncio,collections,hashlib,json,math,secrets,ssl,struct,time
from pathlib import Path
from host_run import directory

def u(data,i=0):
    return struct.unpack_from('<I',data,i)[0]
def text(data):
    return data.split(b'\0',1)[0].decode('ascii','replace')
def rows(data,n):
    if len(data)%n:raise ValueError(f'{len(data)} is not divisible by {n}')
    return [data[i:i+n] for i in range(0,len(data),n)]
def delta(prev,data):
    now=[];used=set();i=0
    while i<len(data):
        key=data[i];i+=1
        if key==255:
            row=data[i:i+172];i+=172
        else:
            slot=key&127
            if slot in used or slot>=len(prev):raise ValueError('invalid delta slot')
            used.add(slot)
            row=bytearray(prev[slot])
            if key<128:
                mask=int.from_bytes(data[i:i+6],'little');i+=6
                if mask>>42:raise ValueError('invalid delta mask')
                for bit in range(42):
                    if mask&(1<<bit):
                        row[4+4*bit:8+4*bit]=data[i:i+4];i+=4
        if len(row)!=172:raise ValueError('short entity')
        now.append(bytes(row))
    if i!=len(data) or len(now)>48:raise ValueError('invalid frame bounds')
    return now

def certificate(root):
    data=(directory(root)/'save/server-identity.bin').read_bytes()
    return data[4+u(data):]

class Client:
    def __init__(self,root,name,version=0x5842000c):
        self.root,self.name,self.version=root,name,version
        self.frames=[];self.actors={};self.msg=collections.defaultdict(list)
        self.tasks=[];self.target=0xffffffff;self.fault=None;self.active=False
        self.pos=None;self.vx=0.;self.writer=None;self.report={'name':name}
    def send(self,k,fmt='',*args):
        b=struct.pack('<'+fmt,*args)
        if len(b)>508:raise ValueError('oversize request')
        self.writer.write(struct.pack('<HH',len(b)+4,k)+b)
    async def wait(self,fn,description,limit=18):
        end=time.monotonic()+limit
        while True:
            if (result:=fn()):return result
            if self.fault:raise self.fault
            if time.monotonic()>end:
                raise TimeoutError(f'{self.name} waiting for {description}, counts {self.counts()}, status {[text(s) for s in self.msg[101][-3:]]}')
            await asyncio.sleep(.03)
    def counts(self):
        return {k:len(v) for k,v in self.msg.items() if v}
    async def receive(self,k,pred=lambda b:True,limit=18):
        return (await self.wait(lambda:next(((b,) for b in self.msg[k] if pred(b)),None),f'kind {k}',limit))[0]
    async def pump(self):
        try:
            while True:
                size,k=struct.unpack('<HH',await self.reader.readexactly(4))
                if size<4 or size>62004:raise ValueError(f'invalid size {size}')
                b=await self.reader.readexactly(size-4)
                self.msg[k].append(b if k not in (105,182) else b'')
                if k==115:raise RuntimeError('Host disconnected: '+text(b))
                if k in (179,180):raise RuntimeError(f'Game error {k} {b[:8].hex()}')
                if k==104:
                    if len(b)!=144:raise ValueError('bad character state')
                    self.id=u(b);self.world=u(b,116)
                    self.pos=list(struct.unpack_from('<4f',b,124));self.active=True
                    self.report.update(id=self.id,world=self.world,spawn=self.pos.copy(),level=u(b,8))
                if k==111:
                    self.world=u(b,4);self.pos=list(struct.unpack_from('<4f',b,8));self.frames=[]
                    self.send(17,'II',u(b),0)
                if k in (105,182):
                    self.frames=rows(b,172) if k==105 else delta(self.frames,b)
                    self.actors={text(row[56:96]):dict(id=u(row),pos=struct.unpack_from('<3f',row,24),
                                    role=row[148],invitable=row[154]) for row in self.frames if row[148]==2}
                if k==136:return
        except Exception as e:self.fault=e
    async def tick(self):
        step=0
        try:
            while True:
                if step%40==0:self.send(31,'I',step+123)
                if self.active:
                    x,y,z,head=self.pos
                    self.send(5,'5I19f',self.world,3,0,0,self.target,x,y,z,head,
                        self.vx,0,0,0,0,0,y,0,0,0,0,0,0,head,0)
                await self.writer.drain()
                await asyncio.sleep(.10);step+=1
        except Exception as e:self.fault=e
    async def login(self,resume):
        der=certificate(self.root)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_verify_locations(cadata=ssl.DER_cert_to_PEM_cert(der))
        ctx.maximum_version=ctx.minimum_version=ssl.TLSVersion.TLSv1_2
        ctx.set_ciphers("ECDHE-ECDSA-AES128-GCM-SHA256")
        self.reader,self.writer=await asyncio.open_connection('127.0.0.1',30744,ssl=ctx,server_hostname='frontiers.local')
        tls=self.writer.get_extra_info('ssl_object')
        if tls.getpeercert(True)!=der:raise RuntimeError('unexpected identity')
        self.report.update(tls=tls.version(),certificate=hashlib.sha256(der).hexdigest())
        self.tasks.append(asyncio.create_task(self.pump()))
        hello=await self.receive(134)
        if text(hello[16:64])!='Local Test' or u(hello)!=self.version:raise ValueError('not a matching local test server')
        # Private temporary lab credentials. Excluded from results and source packages.
        filename=self.root/(self.name+'.test-only')
        if not resume and not filename.exists():filename.write_text(secrets.token_hex(11))
        self.send(30,'I32s32s',self.version,('lab'+self.name.lower()).encode(),filename.read_bytes())
        self.tasks.append(asyncio.create_task(self.tick()))
        shards=rows(await self.receive(102),48)
        self.report['zone_list']=list(map(text,shards))
        self.send(1,'2I',0,0)
        def mine(b):return next((c for c in rows(b,116) if text(c[20:52])==self.name),None)
        initial=await self.receive(103)
        char=mine(initial)
        if not char:
            if resume:raise RuntimeError('Lost character on restart')
            self.send(3,'15I24s',6,0,0,0,2,2,2,4,3,3,3,3,3,3,2,self.name.encode())
            char=mine(await self.receive(103,mine))
        self.report.update(created=not bool(mine(initial)),character_id=u(char))
        self.send(2,'2I',u(char),0)
        world=await self.receive(104,limit=35)
        if text(world[20:52])!=self.name:raise ValueError('wrong character')
        print(self.name,'world',self.world,'player',self.id,'spawn',self.pos,flush=True)
    async def camp(self):
        self.active=False;self.send(14,'2I',0,0)
        await self.receive(136)
        self.report['camp']=True
    def say(self,s):
        data=s.encode('ascii');self.send(10,f'{len(data)}s',data)
    async def close(self):
        for task in self.tasks:task.cancel()
        await asyncio.gather(*self.tasks,return_exceptions=True)
        if self.writer:
            self.writer.close()
            try:await asyncio.wait_for(self.writer.wait_closed(),1)
            except Exception:pass
        self.report.update(messages=self.counts(),end=self.pos)

async def main(root,resume,version,extra=None):
    path=root/('restart.json' if resume else 'report.json')
    a,b=(Client(root,n,version) for n in ('Narivan','Selovar'))
    players=[a,b];began=time.monotonic()
    result=dict(origin=json.loads((root/'origin.json').read_text())['source'],test='software clients on loopback',
        players=[c.report for c in players],passes=[],success=False,resume=resume)
    logfile=max(root.glob('host-*.log'),key=lambda p:p.stat().st_mtime)
    result['host_log']=logfile.name
    result['candidate']='gameserver-updated.exe' in logfile.read_bytes()[:40].decode(errors='ignore')
    def passed(step):
        print('PASS',step,flush=True)
        result['passes'].append(step)
    try:
        await asyncio.gather(*(c.login(resume) for c in players))
        passed('two simultaneous world entries')
        if resume:
            old=json.loads((root/'report.json').read_text())['players']
            for live,prev in zip(players,old):
                for field in ['name','character_id','level','world','certificate']:
                    if live.report[field]!=prev[field]:raise ValueError(f'{field} changed during restart')
                error=math.dist(live.pos[:3],prev['end'][:3])
                live.report['restore_error']=error
                if error>.12:raise ValueError(f'{live.name} position error {error}')
            passed('both characters, levels, world, saved positions and TLS identity after restart')
        for c,other in [(a,b),(b,a)]:
            actor=await c.wait(lambda:c.actors.get(other.name),'peer actor')
            c.report['peer']=actor
            if actor['id']==c.id or math.dist(actor['pos'],other.pos[:3])>.12:raise ValueError('peer state mismatch')
        passed('mutual visibility with matching names and positions, distinct local actor handles')
        start=b.actors[a.name]['pos']
        direction=-1 if a.pos[0]>b.pos[0]+.8 else 1
        a.vx=direction
        for i in range(15):
            a.pos[0]+=.1*direction
            await asyncio.sleep(.105)
        a.vx=0.
        await b.wait(lambda:a.name in b.actors and abs(b.actors[a.name]['pos'][0]-a.pos[0])<.055,'peer movement')
        result['movement_seen']=b.actors[a.name]['pos'][0]-start[0]
        if abs(abs(result['movement_seen'])-1.5)>.08:raise ValueError('incorrect peer displacement')
        passed('other player saw 1.5 units of movement within tolerance')
        a.say('Greetings from the hill')
        result['local_chat']=text(await b.receive(106,lambda raw:b'Greetings from the hill' in raw))
        passed('local chat from first to second')
        b.say('/t Narivan I can see you')
        result['private_chat']=text(await a.receive(106,lambda raw:b'I can see you' in raw))
        passed('private chat from second to first')
        def team(pkt):return {text(row[4:]) for row in rows(pkt,44)}=={a.name,b.name}
        if not any(team(pkt) for pkt in a.msg[126]):
            a.target=a.actors[b.name]['id'];a.send(6,'2I',a.target,0)
            await asyncio.sleep(.45);a.send(16,'2I',1,a.target)
            invitation=await b.receive(121,lambda pkt:text(pkt[4:])==a.name and u(pkt)!=0xffffffff)
            b.send(22,'2I',u(invitation),1)
            passed('received and accepted a party invitation')
        for c in players:await c.receive(126,team)
        passed('both players received the same two-person party roster')
        b.say('/g Follow the path')
        result['party_chat']=text(await a.receive(106,lambda raw:b'Follow the path' in raw))
        if 'group' not in result['party_chat'].lower():raise ValueError('party text delivered to wrong channel')
        passed('party chat from second to first')
        for c in players:
            await c.receive(183)
            await c.receive(135,lambda pkt:u(pkt)>=2,limit=8)
        passed('keepalives and population updates')
        if extra:await extra(a,b,passed)
        await asyncio.gather(*(c.camp() for c in players if c.active))
        passed('both camps acknowledged')
        result['success']=True
    except BaseException as e:
        result['error']=str(e)
        for c in players:
            c.report['failure_context']=dict(actors=c.actors,chat=[text(v) for v in c.msg[106][-5:]],
                notices=[v[:4].hex() for v in c.msg[141][-4:]],group=[v.hex() for v in c.msg[126][-2:]])
        for c in players:
            if c.active and not c.fault:
                try:await asyncio.wait_for(c.camp(),3)
                except Exception:pass
        raise
    finally:
        await asyncio.gather(*(c.close() for c in players))
        result['elapsed']=round(time.monotonic()-began,3)
        path.write_text(json.dumps(result,indent=2))
        (root/f'attempt-{time.time_ns()}.json').write_bytes(path.read_bytes())

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--resume',action='store_true')
    p.add_argument('--version',type=lambda n:int(n,0),default=0x5842000c)
    args=p.parse_args()
    asyncio.run(main(args.root.resolve(),args.resume,args.version))
