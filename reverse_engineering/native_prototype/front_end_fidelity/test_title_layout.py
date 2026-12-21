"""Build the bounded native title layout and preserve its host command trace."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    out = HERE / 'host_layout'
    out.mkdir(exist_ok=True)
    compiler = Path('C:/msys64/mingw64/bin/g++.exe')
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent) + os.pathsep + env.get('PATH', '')
    exe = out / 'title_layout_test.exe'
    command = [str(compiler), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
               '-static', '-ffp-contract=off', 'tests/title_layout_test.cpp', '-o', str(exe)]
    result = subprocess.run(command, cwd=HERE, env=env, text=True,
                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    (out / 'build.log').write_text(result.stdout + result.stderr)
    result.check_returncode()
    run = subprocess.run([str(exe)], cwd=HERE, env=env, text=True,
                         capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    run.check_returncode()
    trace = json.loads(run.stdout)
    assert trace['result'] == 'PASS'
    (out / 'title_layout_trace.json').write_text(json.dumps(trace, indent=2) + '\n')
    inputs = ['native/title_layout.hpp', 'native/title_font_metrics.hpp',
              'tests/title_layout_test.cpp', 'assets/arialui/arialui_fidelity_metrics.json']
    report = {'command': command, 'result': 'PASS',
              'inputs': {p: sha(HERE / p) for p in inputs},
              'host_binary_sha256': sha(exe),
              'trace_sha256': sha(out / 'title_layout_trace.json'),
              'scope': 'Source-derived text landmarks, tag-width boundary and pulse cases on Windows.',
              'ps2_runtime_observed': False, 'xbox_runtime_observed': False}
    (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
