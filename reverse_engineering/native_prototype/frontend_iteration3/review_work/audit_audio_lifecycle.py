"""Independent read-only input pin checks and replay of the authored host model.

This is not an independent HAL ISR simulator and never opens an audio device.
Only this review directory is written. Vendor and prior checkpoints are read-only.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = BASE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    tests = BASE / 'xbox/tests'
    authored = json.loads((tests / 'audio_output_checks.json').read_text())
    backend = json.loads((tests / 'audio_lifecycle/backend_evidence.json').read_text())
    pinned = {}
    for relative, expected in authored['inputs'].items():
        path = BASE / 'xbox' / relative
        assert sha(path) == expected, path
        pinned[path.relative_to(ROOT).as_posix()] = expected
    for relative, expected in backend['sdk_inputs'].items():
        path = ROOT / 'vendor/nxdk' / relative
        assert sha(path) == expected, path
        pinned[path.relative_to(ROOT).as_posix()] = expected
    for relative, expected in backend['native_inputs'].items():
        assert sha(BASE / relative) == expected, relative
    exe = tests / 'bin/audio_output_test.exe'
    assert sha(exe) == authored['executable_sha256']
    env = dict(os.environ)
    env['PATH'] = 'C:/msys64/mingw64/bin' + os.pathsep + env.get('PATH', '')
    replay = []
    for expected in authored['scenarios']:
        run = subprocess.run([str(exe), expected['scenario']], env=env,
                             capture_output=True, text=True, check=True)
        actual = json.loads(run.stdout)
        assert actual == expected, (expected['scenario'], actual, expected)
        replay.append(actual)
    reviewed = ['xbox/audio_output.cpp', 'xbox/audio_output.hpp',
                'xbox/audio_completion.hpp', 'xbox/main.cpp', 'xbox/movie_xbox.cpp',
                'xbox/movie_player.cpp', 'xbox/xbox_pad.cpp',
                'xbox/tests/audio_output_test.cpp',
                'xbox/tests/audio_output_checks.json',
                'xbox/tests/audio_lifecycle/backend_evidence.json',
                'xbox/tests/audio_lifecycle/AUDIO_LIFECYCLE.md',
                'xbox/tests/audio_lifecycle/HAL.instructions.txt',
                'xbox/tests/audio_lifecycle/SDL_xbox.instructions.txt']
    result = {
        'status': 'passed',
        'scope': 'Independent source/lifetime review and replay of authored host model; not hardware execution or an independent ISR simulator.',
        'host_model_checks': sum(r['checks'] for r in replay),
        'scenarios': replay,
        'source_and_sdk_pins': pinned,
        'reviewed_files': {name: sha(BASE / name) for name in reviewed},
        'host_executable_sha256': sha(exe),
        'auditor_sha256': sha(Path(__file__)),
        'report_sha256': sha(HERE / 'AUDIO_LIFECYCLE_REVIEW.md'),
        'target_execution': False,
        'limitations': [
            'The HAL half-submit ISR race was reasoned from pinned source/disassembly, not simulated by the host model.',
            'No applicable MCPX output-FIFO capacity or measured analog drain bound was established.',
            'Physical startup cleanup inside SDL and terminal process teardown remain vendor responsibilities.',
            'Hardware reproduction is still needed to determine whether this removes the observed Accept failure.'
        ]
    }
    for relative, expected in pinned.items():
        assert sha(ROOT / relative) == expected, relative
    (HERE / 'audio_lifecycle_review.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': result['status'], 'checks': result['host_model_checks'],
                      'scenarios': len(replay), 'vendor_files_pinned': len(backend['sdk_inputs'])}))


if __name__ == '__main__':
    main()
