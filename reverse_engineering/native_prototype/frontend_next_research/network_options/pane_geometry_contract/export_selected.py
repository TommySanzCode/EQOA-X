"""Bounded read-only NTGUI input exports, entirely in a new research subtree."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

HERE = Path(__file__).resolve().parent
INITIAL = HERE.parent / 'initial_screen'
ROOT = HERE.parents[3]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('addresses')
    parser.add_argument('--calls', action='store_true')
    args = parser.parse_args()
    if not args.name.replace('_', '').isalnum():
        raise ValueError('One safe output name is required')
    output = HERE / args.name
    if output.exists():
        raise FileExistsError(output)
    previous = json.loads((INITIAL / 'analysis_run.json').read_text())['command']
    command = previous[:previous.index('-import')]
    command = [f'-Dapplication.cachedir={HERE / "cache"}' if value.startswith('-Dapplication.cachedir=') else
        f'-Dapplication.settingsdir={HERE / "settings"}' if value.startswith('-Dapplication.settingsdir=') else value for value in command]
    script = INITIAL / 'ExportSelected.java'
    addresses=','.join(f'{int(value,16):08x}'for value in args.addresses.split(','))
    command += ['-process', 'NTGUI2.ELF', '-readOnly', '-noanalysis', '-scriptPath', str(script.parent),
        '-postScript', script.name, str(output), addresses]
    if args.calls:
        command.append('calls')
    command += ['-max-cpu', '2', '-log', str(HERE / (args.name + '.log')),
        '-scriptlog', str(HERE / (args.name + '.scripts.log'))]
    elf = ROOT / 'extracted/NTGUI2.ELF'
    if sha(elf) != 'c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223':
        raise ValueError('Original ELF changed')
    frozen = {str(path): sha(path) for path in INITIAL.rglob('*') if path.is_file() and
        not any(part in ('cache', 'settings', '__pycache__', 'ghidra_project') for part in path.parts)}
    with (HERE / (args.name + '.headless.log')).open('x', encoding='utf-8') as stream:
        result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
    if any(sha(path) != digest for path, digest in frozen.items()):
        raise ValueError('Frozen initial-screen source/export changed')
    complete=all((output/name).is_file()and (output/name).stat().st_size for name in ('functions.tsv','instructions.tsv','decompiled.c'))
    report = dict(exit_code=result.returncode, export_complete=complete, command=command, original_sha256=sha(elf),
        initial_screen_files_unchanged=len(frozen), inputs={str(path): sha(path) for path in (Path(__file__), script)})
    with (HERE / (args.name + '.run.json')).open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'exit_code': result.returncode, 'output': str(output)}))
    raise SystemExit(result.returncode or (0 if complete else 1))


if __name__ == '__main__':
    main()
