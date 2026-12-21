"""Actual new-character path on a fresh, isolated world with extra races enabled."""
from economy13 import fresh,host_run,HERE,server,Player,u,rows,text
import sys,asyncio,sqlite3,socket,struct
class Creator(Player):
    def send(self,k,fmt='',*args):
        if k!=3:return super().send(k,fmt,*args)
        async def choose():
            try:
                # The world can send a second roster after the initial list.
                # Match field.cpp receive() and request both offers on each list.
                seen=0
                for tick in range(400):
                    if len(self.msg[103])!=seen:
                        seen=len(self.msg[103])
                        self.send(51,'II',0x58421403,0)
                        self.send(55,'II',0x58421408,0)
                    if self.msg[197] and self.msg[208] and self.msg[209]:
                        stamp=u(self.msg[197][-1],4)
                        choices=self.msg[208][-1]
                        if u(choices)==u(self.msg[209][-1])==stamp==seen and len(self.msg[209][-1])>4:break
                    await asyncio.sleep(.02)
                else:raise AssertionError(self.counts())
                print('Roster revisions',seen,flush=True)
                races=rows(choices[8:],316)
                print('Creation',[(u(r),text(r[52:84])) for r in races],flush=True)
                options=await self.receive(209,lambda b:u(b)==stamp and len(b)>4)
                opts=rows(options[4:],72)
                print('Options',len(opts),flush=True)
                assert 1<=len(opts)<=768
                r=next(row for row in races if u(row)==11)
                race,base,city,mask,_,_=struct.unpack_from('<6I',r)
                job=next(j for j in range(15) if mask&(1<<j) or u(choices,4))
                indices=[0xffffffff]*8
                for i in range(8):
                    steps=[o for o in opts if u(o)==race and u(o,4)==0 and u(o,8)==i]
                    if not steps:continue
                    assert [u(o,12) for o in steps]==list(range(len(steps)))
                    indices[i]=min(1,len(steps)-1)
                    print(i,text(steps[indices[i]][32:]),flush=True)
                selected=next(o for o in opts if u(o)==race and u(o,4)==0 and u(o,16)==1 and u(o,12)==indices[u(o,8)])
                for i in range(8):
                    if not u(selected,28)&(1<<i):indices[i]=0xffffffff
                assert indices[:2]==[1,1]
                self.send(56,'15I24s9I',race,0,city,job,0,0,0,0,3,3,3,3,3,3,2,self.name.encode(),stamp,*indices)
            except Exception as exc:
                self.fault=exc
                print('Creation failed',repr(exc),flush=True)
        self.tasks.append(asyncio.create_task(choose()))
async def play(root):
    a=Creator(root,'Lorneth')
    try:
        await a.login(False)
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
    config=folder/'config.yaml'
    content=config.read_text()
    assert content.count('world:\n')==1 and 'open_races:' not in content
    config.write_text(content.replace('world:\n','world:\n  open_races: true\n'))
    with server(root):asyncio.run(play(root))
    with sqlite3.connect(folder/'save/world.db') as db:
        row=db.execute("select race from characters where charname='Lorneth'").fetchone()
        assert row==(11,),row
        assert db.execute("select kind,value from charlook where part='tone' and source='creation'").fetchone()==(2,33577623)
        print('PASS extra character created and persisted',row)
