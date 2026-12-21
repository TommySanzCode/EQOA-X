"""Refresh only this turn's verified, undelivered FRT3 package after comment fixes."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
OUTPUT=HERE.parents[2]/'output'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
report=json.loads((HERE/'hardware_package.json').read_text())
assert report['build_id']=='FRT3-20260911-A'
game=(OUTPUT/'EQOA_Frontiers_FRT3/EQOA_FRT3').resolve()
assert game==Path(report['game_directory']).resolve() and game.is_relative_to(OUTPUT.resolve())
archives=[]
for field,name in (('archive','EQOA_Frontiers_FRT3.zip'),('source_archive','EQOA_Frontiers_FRT3_Source.zip')):
    p=(OUTPUT/name).resolve();assert p==Path(report[field]['path']).resolve()
    assert p.is_relative_to(OUTPUT.resolve()) and sha(p)==report[field]['sha256']
    archives.append(p)
targets=[]
for item in report['files']:
    p=(game/item['path']).resolve();assert p.is_relative_to(game) and sha(p)==item['sha256']
    if item['path'] in ('default.xbe','README.txt','BUILD_INFO.json'):targets.append(p)
sums=game/'SHA256SUMS.txt'
expected=''.join(f"{r['sha256']}  {r['path']}\n" for r in report['files']).encode()
assert sums.read_bytes()==expected
for p in [*archives,*targets,sums]:p.unlink()
print('Removed only verified undelivered FRT3 archives/generated mutable package files; original movie and all older releases preserved.')
