"""Verify and package only the Xbox client delta. Retain the paired 14j host."""
from pathlib import Path
import json, hashlib, zipfile, shutil
q=Path(__file__).resolve().parent
x=q.parent
out=x/'dist/playtests/Build-14m'
base=out.parent/'Build-14l'
records=q/'runs/boot-focus/fix14m/records'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def immutable(p,text):
    if not p.exists():
        with p.open('x',newline='\n') as f:f.write(text)
    assert p.read_text()==text,p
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
    assert digest(base/key)==old[key]=='00e96b98e497dc7a57e0f6153809ffae67d6dc51845e3118dee81d7ff0e15ee9'
    assert files[key]==meta['client_sha256'] and b'Graphics revision 14m' in (out/key).read_bytes()
    notes=out/'START-HERE.txt'
    if not notes.exists():shutil.copyfile(q/'START-14m.txt',notes)
    assert digest(notes)==digest(q/'START-14m.txt')
    check=out/'SHA256SUMS.txt'
    immutable(check,''.join(f'{files[n]}  {n}\n' for n in sorted(files)))
    patch=out/'EQOA-14l-to-14m.zip'
    if not patch.exists():
        with zipfile.ZipFile(patch,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            z.write(out/key,key)
            z.write(notes,notes.name)
    with zipfile.ZipFile(patch) as z:
        assert z.namelist()==[key,notes.name] and z.testzip() is None
        assert z.read(key)==(out/key).read_bytes() and z.read(notes.name)==notes.read_bytes()
    immutable(out/'PACKAGE-SHA256.txt',''.join(f'{digest(p)}  {p.name}\n' for p in (patch,check,notes)))
    print('Verified 19 unchanged entries, one new client and instructions.',patch.stat().st_size,digest(patch))
if __name__=='__main__':package()
