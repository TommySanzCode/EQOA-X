"""Create once or verify the FRT1 runtime checkpoint without altering prior work."""
import argparse,datetime,hashlib,json,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CHECKPOINT=HERE/'runtime_checkpoint.json'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--create',action='store_true');a=ap.parse_args()
    if a.create:
        if CHECKPOINT.exists():raise SystemExit('Refusing to overwrite checkpoint')
        preserved={}
        for name,script in [('frontend','front_end_fidelity/record_checkpoint.py'),('menu','main_menu/verify_release.py')]:
            r=subprocess.run([sys.executable,'-B',str(HERE.parent/script)],cwd=ROOT,capture_output=True,text=True,check=True)
            preserved[name]=json.loads(r.stdout)
        (HERE/'previous_preservation.json').write_text(json.dumps(preserved,indent=2)+'\n')
        (HERE/'accepted_requirements.md').write_bytes((ROOT/'PORT_FIDELITY_REQUIREMENTS.md').read_bytes())
        paths=sorted((p for p in HERE.rglob('*') if p.is_file() and p!=CHECKPOINT and '__pycache__' not in p.parts),key=lambda p:p.relative_to(HERE).as_posix())
        files=[{'path':p.relative_to(HERE).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in paths]
        d={'schema':'EQOA_FRONTEND_RUNTIME_CHECKPOINT1','recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
           'scope':'Original-title/Options Xbox frontend diagnostic. Not full 1:1 renderer or game.',
           'files':files,'bytes':sum(f['bytes'] for f in files),'ps2_runtime_observed':False,'xbox_runtime_observed':False}
        CHECKPOINT.write_text(json.dumps(d,indent=2)+'\n')
    d=json.loads(CHECKPOINT.read_text());errors=[]
    for f in d['files']:
        p=HERE/f['path']
        if not p.is_file() or p.stat().st_size!=f['bytes'] or sha(p)!=f['sha256']:errors.append(f['path'])
    if errors:raise SystemExit('FAIL '+', '.join(errors))
    print(json.dumps({'status':'PASS','files_verified':len(d['files']),'bytes_verified':d['bytes'],'checkpoint_sha256':sha(CHECKPOINT),'ps2_runtime_observed':False,'xbox_runtime_observed':False},indent=2))
if __name__=='__main__':main()
