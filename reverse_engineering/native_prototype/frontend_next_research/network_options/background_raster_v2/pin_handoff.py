from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];OLD=HERE.parent/'background_raster_native'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    assert not(HERE/'handoff.json').exists()
    reports={}
    for name in('host/verification.json','alpha_verification.json','target/verification.json'):
        report=json.loads((HERE/name).read_text());assert report['status']in('passed','compiled')and report.get('mismatches',0)==0
        for path,digest in report['source_pins'].items():assert sha(ROOT/path)==digest,path
        reports[name]=sha(HERE/name)
    prior=json.loads((HERE/'derivation.json').read_text())
    for row in prior['files']:assert sha(row['source'])==row['sha256']
    target=json.loads((HERE/'target/verification.json').read_text());assert sha(HERE/'target/raster.obj')==target['object_sha256']
    files={p.relative_to(HERE).as_posix():dict(bytes=p.stat().st_size,sha256=sha(p))for p in HERE.rglob('*')if p.is_file()and '__pycache__'not in p.parts}
    handoff=dict(status='ready_for_separate_component_integration',production=['raster.hpp','raster.cpp'],files=files,reports=reports,
        context_report=str(OLD/'context_verification.json'),context_report_sha256=sha(OLD/'context_verification.json'),
        prior_handoff=str(OLD/'handoff.json'),prior_handoff_sha256=sha(OLD/'handoff.json'),
        target_executed=False,whole_frontend_integrated=False,ps2_framebuffer_equivalence=False,
        correction='TEST0x0d is GREATER0/KEEP; zero-alpha fragments preserve all destination channels and do not count as writes.')
    (HERE/'handoff.json').write_text(json.dumps(handoff,indent=2)+'\n');print(sha(HERE/'handoff.json'))
if __name__=='__main__':main()
