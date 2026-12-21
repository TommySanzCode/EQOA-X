"""Build/run only the new portable Windows title-input test; never PS2/Xbox code."""
from pathlib import Path
import hashlib
import json
import os
import subprocess

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
COMPILER = Path('C:/msys64/mingw64/bin/g++.exe')
SOURCE_PINS = {
    'source_work/frontend_focus.c': '524b4f66d9179bfe95ca29795a434a131e65a15a7989b95171058f02dea7c8b2',
    'source_work/source_contract.json': '0fbd8529db10e518c91d01f3bc25a4d82cef60961e45344032df0891440796c9',
    'source_work/verified_source.json': 'b2e22b363bb10e881263af5dfd5fd663924ee0f04f25bf051f47b6c280a4adbe',
    'source_work/decompiled_callbacks/decompiled.c': '19f174e5b52ef83f0253819dc0ab9bdbe4d5798c461eec514a8a157e72ccd891',
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_source_pins():
    for name, expected in SOURCE_PINS.items():
        actual = sha(BASE / name)
        if actual != expected:
            raise RuntimeError(f'Sealed source changed: {name}: {actual} != {expected}')


def main():
    check_source_pins()
    out = HERE / 'title_input_host'
    out.mkdir(exist_ok=True)
    exe = out / 'title_input_test.exe'
    command = [str(COMPILER), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
               '-fno-exceptions', '-fno-rtti', '-fno-fast-math', '-ffp-contract=off',
               '-static', '-Wl,--no-insert-timestamp', str(HERE / 'title_input_test.cpp'),
               '-o', str(exe)]
    env = dict(os.environ)
    env['PATH'] = str(COMPILER.parent) + os.pathsep + env.get('PATH', '')
    built = subprocess.run(command, env=env, text=True, capture_output=True,
                           timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
    (out / 'build.log').write_text(built.stdout + built.stderr, encoding='utf-8')
    if built.returncode:
        raise RuntimeError(built.stderr)
    run = subprocess.run([str(exe)], text=True, capture_output=True, timeout=10,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    (out / 'run.log').write_text(run.stdout + run.stderr, encoding='utf-8')
    if run.returncode:
        raise RuntimeError(run.stderr)
    check_source_pins()
    authored = ['native/title_input.hpp', 'tests/title_input_test.cpp',
                'tests/build_title_input.py', 'TITLE_INPUT_PORT.md']
    report = {
        'scope': 'Portable original title key effects and original input edge-dispatch semantics; no platform handoff implementations.',
        'command': command,
        'compiler_sha256': sha(COMPILER),
        'executable_sha256': sha(exe),
        'authored_sources': {name: sha(BASE / name) for name in authored},
        'preserved_source_pins_before_and_after': SOURCE_PINS,
        'result': json.loads(run.stdout),
        'ps2_or_xbox_execution': False,
        'play_gate_memory_card_network_options_or_draw_executed': False,
    }
    (out / 'verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report['result']))


if __name__ == '__main__':
    main()
