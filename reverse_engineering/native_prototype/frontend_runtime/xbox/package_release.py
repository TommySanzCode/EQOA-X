"""Package the verified new diagnostic only; no deployment or execution."""
from pathlib import Path
import hashlib,json,shutil,zipfile
HERE=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    build=json.loads((HERE/'build_report.json').read_text(encoding='utf-8'))
    inspection=json.loads((HERE/'image_inspection.json').read_text(encoding='utf-8'))
    assert build['status']=='linked' and inspection['status']=='passed'
    xbe=HERE/'bin/default.xbe';assert sha(xbe)==build['xbe']['sha256']==inspection['xbe']['sha256']
    for name,digest in build['inputs']['inputs'].items():assert sha(HERE.parent/name)==digest,name
    folder=HERE/'release/EQOA_Frontend_FRT1';folder.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(xbe,folder/'default.xbe');shutil.copyfile(HERE/'README.md',folder/'README.md')
    shutil.copyfile(HERE.parent/'README.md',folder/'FIDELITY.md')
    archive=folder.parent/'EQOA_Frontend_FRT1.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as zipped:
        for path in sorted(folder.iterdir()):
            item=zipfile.ZipInfo('EQOA_Frontend_FRT1/'+path.name,date_time=(2026,9,11,0,0,0))
            item.compress_type=zipfile.ZIP_DEFLATED;zipped.writestr(item,path.read_bytes())
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        assert zipped.read('EQOA_Frontend_FRT1/default.xbe')==xbe.read_bytes()
        assert zipped.read('EQOA_Frontend_FRT1/README.md')==(HERE/'README.md').read_bytes()
        assert zipped.read('EQOA_Frontend_FRT1/FIDELITY.md')==(HERE.parent/'README.md').read_bytes()
    report={'build_id':'FRT1-20260911-A','scope':'Original frontend visual/input diagnostic; explicit title-ready entry, incomplete services.',
            'xbe':build['xbe'],'archive':{'path':str(archive.relative_to(HERE)),'bytes':archive.stat().st_size,'sha256':sha(archive)},
            'embedded_assets':True,'target_executed':False,'deployed':False,
            'readme_sha256':sha(HERE/'README.md'),'fidelity_readme_sha256':sha(HERE.parent/'README.md')}
    (HERE/'release_manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
