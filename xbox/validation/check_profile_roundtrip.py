"""Exercise the real title options and two generations of saved servers on a temporary Windows volume."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'
NATIVE = HERE.parents[1] / 'reverse_engineering/native_prototype/frontend_iteration9b/native'
OLD = HERE / 'runs/boot-focus/fix07e/records/reviewed'


def extract(path, start, stop):
    data = path.read_text()
    pos = data.index(start)
    return data[pos:data.index(stop, pos)]


def run():
    revision = extract(SRC / 'connection.inc', '#define FRONTIERS_PREVIEW_REVISION "', '\n').split('"')[1]
    compiler = Path('C:/msys64/mingw64/bin/g++.exe')
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ['PATH'])
    with TemporaryDirectory(dir=HERE, prefix='profile-test-') as tmp:
        root = Path(tmp)
        profile = root / 'EQOAFX'
        (profile / 'BASLUS-20744EQONLINE').mkdir(parents=True)
        (profile / 'temporary-profile.flag').touch()
        for src, tag in ((OLD, 'legacy'), (SRC, 'current')):
            body = extract(src / 'session.h', 'enum { LINK_VERSION', 'enum {MAX_ENTITIES')
            body += extract(src / 'servers.inc', 'constexpr unsigned saved_limit', 'void clear_login(')
            body += extract(src / 'servers.inc', 'bool server_address(', 'int hex_digit(')
            (root / f'{tag}.inc').write_text(body)
        handoff = extract(SRC.parent / 'boot/transition.hpp', 'FrontLaunch info={FRONT_COOKIE,handoff,',
                          'static unsigned char payload')
        (root / 'handoff.inc').write_text(handoff)
        prefs = extract(SRC / 'disk.cpp', 'extern "C" int save_preferences', 'extern "C" void media_return_title')
        prefs += extract(SRC / 'field.cpp', 'unsigned cycle(', 'int vertical(')
        prefs += (SRC / 'settings.inc').read_text()
        (root / 'preferences.inc').write_text(prefs)
        exe = root / 'test.exe'
        units = ['preparation_backend', 'preparation_platform', 'startup_adapter', 'storage_io',
                 'options', 'options_blob', '../xbox/nt_file_api']
        subprocess.run([compiler, '-std=c++17', '-DNOMINMAX', '-O1', '-I', SRC, '-I', NATIVE, '-I', root,
                        HERE / 'check_profile_roundtrip.cpp', *(NATIVE / (f + '.cpp') for f in units),
                        '-o', exe], env=env, check=True, timeout=90)
        for phase in ('legacy', 'upgrade', 'rollback', 'reload'):
            subprocess.run([exe, phase], cwd=profile, env=env, check=True, timeout=10)
        print('Profile round trip passed. Title sound save, client cancel/save, cold reload, backup, '
              f'07e to {revision} and back, damaged book recovery and invalid settings.')


if __name__ == '__main__':
    run()
