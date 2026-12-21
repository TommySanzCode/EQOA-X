"""Record the independently reviewed FRT5 NT adapter and existing test evidence.

This is an evidence recorder, not an Xbox kernel test. It never modifies FRT5.
"""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
RE = HERE.parents[1]
XBOX = HERE.parent / 'frontend_iteration5' / 'xbox'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


reports = {
    'nt_adapter': XBOX / 'tests/nt_file_host/verification.json',
    'storage_backend': XBOX / 'tests/storage_backend_checks.json',
    'run_log': XBOX / 'tests/run_log_host/verification.json',
}
results = {name: json.loads(path.read_text()) for name, path in reports.items()}
assert results['nt_adapter']['status'] == 'passed'
assert results['storage_backend']['mismatches'] == 0
assert results['run_log']['mismatches'] == 0
assert results['run_log']['path_checks']['status'] == 'passed'
assert results['run_log']['failure_checks']['status'] == 'passed'
assert results['nt_adapter']['inputs']['nt_file_api.cpp'] == sha(XBOX / 'nt_file_api.cpp')
assert results['storage_backend']['inputs']['storage.cpp'] == sha(XBOX / 'storage.cpp')
assert results['run_log']['inputs']['run_log.cpp'] == sha(XBOX / 'run_log.cpp')
assert results['run_log']['inputs']['nt_file_api.cpp'] == sha(XBOX / 'nt_file_api.cpp')

sources = [XBOX / name for name in (
    'nt_file_api.cpp', 'nt_file_api.hpp', 'storage.cpp', 'storage.hpp',
    'run_log.cpp', 'run_log.hpp', 'movie_xbox.cpp', 'main.cpp',
    'game_paths.cpp', 'game_paths.hpp',
    'tests/nt_file_api_test.cpp', 'tests/fake_nt/windows.h',
    'tests/fake_nt/xboxkrnl/xboxkrnl.h', 'tests/nt_file_test_shim.hpp',
    'tests/storage_backend_test.cpp', 'tests/run_log_failure_test.cpp',
    'objects/nt_file_api.readobj.txt', 'objects/storage.readobj.txt',
    'objects/run_log.readobj.txt', 'objects/movie_xbox.readobj.txt',
)]
sources += [RE / name for name in (
    'vendor/nxdk/lib/winapi/fileio.c', 'vendor/nxdk/lib/winapi/filemanip.c',
    'vendor/nxdk/lib/xboxkrnl/xboxkrnl.h',
)]
record = {
    'review_result': 'no concrete adapter regression found; no FRT5 source edits',
    'scope': 'absolute NT path calls plus run-log/storage/movie call sites and installed nxdk declarations',
    'kernel_execution': False,
    'hardware_execution': False,
    'controlled_backend_collision_mapping': 'test supplies STATUS_OBJECT_NAME_COLLISION -> ERROR_ALREADY_EXISTS (183)',
    'collision_source_comparison': 'adapter preserves installed nxdk CreateDirectoryA translation unchanged',
    'findings': [
        'Absolute Device paths use NULL RootDirectory, with case insensitive lookup.',
        'Current file access, sharing, dispositions and synchronous flags match installed nxdk.',
        'All main storage/log/movie pathname operations call the adapter; handle operations retain SDK calls.',
        'Free-space query closes its handle even on query failure and preserves the primary error.',
        'Launch-path resolver plus allowlisted storage names bound caller paths; no mount or fallback writes are added.',
        'Controlled tests exercise actual XBOX adapter source but do not establish Xbox kernel error mappings.',
    ],
    'test_evidence': results,
    'inputs': {str(p.relative_to(RE)).replace('\\', '/'): sha(p) for p in sources},
    'report_files': {str(p.relative_to(RE)).replace('\\', '/'): sha(p) for p in reports.values()},
}
(HERE / 'NT_ADAPTER_REVIEW.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'review_result': record['review_result'], 'test_counts': {
    'nt_adapter': results['nt_adapter']['checks'],
    'null_root_calls': results['nt_adapter']['root_null_calls'],
    'storage_backend': results['storage_backend']['checks'],
    'run_log_windows_files': results['run_log']['checks'],
    'paths': results['run_log']['path_checks']['checks'],
    'log_failure_paths': results['run_log']['failure_checks']['checks'],
}, 'kernel_execution': False}, indent=2))
