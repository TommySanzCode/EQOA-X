# SPDX-License-Identifier: AGPL-3.0-or-later
"""Test against temporary SQLite fixtures only. Run after server/prepare.py --sources."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_world import tools
from prepare import SERVER_DIR, LOCAL
from versions import apply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', default='^TestXboxRevision')
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--seed', action='store_true', help='check all definitions on a disposable copy of the prepared community seed')
    args = parser.parse_args()
    go, env = tools(False, args.offline)
    if args.seed:
        from prepare import DB_SHA, digest
        seed = LOCAL / 'eqoa.db'
        if not seed.is_file() or digest(seed) != DB_SHA:
            raise ValueError('Expected the verified community starter database')
        env['EQOAX_DISPOSABLE_SEED'] = str(seed)
    server = SERVER_DIR
    out = LOCAL / 'test-quest-revisions'
    changes = {}
    apply(server, out, changes)
    if sys.platform == 'win32':
        # An unrelated upstream benchmark imports the POSIX getrusage function.
        changes[str(server / 'internal/handlers/questmarks_perf_real_test.go')] = ''
    path = out / 'overlay.json'
    path.write_text(json.dumps({'Replace': changes}), encoding='utf-8')
    cmd = [go, 'test', '-vet=off', '-mod=readonly', '-count=1',
           '-overlay=' + str(path), '-run', args.run, '-v', './internal/handlers']
    subprocess.run(cmd, env=env, cwd=server, check=True)


if __name__ == '__main__':
    main()
