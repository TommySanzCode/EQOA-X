# SPDX-License-Identifier: AGPL-3.0-or-later
"""Run two local Xbox protocol clients against the Windows manager's staged payload."""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from profiles import Profiles,configure,load_settings
from runtime import World

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'validation'))
import multiplayer

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('payload',type=Path)
    parser.add_argument('work',type=Path)
    parser.add_argument('seed',type=Path)
    parser.add_argument('--managed-ports',action='store_true')
    args=parser.parse_args()
    store=Profiles(args.work.resolve(),args.payload.resolve(),args.managed_ports)
    store.fetch(args.seed)
    profile=store.create('Local Test')
    configure(profile,{**load_settings(profile),'bind':'127.0.0.1','port':30744,'lan_discovery':False},store.isolated)
    root=store.home
    (root/'origin.json').write_text(json.dumps({'source':'Local test profile'}))
    # Bind the multiplayer fixture directly to this disposable profile's identity.
    def directory(path):
        assert root==path and profile.parent==store.root
        return profile
    multiplayer.directory=directory
    for attempt in range(2):
        with (root/f'host-{attempt}.log').open('x',encoding='utf8') as fd:
            world=World(store,profile,lambda s:fd.write(s+'\n'))
            try:
                world.start()
                fd.flush()
                asyncio.run(multiplayer.main(root,bool(attempt),0x5842000c))
            finally:
                world.stop()

if __name__=='__main__':
    main()
