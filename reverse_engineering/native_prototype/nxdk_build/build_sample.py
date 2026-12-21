"""Build a pinned official nxdk sample using existing MSYS2, with a saved log."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SDK = ROOT / 'vendor/nxdk'
REVISION = '29638d0b001f179b73c3513489af10ddc2986216'


def short_posix(path):
    full = str(path.resolve())
    buf = ctypes.create_unicode_buffer(32768)
    result = ctypes.windll.kernel32.GetShortPathNameW(full, buf, len(buf))
    if not 0 < result < len(buf):
        raise RuntimeError(f'No usable Windows short path: {full}')
    short = buf.value.replace('\\', '/')
    if any(c.isspace() for c in short):
        raise RuntimeError('nxdk build requires a whitespace-free path')
    if len(short) < 3 or short[1:3] != ':/':
        raise RuntimeError('Expected local drive path')
    return '/' + short[0].lower() + short[2:]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sample', choices=['mesh', 'hello', 'triangle'], default='mesh')
    p.add_argument('--jobs', type=int, choices=range(1, 9), default=4)
    args = p.parse_args()
    sample = SDK / 'samples' / args.sample
    if not (sample / 'Makefile').is_file():
        raise SystemExit('Selected official sample is absent')
    revision = subprocess.check_output(['git', '-C', str(SDK), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != REVISION:
        raise SystemExit('nxdk revision differs from recorded input')
    env = os.environ.copy()
    env.update(MSYSTEM='MINGW64', CHERE_INVOKING='1', EQOA_NXDK_DIR=short_posix(SDK),
               EQOA_SAMPLE=args.sample, EQOA_JOBS=str(args.jobs))
    cmd = [r'C:\msys64\usr\bin\bash.exe', '--login', short_posix(HERE / 'build_sample.sh')]
    log_path = HERE / f'{args.sample}_build.log'
    started = time.time()
    with log_path.open('w', encoding='utf-8') as log:
        result = subprocess.run(cmd, cwd=SDK, env=env, stdout=log, stderr=subprocess.STDOUT)
    submodules = subprocess.check_output(['git', '-C', str(SDK), 'submodule', 'status', '--recursive'], text=True)
    report = {'sdk_revision': revision, 'sample': args.sample, 'command': cmd,
              'short_sdk_path': env['EQOA_NXDK_DIR'], 'jobs': args.jobs,
              'exit_code': result.returncode, 'elapsed_seconds': round(time.time() - started, 2),
              'log': str(log_path), 'submodules': submodules.splitlines(),
              'xbox_runtime_tested': False}
    xbe = sample / 'bin/default.xbe'
    if result.returncode == 0 and xbe.is_file():
        data = xbe.read_bytes()
        report['xbe'] = {'path': str(xbe), 'bytes': len(data),
                         'sha256': hashlib.sha256(data).hexdigest(), 'magic_hex': data[:4].hex()}
    (HERE / f'{args.sample}_build.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
