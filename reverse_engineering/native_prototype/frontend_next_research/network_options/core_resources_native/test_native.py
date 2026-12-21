from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
HOST = HERE / 'host'
HOST.mkdir(exist_ok=True)
env = dict(os.environ)
env['PATH'] = 'C:/msys64/mingw64/bin' + os.pathsep + env.get('PATH', '')
command = ['C:/msys64/mingw64/bin/g++.exe', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
           '-static-libgcc', '-static-libstdc++', str(HERE / 'resources.cpp'), str(HERE / 'test_native.cpp'),
           '-o', str(HOST / 'resources.exe')]
result = subprocess.run(command, env=env, text=True, capture_output=True)
(HOST / 'compile.log').write_text(result.stdout + result.stderr)
result.check_returncode()
result = subprocess.run([str(HOST / 'resources.exe'), str(HERE / 'original_table.bin'), str(HOST / 'actual.bin')],
                        env=env, text=True, capture_output=True)
(HOST / 'execution.log').write_text(result.stdout + result.stderr)
result.check_returncode()
checks = json.loads(result.stdout)
actual = (HOST / 'actual.bin').read_bytes()
expected = (HERE / 'original_table.bin').read_bytes()
assert actual == expected
samples = json.loads((HERE.parent / 'rounded_pointer_contract/sample_verification.json').read_text())
for row in samples['rows']:
    assert int.from_bytes(actual[row['index'] * 4:row['index'] * 4 + 4], 'little') == int(row['word'], 16)
report = dict(status='passed', compared_bytes=len(actual), compared_words=len(actual)//4,
              native_assertions=checks['assertions'], previous_samples_checked=len(samples['rows']),
              actual_sha256=hashlib.sha256(actual).hexdigest(),
              source_pins={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                           (HERE/'resources.cpp', HERE/'resources.hpp', HERE/'original_table.inc',
                            HERE/'test_native.cpp', Path(__file__), HERE/'recovery_verification.json')},
              scope='Native resource bytes, prior retained samples, original nonzero-guard behavior and explicit storage failures. No Xbox execution or initialization timing parity.')
(HERE / 'native_verification.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
