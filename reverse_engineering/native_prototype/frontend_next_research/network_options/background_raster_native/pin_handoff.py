"""Pin completed source/model/object results without touching other components."""
from pathlib import Path
import hashlib, json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    reports = {}
    for name in ('context_verification.json', 'host/verification.json', 'target/verification.json'):
        report = json.loads((HERE / name).read_text())
        assert report['status'] in ('passed', 'compiled')
        assert report.get('mismatches', 0) == 0
        for path, digest in report['source_pins'].items():
            assert sha(ROOT / path) == digest, path
        reports[name] = sha(HERE / name)
    target = json.loads((HERE / 'target/verification.json').read_text())
    assert sha(HERE / 'target/raster.obj') == target['object_sha256']
    assert not target['linked'] and not target['target_executed'] and not target['xbe_created']
    host = json.loads((HERE / 'host/verification.json').read_text())
    assert sha(HERE / 'host/source_background_model.rgba') == host['preview_sha256']
    source = json.loads((HERE / 'context_verification.json').read_text())
    for folder, items in source['exports'].items():
        for name, digest in items.items():
            assert sha(HERE / folder / name) == digest
    owned = ('raster.hpp', 'raster.cpp', 'bridge.cpp', 'recover_context.py', 'test_raster.py', 'compile_target.py', 'compile_target.sh', 'pin_handoff.py', 'CONTRACT.md', 'target/raster.obj', 'target/raster.readobj.txt', 'host/background.dll', 'host/source_background_model.rgba', 'host/source_background_model.png')
    handoff = dict(status='ready_for_separate_component_integration', production=['raster.hpp', 'raster.cpp'], reports=reports, files={name: dict(bytes=(HERE / name).stat().st_size, sha256=sha(HERE / name)) for name in owned}, original_elf_sha256=source['original_elf_sha256'], target_executed=False, whole_frontend_integrated=False, ps2_framebuffer_equivalence=False, limits='Original context/packet proof and independent GS-model tests are separate. Borrowed synchronous pixels only; no original IO, full widget tree, scanout or network service is implemented.')
    (HERE / 'handoff.json').write_text(json.dumps(handoff, indent=2) + '\n')
    print(json.dumps(dict(status=handoff['status'], handoff_sha256=sha(HERE / 'handoff.json'), reports=reports), indent=2))

if __name__ == '__main__':
    main()
