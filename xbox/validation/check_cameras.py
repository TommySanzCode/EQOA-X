"""Use the same camera poses against a new, independently verified data conversion."""
from pathlib import Path
import argparse,hashlib,json,os,struct,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent

def recheck(source,folder,out):
    if folder.name!='data':raise ValueError('Pass the generated data directory')
    template=json.loads(source.read_text())
    views=template['views']
    env=dict(os.environ,PATH='C:/msys64/mingw64/bin;'+os.environ['PATH'])
    with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
        incoming,record=(Path(tmp)/leaf for leaf in ['eyes.bin','draws.bin'])
        with incoming.open('wb') as f:
            for v in views:f.write(struct.pack('<I3f',v['world'],*v['eye']))
        subprocess.run([HERE/'runs/walk.exe','--survey',incoming,record],cwd=folder.parent,env=env,check=True)
        rows=struct.iter_unpack('<10i',record.read_bytes())
        changes=[]
        for v,(z,r,*counts) in zip(views,rows,strict=True):
            if v['zone']!=z or v['room']!=r or min(counts)<=0:raise ValueError((v,z,r,counts))
            if v['draws']!=counts[0::2] or v['indices']!=counts[1::2]:
                changes.append([v['world'],z])
            v.update(draws=counts[0::2],indices=counts[1::2])
    for key in template['index_hash']:
        with (folder/f'w{key}.idx').open('rb') as f:
            template['index_hash'][key]=hashlib.file_digest(f,'sha256').hexdigest()
    with out.open('x') as f:json.dump(template,f,indent=2)
    print(len(views),'located, changed submission counts in',len(changes),'zones',changes[:12])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('data',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--cached',action='store_true',help='Reuse a current desktop walk build')
    a=p.parse_args()
    if not a.cached:subprocess.run([sys.executable,'-B',HERE/'walk_test.py'],check=True,stdout=subprocess.DEVNULL)
    recheck(a.source,a.data.resolve(strict=True),a.out)
