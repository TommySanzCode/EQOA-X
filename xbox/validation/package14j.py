"""Assemble only from 14j stage, release listener and immutable 13b ZIPs."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import sys,hashlib,shutil
from verify_release import check,digest,xbox_image
q=Path(__file__).resolve().parent
x=q.parent
sys.path.insert(0,str(x))
import export
base=x/'dist/playtests/Build-13b'
out=base.parent/'Build-14j'
pc=q/'runs/cargo-offline/release/session.exe'
manifest={n:h for h,n in (line.split('  ') for line in (base/'PACKAGE-SHA256.txt').read_text().splitlines())}
def archive(name,files,template=False):
    target=out/name
    if not target.exists():
        with ZipFile(target,'x',ZIP_DEFLATED,compresslevel=2) as dst:
            if template:
                check(digest(base/name)==manifest[name],name+' base')
                with ZipFile(base/name) as z:
                    for n in z.namelist():
                        if n in files:continue
                        with z.open(n) as a,dst.open(n,'w') as b:shutil.copyfileobj(a,b,1024*1024)
            for name,path in files.items():dst.write(path,name)
    with ZipFile(target) as z:
        names=set(files)
        if template:
            with ZipFile(base/target.name) as old:
                names.update(old.namelist())
                for n in names-files.keys():
                    check(old.getinfo(n).CRC==z.getinfo(n).CRC,n)
        check(sorted(names)==sorted(z.namelist()),'Unexpected archive contents')
        for n,file in files.items():
            with z.open(n) as f:check(hashlib.file_digest(f,'sha256').hexdigest()==digest(file),n)
    print(target.name,target.stat().st_size,flush=True)
def main():
    notes=out/'START-HERE.txt'
    if not notes.exists():shutil.copyfile(q/'START-14j.txt',notes)
    check(digest(notes)==digest(q/'START-14j.txt'),'Instructions changed')
    source=out/'Frontiers-Server-Source.zip'
    if not source.exists():
        with ZipFile(source,'x',ZIP_DEFLATED) as z:export.source(z)
    with ZipFile(source) as z:
        check(z.testzip() is None and not any('/save/' in n or n.endswith(('.db','.log','.key','.pem')) for n in z.namelist()),'Private content')
        for f in ('host/src/bin/session.rs','host/src/team.rs','host/src/field_settings.rs','host/src/market.rs','host/src/commerce.rs','host/src/combat.rs','host/src/arena.rs','host/src/reports.rs','host/src/community.rs','host/src/intro.rs','host/src/contacts.rs','host/src/services.rs','host/build.rs','host/src/fishing.rs','server/build_world.py','server/shared/directory.go','host/src/gateway.rs','host/src/quick.rs','host/src/selection.rs','host/net14/build.rs','PROTOCOL.md'):
            check(z.read('Frontiers-Server-Source/'+f)==(x/f).read_bytes(),f)
    exe=q/'runs/field14i/gameserver.exe'
    check(exe.is_file() and digest(exe)=='9aaf31ec742b8e6e54949a976018156193b8d8b1b6dbe3be0845221536f57bcb','World build')
    updates={'Frontiers-Host/gameserver.exe':exe,'Frontiers-Host/session.exe':pc}
    archive('Frontiers-Host-14j-update.zip',{**updates,notes.name:notes})
    archive('Frontiers-Host-Windows.zip',{**updates,'Frontiers-Host/'+source.name:source,
            **{'Frontiers-Host/'+n:x/n for n in ('PROTOCOL.md','SOURCES.md','HOSTING.md')}},True)
    with ZipFile(out/'Frontiers-Host-Windows.zip') as z:
        check(z.testzip() is None and not any('/save/' in n or n.endswith(('.log','.key','.pem')) for n in z.namelist()),'Clean seed')
    checksum=out/'SHA256SUMS.txt'
    sha={n:h for h,n in (r.split('  ') for r in checksum.read_text().splitlines())}
    for n,h in sha.items():check(digest(out/n)==h,n)
    game={n:out/n for n in sha if n.startswith('EQOA/')}
    check(len(game)==20,'Missing ground cover or executables')
    archive('EQOA-Frontiers-14j-patch.zip',{**game,notes.name:notes,checksum.name:checksum})
    old=base.parent/'Build-14i'
    last={n:h for h,n in (r.split('  ') for r in (old/'SHA256SUMS.txt').read_text().splitlines())}
    check(sum(n in last and last[n]==sha[n] for n in game)==19 and
          last['EQOA/client.xbe']!=sha['EQOA/client.xbe'],'Unexpected Xbox delta')
    archive('EQOA-14i-to-14j.zip',{'EQOA/client.xbe':game['EQOA/client.xbe'],notes.name:notes})
    archive('Frontiers-Xbox.zip',{**game,'READ-ME.md':notes,'SOURCES.md':x/'SOURCES.md'},True)
    with ZipFile(out/'Frontiers-Xbox.zip') as z:
        files={}
        for n in z.namelist():
            if n.startswith('EQOA/'):
                with z.open(n) as f:files[n[5:].lower()]=hashlib.file_digest(f,'sha256').hexdigest()
        check(len(files)==196 and files==xbox_image(out/'EQOA-Frontiers-14j.iso'),'Xbox ISO and ZIP differ')
    files=sorted([*out.glob('*.zip'),*out.glob('*.iso'),notes,checksum])
    content=''.join(f'{digest(p)}  {p.name}\n' for p in files)
    final=out/'PACKAGE-SHA256.txt'
    if not final.exists():final.write_text(content)
    check(final.read_text()==content,'Package contents changed')
    print('Verified all 196 game files, upgrades, Windows seed and sources')
if __name__=='__main__':main()
