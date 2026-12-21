"""Read-only validation of the saved menu milestone, ZIP, and build source pins."""
import hashlib,json,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    checkpoint=json.loads((HERE/'checkpoint.json').read_text())
    errors=[]
    for e in checkpoint['files']:
        p=HERE/e['path']
        if not p.is_file() or p.stat().st_size!=e['bytes'] or sha(p)!=e['sha256']:errors.append(e['path'])
    manifest=json.loads((HERE/'release_manifest.json').read_text())
    target=HERE/manifest['xbe']['path']
    if sha(target)!=manifest['xbe']['sha256']:errors.append('release XBE hash')
    if target.read_bytes()[:4]!=b'XBEH':errors.append('XBE header')
    with zipfile.ZipFile(HERE/manifest['zip']['path']) as z:
        if z.read('EQOA_Menu1/default.xbe')!=target.read_bytes():errors.append('ZIP XBE content')
        if z.read('EQOA_Menu1/README.md')!=(HERE/'README.md').read_bytes():errors.append('ZIP instructions')
    host=json.loads((HERE/'host_validation.json').read_text())
    for rel,digest in host['source_sha256'].items():
        if sha(HERE/rel)!=digest:errors.append('host source '+rel)
    pins=json.loads((HERE/'xbox/pins.json').read_text())
    for rel,digest in pins['inputs'].items():
        if sha(HERE/rel)!=digest:errors.append('target source '+rel)
    if errors:raise SystemExit('FAIL: '+', '.join(errors))
    print(json.dumps({'status':'PASS','files_verified':len(checkpoint['files']),'bytes_verified':sum(e['bytes'] for e in checkpoint['files']),'zip_matches_xbe':True,'host_and_target_source_pins_match':True,'xbe_sha256':sha(target),'xbox_hardware_run_observed':False},indent=2))
if __name__=='__main__':main()
