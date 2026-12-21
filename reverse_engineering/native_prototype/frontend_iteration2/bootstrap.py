"""Copy the reviewed FRT1 code into a new working milestone, without overwrites."""
import hashlib,json,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'frontend_runtime'
def main():
    sources=[*sorted((OLD/'native').glob('*.*')),OLD/'assets/assets.hpp',OLD/'assets/assets.cpp',OLD/'runtime_test.cpp',OLD/'test_runtime.py']
    records=[]
    for p in sources:
        rel=p.relative_to(OLD);dest=HERE/rel
        if dest.exists():raise SystemExit(f'Refusing overwrite {dest}')
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
        records.append({'path':rel.as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    (HERE/'baseline.json').write_text(json.dumps({'source':'../frontend_runtime','checkpoint_sha256':hashlib.sha256((OLD/'runtime_checkpoint.json').read_bytes()).hexdigest(),'copied':records},indent=2)+'\n')
    print(f'Copied {len(records)} source files; FRT1 unchanged')
if __name__=='__main__':main()
