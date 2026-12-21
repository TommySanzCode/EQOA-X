"""Drive the compiled server picker and login handlers with only in-memory fixtures."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'


def run():
    compiler = Path('C:/msys64/mingw64/bin/g++.exe')
    if not compiler.exists():
        compiler = Path(shutil.which('g++') or 'g++')
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ['PATH'])
    session = (SRC / 'session.h').read_text()
    wire = (SRC / 'session.cpp').read_text()
    secure = (SRC / 'secure.c').read_text()
    servers = (SRC / 'servers.inc').read_text()
    field = (SRC / 'field.cpp').read_text()
    main = (SRC / 'main.c').read_text()
    assert 'else open_servers(options->action);' in field
    assert 'options.action=FRONT_SETUP;' in main
    assert 'if(s.stage==SHARD_LIST){\n        show_worlds();' in field
    assert 'if(s.stage==CHAR_LIST){world_accepted();' in field
    assert 'state.trusted?host->pin:nullptr' in wire
    assert 'fail(secure_changed()?"Server identity changed.' in wire
    with TemporaryDirectory(dir=HERE) as tmp:
        root = Path(tmp)
        types = session[session.index('enum { LINK_VERSION'):session.index('enum {MAX_ENTITIES')]
        (root / 'endpoint_types.inc').write_text(types)
        identity = secure[secure.index('typedef struct {'):secure.index('static Identity server;')]
        identity += secure[secure.index('static unsigned end_chain('):secure.index('static const br_x509_pkey *key(')]
        (root / 'identity.inc').write_text(identity)
        route = servers[:servers.index('void server_address_line(')]
        route += field[field.index('#include "world_list.hpp"'):field.index('#include "connection.inc"')]
        route += field[field.index('void pregame(){'):field.index('    case Page::people:')]
        (root / 'route.inc').write_text(route + '    default: assert(false);\n}}\n')
        exe = root / 'test.exe'
        subprocess.run([compiler, '-std=c++17', '-O2', '-Wall', '-I', SRC, '-I', root,
                        '-I', HERE.parent / 'vendor/bearssl/inc',
                        HERE / 'check_server_routes.cpp', '-o', exe],
                       env=env, check=True, timeout=40)
        subprocess.run([exe], env=env, check=True, timeout=10)


if __name__ == '__main__':
    run()
