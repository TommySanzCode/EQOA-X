"""Read-only inspection of target objects and existing SDK runtime definitions."""
from pathlib import Path
import hashlib, json, os, subprocess
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SDK = ROOT / 'vendor/nxdk'
TOOLS = Path('C:/msys64/mingw64/bin')
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    build = json.loads((HERE / 'build_report.json').read_text(encoding='utf-8'))
    assert build['status'] == 'compiled_objects' and not build['linked']
    env = dict(os.environ)
    env['PATH'] = str(TOOLS) + os.pathsep + env.get('PATH', '')
    required = {'_sinf', '_memcpy', '__fltused'}
    providers = {name: [] for name in sorted(required)}
    for relative, digest in build['sdk_archives'].items():
        path = SDK / relative
        assert sha(path) == digest
        result = subprocess.run([str(TOOLS / 'llvm-nm.exe'), '--defined-only', '--format=posix', str(path)],
                                env=env, text=True, capture_output=True, check=True, timeout=30,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        for line in result.stdout.splitlines():
            words = line.split()
            if len(words) >= 2 and words[0] in required and words[1] in ('T', 'D', 'B', 'R', 'W'):
                providers[words[0]].append(relative)
    assert all(providers.values()), providers
    driver = (HERE / 'objects/compiler_driver.txt').read_text(encoding='utf-8')
    for value in ('i386-pc-windows-msvc19.33.0', 'pentium3', '-ffp-contract=off', '+sse'):
        assert value in driver, value
    objects = {}
    for name, record in build['objects'].items():
        obj = HERE / 'objects' / (name + '.obj')
        assert sha(obj) == record['sha256']
        objects[name] = {key: record[key] for key in ('bytes', 'sha256', 'machine', 'executable_section_bytes')}
    disassembly = (HERE / 'objects/ui_adpcm.objdump.txt').read_text(encoding='utf-8')
    assert 'fstpl' in disassembly and 'fmull' in disassembly and 'faddl' in disassembly
    adapters = [name for name in build['unresolved_after_object_union'] if 'frontend_adapter_' in name]
    assert len(adapters) == 7
    assert set(build['unresolved_after_object_union']) == required | set(adapters)
    report = {'status': 'passed_bounded_object_inspection', 'objects': objects,
              'runtime_archive_definition_candidates': providers,
              'unimplemented_adapter_symbols': adapters,
              'effective_clang_triple': 'i386-pc-windows-msvc19.33.0', 'effective_cpu': 'pentium3',
              'ui_double_uses_x87': True, 'ui_double_volatile_stores_visible': True,
              'limit': 'Object compilation only. x87 runtime control mode and double-rounding behavior, '
                       'SDK sine parity, input/draw/audio adapters, PS2 SPU parity and hardware execution '
                       'are not established. Archive definitions are candidates, not an executed link.',
              'linked': False, 'target_executed': False}
    (HERE / 'inspection.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
if __name__ == '__main__': main()
