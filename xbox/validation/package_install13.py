"""Build full and upgrade kits from the immutable media and clean host seed."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from tempfile import TemporaryDirectory
import shutil, hashlib
from verify_release import check, digest, xbox_image
from package_economy13b import main as patch
q=Path(__file__).resolve().parent
x=q.parent
base=x/'dist/playtests/Build-05'
out=base.parent/'Build-13b'
pc=q/'runs/economy13/pc'
manifest={n:h for h,n in (line.split('  ') for line in (base/'SHA256SUMS.txt').read_text().splitlines())}
programs=('gameserver.exe','session.exe')
def stream_hash(f):
    h=hashlib.sha256()
    while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()
def repackage(fn,files):
    check(digest(base/fn)==manifest[fn],fn+' changed')
    with ZipFile(base/fn) as src:
        names=src.namelist()
        check(set(files)<=set(names),'Missing base member')
        if not (out/fn).exists():
            with ZipFile(out/fn,'x',ZIP_DEFLATED,compresslevel=1) as dst:
                for name in names:
                    if name in files:dst.write(files[name],name)
                    else:
                        with src.open(name) as old,dst.open(name,'w') as new:
                            shutil.copyfileobj(old,new,1024*1024)
    with ZipFile(out/fn) as z,ZipFile(base/fn) as src:
        check(z.namelist()==names,fn)
        for n in names:
            if n in files:check(hashlib.sha256(z.read(n)).hexdigest()==digest(files[n]),n)
            else:check(z.getinfo(n).CRC==src.getinfo(n).CRC,n)
def main():
    patch()
    updates={n:pc/n for n in programs}
    updates['Frontiers-Server-Source.zip']=out/'Frontiers-Server-Source.zip'
    for doc in ('PROTOCOL.md','HOSTING.md','SOURCES.md'):updates[doc]=x/doc
    repackage('Frontiers-Host-Windows.zip',{'Frontiers-Host/'+n:f for n,f in updates.items()})
    with ZipFile(out/'Frontiers-Host-Windows.zip') as z:
        check(z.testzip() is None and not any('/save/' in n or n.endswith(('.log','.key','.pem')) for n in z.namelist()),'Host seed')
    update=out/'Frontiers-Host-13b-update.zip'
    if not update.exists():
        with ZipFile(update,'x',ZIP_DEFLATED) as z:
            for n in programs:z.write(pc/n,'Frontiers-Host/'+n)
            z.write(out/'START-HERE.txt','START-HERE.txt')
    with ZipFile(update) as z:
        check(set(z.namelist())=={'Frontiers-Host/'+n for n in programs}|{'START-HERE.txt'},'Unexpected host files')
        for n in programs:check(z.read('Frontiers-Host/'+n)==(pc/n).read_bytes(),n)
    print('Verified host, clean seed, paired update and embedded source',flush=True)
    repackage('Frontiers-Xbox.zip',{'READ-ME.md':x/'PLAYING.md','SOURCES.md':x/'SOURCES.md',
                                  **{'EQOA/'+n:out/'EQOA'/n for n in ('client.xbe','default.xbe')}})
    with ZipFile(out/'Frontiers-Xbox.zip') as z:
        game={n[5:].lower():stream_hash(z.open(n)) for n in z.namelist() if n.startswith('EQOA/')}
        check(len(game)==178 and game==xbox_image(out/'EQOA-Frontiers-13b.iso'),'ZIP differs from disc')
    with TemporaryDirectory(dir=q/'runs') as td:
        folder=Path(td)
        with ZipFile(out/'EQOA-Frontiers-13b-patch.zip') as z:
            for rev in ('07e','12b'):
                old=base.parent/('Build-'+rev)/'EQOA'
                for n in ('default.xbe','client.xbe'):shutil.copyfile(old/n,folder/n)
                (folder/'SERVERS.TXT').write_bytes(b'# local fixture')
                for n in ('default.xbe','client.xbe') if rev=='07e' else ('client.xbe',):
                    (folder/n).write_bytes(z.read('EQOA/'+n))
                for n in ('default.xbe','client.xbe'):
                    check(digest(folder/n)==game[n],rev+' upgrade')
                    shutil.copyfile(old/n,folder/n)
                    check(digest(folder/n)==digest(old/n),rev+' rollback')
                check((folder/'SERVERS.TXT').read_bytes()==b'# local fixture','Server list')
    files=sorted([*out.glob('*.zip'),*out.glob('*.iso'),out/'START-HERE.txt',out/'SHA256SUMS.txt'])
    (out/'PACKAGE-SHA256.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in files))
    print('Verified 178 Xbox files, 07e and 12b upgrade and rollback')
if __name__=='__main__':main()
