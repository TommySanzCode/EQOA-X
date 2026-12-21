"""Verify Xbox and listener updates. Use only verified clean 14j templates for the host."""
from pathlib import Path
import json, hashlib, zipfile, shutil
q=Path(__file__).resolve().parent
x=q.parent
out=x/'dist/playtests/Build-0.14.10'
base=out.parent/'Build-14o'
records=q/'runs/boot-focus/fix0.14.10/records'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def immutable(p,text):
    if not p.exists():
        with p.open('x',newline='\n') as f:f.write(text)
    assert p.read_text()==text,p
def archive(target,updates,baseline=None):
    # Never read from an installed host. Only the verified clean ZIP is a template.
    old={}
    if baseline:
        source=base.parent/'Build-14j'/target.name
        assert digest(source)==baseline
        with zipfile.ZipFile(source) as z:
            old={n:z.read(n) for n in z.namelist()}
            assert set(updates)<=old.keys()
            assert len(old)==len(z.namelist())
    old.update({n:p.read_bytes() for n,p in updates.items()})
    if not target.exists():
        with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for name,body in old.items():z.writestr(name,body)
    with zipfile.ZipFile(target) as z:
        assert sorted(z.namelist())==sorted(old)
        for n,data in old.items():
            assert '/save/' not in n and not n.endswith(('.key','.pem','.log'))
            assert z.read(n)==data,n
    print('Verified',target.name,len(old),'files',digest(target))

def package():
    meta=json.loads((records/'client.json').read_text())
    for name,h in meta['sources'].items():
        if name.startswith('xbox/src/'):
            assert digest(records/'reviewed'/Path(name).name)==h
    old={n:h for h,n in (r.split('  ') for r in (base/'SHA256SUMS.txt').read_text().splitlines()) if n.startswith('EQOA/')}
    files={f.relative_to(out).as_posix():digest(f) for f in (out/'EQOA').rglob('*') if f.is_file()}
    changed={n for n in files if files[n]!=old.get(n)}
    key='EQOA/client.xbe'
    assert len(old)==20 and old.keys()==files.keys() and changed=={key}
    assert digest(base/key)==old[key]=='b87638e3dcf4899a323b9e2f9f96a4117d55624fee1cfb658ab71f675b72389b'
    assert files[key]==meta['client_sha256'] and b'Graphics revision 0.14.10' in (out/key).read_bytes()
    notes=out/'START-HERE.txt'
    if not notes.exists():shutil.copyfile(q/'START-0.14.10.txt',notes)
    assert digest(notes)==digest(q/'START-0.14.10.txt')
    check=out/'SHA256SUMS.txt'
    immutable(check,''.join(f'{files[n]}  {n}\n' for n in sorted(files)))
    patch=out/'EQOA-14o-to-0.14.10.zip'
    if not patch.exists():
        with zipfile.ZipFile(patch,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            z.write(out/key,key)
            z.write(notes,notes.name)
    with zipfile.ZipFile(patch) as z:
        assert z.namelist()==[key,notes.name] and z.testzip() is None
        assert z.read(key)==(out/key).read_bytes() and z.read(notes.name)==notes.read_bytes()
    pc=q/'runs/cargo-offline/release/session.exe'
    assert pc.read_bytes()[:2]==b'MZ'
    assert digest(pc)!='9692803adee24dd349282375328b7fdf1e5923f2512e62eaac338679ae7a61b5'
    app='Frontiers-Host/session.exe'
    update=out/'Frontiers-Host-0.14.10-update.zip'
    source=out/'Frontiers-Server-Source.zip'
    seed=out/'Frontiers-Host-Windows.zip'
    archive(update,{app:pc,notes.name:notes})
    files=('host/src/bin/session.rs','host/src/commerce.rs','PROTOCOL.md','host/Cargo.toml','host/Cargo.lock')
    archive(source,{'Frontiers-Server-Source/'+f:x/f for f in files},
            '2919f691d7d6cffe8f50edf24dc1d21398afd0cea1e6010f3c1a73b2113b0748')
    with zipfile.ZipFile(source) as z:
        for name in z.namelist():
            if name.startswith('Frontiers-Server-Source/host/'):
                assert z.read(name)==(x/name.split('/',1)[1]).read_bytes(),name
    archive(seed,{app:pc,'Frontiers-Host/PROTOCOL.md':x/'PROTOCOL.md',
                  'Frontiers-Host/'+source.name:source},
            'de59ba04abcc24013192685d98ca7f37ab54df72a634e88fccab8860f377d254')
    immutable(out/'PACKAGE-SHA256.txt',''.join(f'{digest(p)}  {p.name}\n' for p in (patch,update,source,seed,check,notes)))
    print('Verified 19 unchanged Xbox entries, new client and instructions.',patch.stat().st_size,digest(patch))
    print('PC session.exe',digest(pc))
if __name__=='__main__':package()
