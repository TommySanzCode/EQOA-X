"""Package the completed Xbox menu build and record a reproducible file manifest."""
import hashlib,json,shutil,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    xbe=HERE/'xbox/bin/default.xbe'
    if not xbe.is_file() or xbe.read_bytes()[:4]!=b'XBEH':raise SystemExit('Completed Xbox XBE required')
    validation=json.loads((HERE/'host_validation.json').read_text())
    for rel,expected in validation['source_sha256'].items():
        if sha(HERE/rel)!=expected:raise SystemExit('Host validation is stale: '+rel)
    release=HERE/'release';folder=release/'EQOA_Menu1';folder.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(xbe,folder/'default.xbe');shutil.copyfile(HERE/'README.md',folder/'README.md')
    zp=release/'EQOA_Menu1.zip'
    with zipfile.ZipFile(zp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(folder.iterdir()):
            info=zipfile.ZipInfo('EQOA_Menu1/'+p.name,date_time=(2026,9,11,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,p.read_bytes())
    report={'build_id':'MENU1-20260911-A','xbe':{'path':'xbox/bin/default.xbe','bytes':xbe.stat().st_size,'sha256':sha(xbe)},'zip':{'path':str(zp.relative_to(HERE)),'bytes':zp.stat().st_size,'sha256':sha(zp)},'runtime_assets_embedded':True,'host_validation_passed':True,'xbox_hardware_run_observed':False,'scope':'Offline authored menu with recovered original artwork/font and new Xbox button icons; no online/world gameplay.'}
    (HERE/'release_manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    entries=[]
    for p in sorted(HERE.rglob('*')):
        if not p.is_file() or p.name=='checkpoint.json' or '__pycache__' in p.parts:continue
        entries.append({'path':p.relative_to(HERE).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)})
    checkpoint={'build_id':'MENU1-20260911-A','files':entries,'file_count':len(entries),'total_bytes':sum(f['bytes'] for f in entries),'xbox_hardware_run_observed':False}
    (HERE/'checkpoint.json').write_text(json.dumps(checkpoint,indent=2)+'\n')
    print(json.dumps(report,indent=2));print('Checkpoint: %d files; SHA256 %s'%(len(entries),sha(HERE/'checkpoint.json')))
if __name__=='__main__':main()
