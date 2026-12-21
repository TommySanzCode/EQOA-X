"""Compile and inspect the resource owner with the project's pinned Xbox SDK."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SDK = ROOT / 'vendor/nxdk'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


spec = importlib.util.spec_from_file_location('resource_sdk_paths', ROOT / 'native_prototype/nxdk_build/build_sample.py')
paths = importlib.util.module_from_spec(spec)
spec.loader.exec_module(paths)
revision = subprocess.check_output(['git', '-C', str(SDK), 'rev-parse', 'HEAD'], text=True).strip()
assert revision == paths.REVISION
script = HERE / 'compile_target.sh'
script.write_text('''#!/usr/bin/env bash
set -euo pipefail
export NXDK_DIR="${EQOA_RESOURCE_SDK:?}"
export PATH="$NXDK_DIR/bin:/mingw64/bin:/usr/bin:$PATH"
cd "${EQOA_RESOURCE_ROOT:?}"
mkdir -p target
nxdk-cxx -std=c++17 -O2 -fno-exceptions -fno-rtti -DXBOX -Wall -Wextra -Werror -Wframe-larger-than=512 -fstack-usage -MD -MF target/resources.d -c resources.cpp -o target/resources.obj
''')
env = dict(os.environ)
env.update(MSYSTEM='MINGW64', CHERE_INVOKING='1', EQOA_RESOURCE_SDK=paths.short_posix(SDK), EQOA_RESOURCE_ROOT=paths.short_posix(HERE))
pins = {str(p): sha(p) for p in (HERE/'resources.hpp', HERE/'resources.cpp', HERE/'original_table.inc', script, Path(__file__))}
(HERE / 'target').mkdir(exist_ok=True)
result = subprocess.run(['C:/msys64/usr/bin/bash.exe', '--login', paths.short_posix(script)], env=env,
                        cwd=HERE, text=True, capture_output=True, timeout=60)
(HERE / 'target/compile.log').write_text(result.stdout + result.stderr)
result.check_returncode()
obj = HERE / 'target/resources.obj'
assert struct.unpack_from('<H', obj.read_bytes())[0] == 0x14c
env['PATH'] = 'C:/msys64/mingw64/bin' + os.pathsep + env.get('PATH', '')
read = subprocess.check_output(['C:/msys64/mingw64/bin/llvm-readobj.exe', '--file-headers', '--sections', '--symbols', str(obj)], env=env, text=True)
(HERE / 'target/readobj.txt').write_text(read)
assembly = subprocess.check_output(['C:/msys64/mingw64/bin/llvm-objdump.exe', '-d', '--no-show-raw-insn', str(obj)], env=env, text=True)
(HERE / 'target/disassembly.txt').write_text(assembly)
imports = []
for block in read.split('  Symbol {')[1:]:
    if 'Section: IMAGE_SYM_UNDEFINED' in block:
        imports.append(next(line.strip()[6:] for line in block.splitlines() if line.strip().startswith('Name: ')))
assert set(imports) <= {'_memcpy'}, imports
usage = []
for line in (HERE / 'target/resources.su').read_text().splitlines():
    name, size, kind = line.split('\t')
    assert kind == 'static'
    usage.append(dict(function=name, bytes=int(size), kind=kind))
assert usage and max(row['bytes'] for row in usage) <= 512
for name in (HERE / 'target/resources.d').read_text().replace('\\\n', ' ').split(': ', 1)[1].split():
    if name.startswith('/') and len(name) > 2 and name[2] == '/':
        name = name[1] + ':' + name[2:]
    path = Path(name)
    path = (path if path.is_absolute() else HERE / path).resolve(strict=True)
    pins[str(path)] = sha(path)
assert all(sha(path) == digest for path, digest in pins.items())
report = dict(status='compiled', machine='I386', sdk_revision=revision, source_pins=pins,
              object_bytes=obj.stat().st_size, object_sha256=sha(obj), undefined_symbols=imports,
              per_function_stack=usage, maximum_static_frame_bytes=max(row['bytes'] for row in usage),
              table_bytes=65540, caller_table_bytes=65540, heap_allocations=0,
              xbe_created=False, emulator_executed=False,
              scope='Isolated Xbox object compilation and individual stack inspection; actual integration and target execution remain separate.')
(HERE / 'target/verification.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('source_pins', 'per_function_stack')}))
