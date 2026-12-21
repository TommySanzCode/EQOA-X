"""Make a private, disposable boot disc for a direct test of the packaged client."""
import argparse,hashlib,json,os,re,shutil,subprocess,tempfile
from pathlib import Path
from multiplayer import certificate
HERE=Path(__file__).resolve().parent
X=HERE.parent
XISO=X.parent/'reverse_engineering/native_prototype/xemu_media/tool/extract-xiso.exe'

def create(root,src,tag,frontend=False,fast=False,component=None,recorder=None,media=None,music=False,patch=None):
    if patch:
        if frontend or component or recorder or fast or patch.name!='client.xbe':
            raise ValueError('Use a client.xbe update only with the direct client test')
        with patch.open('rb') as f:
            if f.read(4)!=b'XBEH':raise ValueError('Invalid patch')
    if (media or music) and not recorder:raise ValueError('Recorder overrides for private tests only')
    if recorder and (not fast or frontend or component or recorder!=root/tag/'default.xbe'):
        raise ValueError('Use scene_disc.py for private field recordings')
    dst=root/(tag+'.iso')
    if dst.exists() or dst.resolve().parent!=root:raise ValueError('Need a new test image under the run folder')
    if component:
        if frontend or fast or not re.fullmatch('[a-z][a-z0-9-]+',component):
            raise ValueError('Use a full movie or title component image')
        fixture=HERE/'runs/boot-focus'/component
        meta=json.loads((fixture/'build.json').read_text())
        if meta['start'] not in ('movie','title') or not meta['handoff']:raise ValueError('Unrecognized test fixture')
        frontend=True
    identity=hashlib.sha256(certificate(root)).hexdigest()
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        d=Path(tmp)/'EQOA'
        exclude=['SERVERS.TXT']
        if not frontend:exclude+=['default.xbe']
        if fast:exclude+=['movies'] if music else ['movies','MUSIC0','MUSIC1']
        if fast and tag.startswith('loader'):exclude+=['data','bgm']
        if component:
            for leaf,expected in meta['files'].items():
                origin=(fixture if leaf=='default.xbe' else src)/leaf
                if not origin.resolve().is_relative_to((fixture if leaf=='default.xbe' else src).resolve()):
                    raise ValueError('Unexpected component path')
                with origin.open('rb') as stream:
                    if hashlib.file_digest(stream,'sha256').hexdigest()!=expected:
                        raise ValueError('Inputs differ from the tested Xbox pair '+leaf)
                (d/leaf).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(origin,d/leaf)
        else:
            def copy(a,b):
                path=Path(a)
                if patch and path==src/'client.xbe':path=patch
                if media and path.parent==src/'data' and (media/path.name).is_file():
                    path=media/path.name
                return shutil.copyfile(path,b)
            shutil.copytree(src,d,ignore=shutil.ignore_patterns(*exclude),copy_function=copy)
        if not frontend:(d/'client.xbe').rename(d/'default.xbe')
        if recorder:shutil.copyfile(recorder,d/'default.xbe')
        (d/'SERVERS.TXT').write_text('10.0.2.2:30744|'+identity+'|Local Test\n',encoding='ascii')
        with (root/(tag+'-pack.log')).open('wb') as log:
            subprocess.run([XISO,'-m','-c',d,dst],stdout=log,stderr=subprocess.STDOUT,check=True)
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        entry='default.xbe' if frontend and not component else 'client.xbe'
        image=recorder or patch or src/entry
        if digest(d/('client.xbe' if component else 'default.xbe'))!=digest(image):raise RuntimeError('XBE changed')
        with dst.open('rb') as f:disc_hash=hashlib.file_digest(f,'sha256').hexdigest()
        report=dict(source=str(src),entry=entry,xbe=digest(image),disc=disc_hash,invite='10.0.2.2:30744',
            change='test server list' if frontend else 'client.xbe direct boot under default.xbe, test server list')
        report['omitted']=exclude
        if patch:report['patch']=str(patch)
        if component:
            report.update(component=component,boot=digest(d/'default.xbe'),
                          change='standalone '+meta['start']+' entry, test server list, unchanged client.xbe')
        local=X/'build/client.json'
        if recorder:
            report.update(entry='recording fixture',change='direct test build with an isolated field recording and local test server')
            m=(recorder.parent/'client.map').read_text()
            report['stage']=int(re.search(r'\s_frontiers_stage\s+([0-9a-f]+)\s',m)[1],16)
        elif local.exists() and json.loads(local.read_text())['client_sha256']==report['xbe']:
            m=(X/'build/client.map').read_text()
            match=re.search(r'\s_frontiers_stage\s+([0-9a-f]+)\s',m)
            if match:report['stage']=int(match[1],16)
            shutil.copyfile(X/'build/client.map',root/(tag+'.map'))
            shutil.copyfile(X/'build/client.exe',root/(tag+'.exe'))
        (root/(tag+'-pack.json')).write_text(json.dumps(report,indent=2))
        print(report)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('tag')
    p.add_argument('--frontend',action='store_true')
    p.add_argument('--fast',action='store_true')
    p.add_argument('--component',help='Title or movie fixture made by boot_disc.py with --handoff')
    p.add_argument('--patch',type=Path,help='One replacement client.xbe over the original folder')
    p.add_argument('--source',type=Path,default=X/'dist/playtests/Build-01/EQOA')
    a=p.parse_args()
    create(a.root.resolve(),a.source.resolve(),a.tag,a.frontend,a.fast,a.component,patch=a.patch)
