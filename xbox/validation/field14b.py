"""Exercise Build 14b against a new private 13b Go world, without using player data."""
import asyncio,struct,sys
from economy13 import host_run,server,Player,rows,HERE,text,u

async def check(root,again):
    a=Player(root,'Anorve')
    b=Player(root,'Elvaron')
    try:
        for _ in range(190):
            path=max(root.glob('host-*.log'),key=lambda p:p.stat().st_mtime)
            if b'Loot: rolled' in path.read_bytes()[-8192:]:break
            await asyncio.sleep(.2)
        await a.login(again)
        await b.login(again)
        a.send(43,'II',0x58421402,0)
        assert u(await a.receive(187))==0x58421402
        await a.wait(lambda:b.name in a.actors,'other player')
        await b.wait(lambda:a.name in b.actors,'other player')
        b.target=b.actors[a.name]['id']
        a.target=a.actors[b.name]['id']
        print('Visible IDs',b.target,a.target,flush=True)
        b.send(6,'II',b.target,0)
        assert len(await b.receive(118,limit=12))==100 and not b.msg[187]
        for seq,key in enumerate([a.target,a.id,0xffffffff,a.target],1):
            a.send(6,'II',key,seq)
        r=await a.receive(188,lambda v:u(v,4)==4,30)
        assert len(r)==184 and u(r)==a.target and u(r,12)<6 and u(r,16)==6 and u(r,20)==0,struct.unpack_from('<6I',r)
        print('PASS old and new target paths, rapid retarget, race, class, color',struct.unpack_from('<6I',r),flush=True)
        def menu_request(seq,n):
            a.send(44,'3I',0,seq,n)
        menu_request(1,0)
        data=await a.receive(190,lambda v:u(v)==1,5)
        assert len(data)==792
        choices=rows(data[8:],196)
        print('Quick root',[(u(v),text(v[4:68])) for v in choices],flush=True)
        if not again:
            assert u(choices[0])==1
            a.send(44,'4I64s128s',1,2,1,0,b'Greetings',b'Hello %4')
            await a.receive(190,lambda v:u(v)==2)
        menu_request(3,1)
        edited=await a.receive(190,lambda v:u(v)==3,5)
        assert text(edited[12:76])=='Greetings' and text(edited[76:204])=='Hello %4'
        print('PASS quick chat', 'after restart' if again else 'edit',flush=True)
        if not again:
            a.send(44,'4I',2,4,0,0)
            wave=await b.receive(112,lambda r:u(r)==b.target,6)
            print('PASS peer received action',u(wave,4),flush=True)
        await asyncio.gather(a.camp(),b.camp())
    finally:
        await asyncio.gather(a.close(),b.close())
if __name__=='__main__':
    # Build directly from the exported source. Do not substitute a release executable.
    import private_host,hashlib,socket,tempfile
    from pathlib import Path
    path=Path(tempfile.mkdtemp(dir=HERE/'runs',prefix='source14b-'))/'Frontiers-Server-Source.zip'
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
    for again in [False,True]:
        if expected!=hashlib.sha256((host/'session.exe').read_bytes()).hexdigest():
            raise RuntimeError('The test executable was replaced')
        for port,proto in [(30744,socket.SOCK_STREAM),(29735,socket.SOCK_STREAM),(30070,socket.SOCK_DGRAM)]:
            with socket.socket(socket.AF_INET,proto) as sock:sock.bind(('127.0.0.1',port))
        with server(lab):asyncio.run(check(lab,again))
