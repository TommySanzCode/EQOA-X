"""Compile three original-Xbox objects, never link or execute them."""
from pathlib import Path
import hashlib, json, os, struct, subprocess, sys, time
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
FRONTEND = HERE.parent
NATIVE = FRONTEND.parent
ROOT = NATIVE.parent
SDK = ROOT / 'vendor/nxdk'
TOOLS = Path('C:/msys64/mingw64/bin')
sys.path.insert(0, str(NATIVE / 'nxdk_build'))
from build_sample import short_posix, REVISION
UNITS = ('instantiate', 'title_animation', 'ui_adpcm')
SOURCE_NAMES = ('title_input.hpp', 'title_layout.hpp', 'title_font_metrics.hpp',
                'title_rng.hpp', 'title_animation.hpp', 'title_animation.cpp',
                'title_animation_tables.hpp', 'ui_adpcm.hpp', 'ui_adpcm.cpp')

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path, data): path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
def run(command, **kwargs):
    return subprocess.run(command, creationflags=subprocess.CREATE_NO_WINDOW, **kwargs)
def output(command):
    return run(command, text=True, capture_output=True, check=True, timeout=30).stdout
def preserved():
    pins = {}
    for name in ('camera_state', 'camera_room', 'camera_dynamics', 'camera_sequence',
                 'camera_view', 'camera_xbox_objects', 'camera_xbox_link',
                 'walk_orientation', 'walk_physics', 'walk_xbox_link', 'collision_skitter',
                 'skitter_xbox_link', 'terrain_retry', 'terrain_retry_xbox', 'main_menu'):
        checkpoint = NATIVE / name / 'checkpoint.json'
        if not checkpoint.is_file(): continue
        pins[str(checkpoint)] = sha(checkpoint)
        for item in json.loads(checkpoint.read_text(encoding='utf-8'))['files']:
            path = NATIVE / name / item['path']
            pins[str(path)] = sha(path)
    for path in (NATIVE / 'runtime_evidence').rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts: pins[str(path)] = sha(path)
    for path in (FRONTEND / 'media_work').rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts: pins[str(path)] = sha(path)
    for path in (FRONTEND / 'MEDIA_RECOVERY.md', NATIVE / 'xbox_viewer/bin/default.xbe'):
        if path.is_file(): pins[str(path)] = sha(path)
    return pins
def coff(path):
    data = path.read_bytes()
    machine, sections, stamp, ptr, count, opt, characteristics = struct.unpack_from('<HHIIIHH', data)
    assert machine == 0x14c and opt == 0, 'Expected regular I386 COFF object'
    names = []
    text_bytes = 0
    for index in range(sections):
        name, _, _, size, raw, _, _, _, _, flags = struct.unpack_from('<8sIIIIIIHHI', data, 20 + index * 40)
        assert raw + size <= len(data)
        names.append(name.rstrip(b'\0').decode())
        if flags & 0x20000000: text_bytes += size
    return {'bytes': len(data), 'sha256': sha(path), 'machine': 'IMAGE_FILE_MACHINE_I386',
            'machine_hex': '0x014c', 'optional_header_bytes': opt, 'sections': sections,
            'symbol_records_with_aux': count, 'executable_section_bytes': text_bytes,
            'section_names': names}
def main():
    sources = {name: sha(FRONTEND / 'native' / name) for name in SOURCE_NAMES}
    before = preserved()
    sdk_before = output(['git', '-C', str(SDK), 'status', '--porcelain', '--untracked-files=no'])
    assert output(['git', '-C', str(SDK), 'rev-parse', 'HEAD']).strip() == REVISION
    archives = {str(path.relative_to(SDK)): sha(path) for path in sorted((SDK / 'lib').rglob('*.lib'))}
    env = dict(os.environ)
    env.update(MSYSTEM='MINGW64', CHERE_INVOKING='1', EQOA_NXDK_DIR=short_posix(SDK),
               EQOA_COMPILE_DIR=short_posix(HERE))
    command = ['C:/msys64/usr/bin/bash.exe', '--login', short_posix(HERE / 'build.sh')]
    start = time.monotonic()
    built = run(command, cwd=HERE, env=env, text=True, capture_output=True, timeout=120)
    (HERE / 'build.log').write_text(built.stdout + built.stderr, encoding='utf-8')
    assert sources == {name: sha(FRONTEND / 'native' / name) for name in SOURCE_NAMES}
    assert before == preserved(), 'Prior frozen artifacts changed during compilation'
    assert archives == {name: sha(SDK / name) for name in archives}, 'SDK archive changed'
    assert sdk_before == output(['git', '-C', str(SDK), 'status', '--porcelain', '--untracked-files=no'])
    report = {'status': 'compiled_objects' if built.returncode == 0 else 'compile_failed',
              'exit_code': built.returncode, 'seconds': round(time.monotonic() - start, 3),
              'command': command, 'sdk_revision': REVISION,
              'compiler_sha256': sha(TOOLS / 'clang.exe'), 'nxdk_cxx_sha256': sha(SDK / 'bin/nxdk-cxx'),
              'source_sha256': sources, 'sdk_archives': archives,
              'target': 'i386-pc-win32', 'cpu': 'pentium3', 'language': 'c++17',
              'optimization': '-O2', 'fast_math': False, 'fp_contract': 'off',
              'flags_reused_from': 'native_prototype/main_menu/xbox/build.sh',
              'prior_preserved_file_count': len(before), 'prior_preserved_files': before,
              'sdk_tracked_status_before_after': sdk_before,
              'linked': False, 'target_executed': False, 'emulator_executed': False,
              'original_code_executed': False}
    if built.returncode:
        write(HERE / 'build_report.json', report)
        print((HERE / 'build.log').read_text(encoding='utf-8')[-12000:])
        raise SystemExit(built.returncode)
    tool_env = dict(os.environ)
    tool_env['PATH'] = str(TOOLS) + os.pathsep + tool_env.get('PATH', '')
    objects = {}
    all_defined, all_undefined = set(), set()
    dependencies = {}
    for name in UNITS:
        obj = HERE / 'objects' / (name + '.obj')
        info = coff(obj)
        for tool, args in [('readobj', ['--file-headers', '--sections', '--symbols', '--relocations', '--coff-directives']),
                           ('objdump', ['-d', '-r']), ('nm', ['--format=posix'])]:
            result = run([str(TOOLS / ('llvm-' + tool + '.exe')), *args, str(obj)], env=tool_env,
                         text=True, capture_output=True, timeout=30, check=True)
            (HERE / 'objects' / (name + '.' + tool + '.txt')).write_text(result.stdout, encoding='utf-8')
            if tool == 'nm':
                symbols = [line.split() for line in result.stdout.splitlines() if line.strip()]
                info['undefined_symbols'] = sorted(s[0] for s in symbols if s[1] == 'U')
                info['defined_external_symbols'] = sorted(s[0] for s in symbols if s[1] in ('T', 'D', 'B', 'R', 'W'))
                all_undefined.update(info['undefined_symbols'])
                all_defined.update(info['defined_external_symbols'])
        objects[name] = info
        raw = (HERE / 'objects' / (name + '.d')).read_text(encoding='utf-8').replace('\\\n', ' ')
        for text in raw.split(': ', 1)[1].split():
            if text.startswith('/') and len(text) > 2 and text[2] == '/': text = text[1] + ':' + text[2:]
            path = Path(text)
            if not path.is_absolute(): path = HERE / path
            path = path.resolve()
            dependencies[str(path)] = {'bytes': path.stat().st_size, 'sha256': sha(path)}
    report.update(objects=objects, unresolved_after_object_union=sorted(all_undefined - all_defined),
                  dependency_file_count=len(dependencies), total_object_bytes=sum(v['bytes'] for v in objects.values()))
    write(HERE / 'dependencies.json', dependencies)
    write(HERE / 'build_report.json', report)
    print(json.dumps({key: report[key] for key in ('status', 'target', 'cpu', 'total_object_bytes',
                     'prior_preserved_file_count', 'dependency_file_count', 'unresolved_after_object_union')}, indent=2))
if __name__ == '__main__': main()
