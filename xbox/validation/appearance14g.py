"""Compare offered body steps against the Xbox actor directory in an isolated copy."""
import csv,zipfile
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
        await a.receive(200,lambda data:u(data)&(1<<18))
        with zipfile.ZipFile(HERE.parent/'dist/playtests/Build-14g/Frontiers-Xbox.zip') as z:
            index=z.read('EQOA/data/actors.idx')
        n=u(index,4)
        assert index[:4]==b'XA06' and len(index)==16+n*200
        models={u(index,16+200*i):u(index,36+200*i) for i in range(n)}
        assert list(models)==sorted(models) and len(models)==n
        p=0;pages=1;group='';checks=[]
        while p<pages:
            start=len(a.msg[198])
            a.send(54,'4I96s',32,p,0,0,b'')
            packet=await a.after(198,start,lambda b:u(b)==18 and u(b,8)==p,6)
            pages=u(packet,12);assert 0<pages<100
            for r in rows(packet[16:],96):
                title=text(r[4:]);key=u(r)
                if title.startswith('Race '):group=title
                if title.startswith('@'):
                    assert group and len(title)>7
                    checks.append([p+1,group,title[7:],title[1:6],f'{key:08X}',key in models,models.get(key,0)])
            p+=1
        out=HERE/'reference14g/bodies.csv'
        with out.open('w',newline='',encoding='utf-8') as file:
            w=csv.writer(file);w.writerow(['Page','Race option','Step','Scale in thousandths','Model','In Xbox index','Animation bytes']);w.writerows(checks)
        keys=set(row[4] for row in checks)
        missing=set(row[4] for row in checks if not row[5])
        print('Body rows',len(checks),'present',sum(row[5] for row in checks),'unique',len(keys),'unique missing',len(missing),'animated rows',sum(row[6]>0 for row in checks))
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
    print('Private appearance lab',root.name,flush=True)
    with server(root):asyncio.run(play(root))
