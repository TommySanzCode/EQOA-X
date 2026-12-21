"""Upgrade a disposable legacy test save, verify login and restore a test snapshot."""
from economy13 import *
import private_host
source=HERE/'runs'/sys.argv[1]
assert source.parent==HERE/'runs' and source.name.startswith('local-eco13-')
assert not (source/'test.pid').exists() and json.loads((source/'entry.json').read_text())['legacy']
base=host_run.directory(source)
with sqlite3.connect((base/'save/world.db').as_uri()+'?immutable=1&mode=ro',uri=True) as db:
    assert sorted(n[0] for n in db.execute('SELECT charname FROM characters'))==sorted(names)
pack=HERE.parent/'dist/playtests/Build-13b'
new=HERE/'runs'/sys.argv[2] if len(sys.argv)>2 else private_host.prepare(pack,pack/'Frontiers-Server-Source.zip')
async def play(root,after):
    p=Player(root,names[0])
    try:
        await p.login(True)
        if after:await p.open_bank()
        else:
            await p.interact('Banker Fredrick')
            await p.receive(117,lambda r:u(r)==123,7)
        assert p.amount()==(4900,100),p.amount()
        if after:
            await p.market(1,query=b'tundra')
            await p.bank_money(25)
            assert p.amount()==(4875,125)
        print('PASS',root.name,'new' if after else 'rollback',p.amount(),flush=True)
        await p.camp()
    finally:await p.close()
for upgrade in (True,False):
    target=fresh(new if upgrade else source)
    shutil.copytree(base/'save',host_run.directory(target)/'save')
    shutil.copyfile(source/(names[0]+'.test-only'),target/(names[0]+'.test-only'))
    with server(target):asyncio.run(play(target,upgrade))
